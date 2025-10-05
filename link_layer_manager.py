"""
Gestor de capa de enlace, maneja recepción asíncrona y cola de mensajes
"""

from link_layer import LinkLayer
from frame import Frame, MessageType
import threading
import time
import json
import os

class LinkLayerManager:
    def __init__(self, interface='eth0'):
        self.link_layer = LinkLayer(interface)
        self.message_handlers = {}
        self.running = True  
        self.receive_thread = None
        
        # Registrar handlers para mensajes de archivo 
        self.register_handler(MessageType.FILE_START, self._handle_file_start)
        self.register_handler(MessageType.FILE_DATA, self._handle_file_data)
        self.register_handler(MessageType.FILE_END, self._handle_file_end)
        
        # Diccionario para buffer temporal de archivos
        self.file_buffers = {}
        self.file_buffers_lock = threading.Lock()  # ✅ AGREGADO: Lock para sincronización
        
        # Crear directorio para archivos recibidos
        os.makedirs('received_files', exist_ok=True)
        
        # Iniciar hilo de limpieza de buffers antiguos
        threading.Thread(target=self._cleanup_old_buffers, daemon=True).start()
    
    def register_handler(self, msg_type, handler):
        """Registra un manejador de mensajes para un tipo específico"""
        self.message_handlers[msg_type] = handler

    def start_listening(self):
        """Inicia el hilo de recepción asíncrona de tramas"""
        self.running = True
        self.receive_thread = threading.Thread(target=self._receive_loop, daemon=True)
        self.receive_thread.start()

    def stop_listening(self):
        """Detener la recepción asíncrona de tramas"""
        self.running = False
        if self.receive_thread:
            self.receive_thread.join(timeout=1)

    def _receive_loop(self):
        """Bucle de recepción de tramas en un hilo separado"""
        while self.running:
            try:
                frame, sender_mac = self.link_layer.receive_frame(timeout=1.0)
                if frame and frame.verify_checksum():
                    if sender_mac.lower() != self.link_layer.local_mac.lower():
                        self._handler_frame(frame, sender_mac)
            except Exception as e:
                if self.running:
                    print(f"Error en loop de recepción: {e}")
                    import traceback
                    traceback.print_exc()

    def _handler_frame(self, frame, sender_mac):
        """Maneja una trama recibida, invocando el handler registrado"""
        msg_type = MessageType(frame.msg_type)
        if msg_type in self.message_handlers:
            handler = self.message_handlers[msg_type]
            handler(frame, sender_mac)

    def send_message(self, dst_mac, msg_type, data=b'', sequence=0, file_id=0):
        frame = Frame(src_mac=self.link_layer.local_mac,
            dst_mac=dst_mac,
            msg_type=msg_type,
            data=data,
            sequence=sequence,
            file_id=file_id)
        self.link_layer.send_frame(frame)

    # Métodos para manejar fragmentos de archivos
    def _handle_file_start(self, frame, sender_mac):
        """Maneja el inicio de una transferencia de archivo"""
        key = (sender_mac.lower(), frame.file_id)
        
        # Parsear metadata
        try:
            metadata = json.loads(frame.data.decode('utf-8'))
            original_filename = metadata.get('filename', f"file_{frame.file_id}.bin")
            total_fragments = metadata.get('total_fragments', 0)
            file_size = metadata.get('file_size', 0)
        except:
            original_filename = f"file_{frame.file_id}.bin"
            total_fragments = 0
            file_size = 0
        
        # Sanitizar nombre de archivo
        safe_filename = "".join(c for c in original_filename if c.isalnum() or c in ('_', '-', '.'))
        output_path = os.path.join('received_files', f"{sender_mac.replace(':', '')}_{safe_filename}")
        
        with self.file_buffers_lock:  # ✅ CORREGIDO: Usar lock
            self.file_buffers[key] = {
                'fragments': [],
                'start_time': time.time(),
                'filename': output_path,
                'original_filename': original_filename,
                'total_fragments': total_fragments,
                'file_size': file_size
            }
        
        print(f"[LinkLayerManager] Recibiendo '{original_filename}' ({file_size} bytes, {total_fragments} fragmentos)")

    def _handle_file_data(self, frame, sender_mac):
        """Maneja un fragmento de datos de archivo"""
        key = (sender_mac.lower(), frame.file_id)
        
        with self.file_buffers_lock:  
            if key not in self.file_buffers:
                print(f"[LinkLayerManager] Recibido fragmento sin inicio de archivo (file_id={frame.file_id})")
                return

            if not frame.verify_checksum():
                print(f"[LinkLayerManager] Checksum inválido para fragmento secuencia {frame.sequence}")
                return

            self.file_buffers[key]['fragments'].append((frame.sequence, frame.data))
        
        # Mostrar progreso
        with self.file_buffers_lock:
            buffer_info = self.file_buffers.get(key)
            if buffer_info:
                current = len(buffer_info['fragments'])
                total = buffer_info['total_fragments']
                if total > 0:
                    progress = (current / total) * 100
                    print(f"[LinkLayerManager] Progreso: {current}/{total} fragmentos ({progress:.1f}%)")

    def _handle_file_end(self, frame, sender_mac):
        """Maneja el fin de una transferencia de archivo"""
        key = (sender_mac.lower(), frame.file_id)
        
        with self.file_buffers_lock:  
            if key not in self.file_buffers:
                print(f"[LinkLayerManager] Recibido fin de archivo sin inicio (file_id={frame.file_id})")
                return

            buffer_info = self.file_buffers[key]
            fragments = buffer_info['fragments'][:]  # Copiar lista
            filename = buffer_info['filename']
            original_filename = buffer_info['original_filename']

        # Procesar fuera del lock para no bloquear
        fragments.sort(key=lambda tup: tup[0])
        file_data = b''.join([data for seq, data in fragments])

        # Guardar en archivo
        try:
            with open(filename, 'wb') as f:
                f.write(file_data)
            
            file_size = len(file_data)
            print(f"[LinkLayerManager] ✓ Archivo '{original_filename}' recibido completamente")
            print(f"[LinkLayerManager]   Guardado en: {filename} ({file_size} bytes)")
        except Exception as e:
            print(f"[LinkLayerManager] Error guardando archivo: {e}")

        # Eliminar buffer
        with self.file_buffers_lock:  
            if key in self.file_buffers:
                del self.file_buffers[key]

    def _cleanup_old_buffers(self):
        """Limpia buffers de archivos viejos periódicamente"""
        while self.running:
            time.sleep(60)  # Revisar cada minuto
            current_time = time.time()
            
            with self.file_buffers_lock:  
                expired = [
                    key for key, buffer_info in self.file_buffers.items()
                    if current_time - buffer_info['start_time'] > 300  # 5 minutos
                ]
                
                for key in expired:
                    del self.file_buffers[key]
                    print(f"[LinkLayerManager] Buffer {key} eliminado por timeout")

    def close(self):
        """Cierra el gestor"""
        self.stop_listening()
        self.link_layer.close()

    @property
    def local_mac(self):
        """Obtiene la MAC local"""
        return self.link_layer.local_mac