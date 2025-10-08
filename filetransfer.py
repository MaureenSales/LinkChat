"""
Implementa la transferencia de archivos fragmentados
"""

from frame import MessageType, MAX_DATA_SIZE
import os
import time 
import json
import threading

class FileTransferManager:

    def __init__(self, link_manager):
        self.link_manager = link_manager

        # Registrar handlers para mensajes de archivo 
        self.link_manager.register_handler(MessageType.FILE_START, self._handle_file_start)
        self.link_manager.register_handler(MessageType.FILE_DATA, self._handle_file_data)
        self.link_manager.register_handler(MessageType.FILE_END, self._handle_file_end)

        # Diccionario para buffer temporal de archivos
        self.file_buffers = {}
        self.file_buffers_lock = threading.Lock()  # ✅ AGREGADO: Lock para sincronización
        
        # Crear directorio para archivos recibidos
        os.makedirs('received_files', exist_ok=True)
        
        # Iniciar hilo de limpieza de buffers antiguos
        threading.Thread(target=self._cleanup_old_buffers, daemon=True).start()

    def send_file(self, dst_mac, filepath, file_id=1):
        """
        Envía un archivo fragmentado a un host destino
        
        Args:
            dst_mac: Dirección MAC destino
            filepath: Ruta del archivo a enviar
            file_id: ID único para esta transferencia
            
        Returns:
            bool: True si se envió exitosamente
        """
        if not os.path.isfile(filepath):
            print(f"[FileTransfer] Archivo no encontrado: {filepath}")
            return False
        
        try:
            file_size = os.path.getsize(filepath)
            print(f"[FileTransfer] Enviando archivo {filepath} ({file_size} bytes) a {dst_mac}")
            
            with open(filepath, 'rb') as f:
                fragments = []
                while True:
                    chunk = f.read(MAX_DATA_SIZE)
                    if not chunk:
                        break
                    fragments.append(chunk)

            # Enviar inicio con metadata
            metadata = json.dumps({
                'filename': os.path.basename(filepath),
                'total_fragments': len(fragments),
                'file_size': file_size
            }).encode('utf-8')
        
            self.link_manager.send_message(dst_mac, MessageType.FILE_START, metadata, 
                                     sequence=0, file_id=file_id)

            # Enviar fragmentos
            for i, frag in enumerate(fragments, start=1):
                self.link_manager.send_message(dst_mac, MessageType.FILE_DATA, frag, 
                                         sequence=i, file_id=file_id)
                time.sleep(0.01)  # Pequeña pausa para no saturar

            # Enviar fin
            self.link_manager.send_message(dst_mac, MessageType.FILE_END, b'', 
                                     sequence=len(fragments)+1, file_id=file_id)

            print(f"[FileTransfer] Archivo '{filepath}' enviado a {dst_mac} en {len(fragments)} fragmentos.")
            return True
        
        except Exception as e:
            print(f"[FileTransfer] Error enviando archivo: {e}")
            import traceback
            traceback.print_exc()
            return False
        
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
        while self.link_manager.running:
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