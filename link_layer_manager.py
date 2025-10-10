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
        self.file_buffers_lock = threading.Lock()
        
        # Crear directorios necesarios
        os.makedirs('received_files', exist_ok=True)
        
        # Iniciar hilo de limpieza de buffers antiguos
        threading.Thread(target=self._cleanup_old_buffers, daemon=True).start()
        
        # NUEVO: Guardar manifest de carpetas
        self.current_folder_manifest = None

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

    # Métodos para manejar fragmentos de archivos y carpetas
    def _handle_file_start(self, frame, sender_mac):
        """ACTUALIZADO: Manejar diferentes tipos de archivos"""
        key = (sender_mac.lower(), frame.file_id)
        
        # Parsear metadata mejorada
        try:
            metadata = json.loads(frame.data.decode('utf-8'))
            
            # Detectar tipo de transferencia
            file_type = metadata.get('type', 'file')
            original_filename = metadata.get('filename', f"file_{frame.file_id}.bin")
            
            if file_type == 'folder':
                self._handle_folder_start(sender_mac, frame.file_id, metadata)
                return
            elif file_type == 'folder_manifest':
                self._handle_folder_manifest(sender_mac, frame.file_id, metadata)
                return
            elif file_type == 'folder_file':
                self._handle_folder_file_start(sender_mac, frame.file_id, metadata)
                return
                
            # Es un archivo normal (código existente)
            output_filename = self._generate_safe_filename(original_filename, sender_mac)
            
        except:
            output_filename = f"received_{sender_mac.replace(':','')}_{frame.file_id}.bin"
            file_type = 'file'
        
        # Continuar con el código existente para archivos normales
        with self.file_buffers_lock:
            self.file_buffers[key] = {
                'fragments': [],
                'start_time': time.time(),
                'filename': output_filename,
                'original_filename': original_filename,
                'file_type': file_type
            }

    def _handle_folder_start(self, sender_mac, file_id, metadata):
        """NUEVO: Manejar inicio de carpeta comprimida"""
        key = (sender_mac.lower(), file_id)
        original_filename = metadata.get('filename', f"folder_{file_id}.folder")
        
        # Sanitizar nombre
        safe_filename = "".join(c for c in original_filename if c.isalnum() or c in ('_', '-', '.'))
        output_path = os.path.join('received_files', f"{sender_mac.replace(':', '')}_{safe_filename}")
        
        with self.file_buffers_lock:
            self.file_buffers[key] = {
                'fragments': [],
                'start_time': time.time(),
                'filename': output_path,
                'original_filename': original_filename,
                'file_type': 'folder',
                'compression_method': metadata.get('compression_method', 'simple_concat')
            }
        
        print(f"[LinkLayerManager] Recibiendo carpeta '{original_filename}' comprimida desde {sender_mac}")

    def _handle_folder_manifest(self, sender_mac, file_id, metadata):
        """NUEVO: Manejar manifest de carpeta sin comprimir"""
        print(f"[LinkLayerManager] Recibiendo carpeta '{metadata['folder_name']}' con {metadata['total_files']} archivos")
        # Guardar manifest para referencia futura
        self.current_folder_manifest = metadata

    def _handle_folder_file_start(self, sender_mac, file_id, metadata):
        """NUEVO: Manejar archivo individual dentro de carpeta"""
        key = (sender_mac.lower(), file_id)
        relative_path = metadata.get('filename', f"file_{file_id}.bin")
        
        # Crear estructura de carpetas
        folder_name = self.current_folder_manifest.get('folder_name', f"folder_{sender_mac.replace(':', '')}")
        base_path = os.path.join('received_files', folder_name)
        
        # Crear directorios necesarios
        full_path = os.path.join(base_path, relative_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        
        with self.file_buffers_lock:
            self.file_buffers[key] = {
                'fragments': [],
                'start_time': time.time(),
                'filename': full_path,
                'original_filename': relative_path,
                'file_type': 'folder_file',
                'folder_index': metadata.get('folder_index', 1),
                'total_in_folder': metadata.get('total_in_folder', 1)
            }
        
        print(f"[LinkLayerManager] Recibiendo archivo {metadata.get('folder_index', 1)}/{metadata.get('total_in_folder', 1)}: {relative_path}")

    def _handle_file_data(self, frame, sender_mac):
        """Maneja datos de archivo/carpeta"""
        key = (sender_mac.lower(), frame.file_id)
        
        with self.file_buffers_lock:
            if key not in self.file_buffers:
                print(f"[LinkLayerManager] Recibido fragmento sin inicio de archivo (file_id={frame.file_id})")
                return

            if not frame.verify_checksum():
                print(f"[LinkLayerManager] Checksum inválido para fragmento secuencia {frame.sequence}")
                return

            self.file_buffers[key]['fragments'].append((frame.sequence, frame.data))
            
            # Mostrar progreso para carpetas
            buffer_info = self.file_buffers[key]
            if buffer_info.get('file_type') == 'folder_file':
                folder_index = buffer_info.get('folder_index', 1)
                total_in_folder = buffer_info.get('total_in_folder', 1)
                if frame.sequence % 5 == 0:
                    print(f"[LinkLayerManager] Progreso archivo {folder_index}/{total_in_folder}: fragmento {frame.sequence}")

    def _handle_file_end(self, frame, sender_mac):
        """ACTUALIZADO: Manejar fin de diferentes tipos de archivos"""
        key = (sender_mac.lower(), frame.file_id)
        
        with self.file_buffers_lock:
            if key not in self.file_buffers:
                print(f"[LinkLayerManager] Recibido fin de archivo sin inicio (file_id={frame.file_id})")
                return
            
            buffer_info = self.file_buffers[key]
            fragments = buffer_info['fragments']
            filename = buffer_info['filename']
            original_filename = buffer_info['original_filename']
            file_type = buffer_info.get('file_type', 'file')

        # Procesar según el tipo
        if file_type == 'folder':
            self._finalize_folder_reception(sender_mac, frame.file_id, buffer_info)
        elif file_type == 'folder_file':
            self._finalize_folder_file_reception(sender_mac, frame.file_id, buffer_info)
        else:
            # Archivo normal (código existente)
            self._finalize_normal_file_reception(sender_mac, frame.file_id, buffer_info)

    def _finalize_folder_reception(self, sender_mac, file_id, buffer_info):
        """NUEVO: Finalizar recepción de carpeta comprimida"""
        fragments = buffer_info['fragments']
        filename = buffer_info['filename']
        original_filename = buffer_info['original_filename']
        compression_method = buffer_info.get('compression_method', 'simple_concat')
        
        # Ordenar y unir fragmentos
        fragments.sort(key=lambda tup: tup[0])
        compressed_data = b''.join([data for seq, data in fragments])
        
        # Guardar archivo comprimido
        with open(filename, 'wb') as f:
            f.write(compressed_data)
        
        # DESCOMPRESIÓN MANUAL
        if compression_method == 'simple_concat':
            try:
                extract_dir = filename.replace('.folder', '_extracted')
                os.makedirs(extract_dir, exist_ok=True)
                
                print(f"[LinkLayerManager] Extrayendo carpeta...")
                offset = 0
                file_count = 0
                
                while offset < len(compressed_data):
                    # Leer longitud de la ruta
                    if offset + 4 > len(compressed_data):
                        break
                        
                    path_len = int.from_bytes(compressed_data[offset:offset+4], 'big')
                    offset += 4
                    
                    # Leer ruta
                    if offset + path_len > len(compressed_data):
                        break
                        
                    relative_path = compressed_data[offset:offset+path_len].decode('utf-8')
                    offset += path_len
                    
                    # Leer longitud de datos
                    if offset + 4 > len(compressed_data):
                        break
                        
                    data_len = int.from_bytes(compressed_data[offset:offset+4], 'big')
                    offset += 4
                    
                    # Leer datos
                    if offset + data_len > len(compressed_data):
                        break
                        
                    file_data = compressed_data[offset:offset+data_len]
                    offset += data_len
                    
                    # Crear directorios y guardar archivo
                    full_path = os.path.join(extract_dir, relative_path)
                    os.makedirs(os.path.dirname(full_path), exist_ok=True)
                    
                    with open(full_path, 'wb') as output_file:
                        output_file.write(file_data)
                    
                    file_count += 1
                    print(f"[LinkLayerManager] Extraído: {relative_path} ({len(file_data)} bytes)")
                
                print(f"[LinkLayerManager] ✓ Carpeta extraída: {extract_dir} ({file_count} archivos)")
                
            except Exception as e:
                print(f"[LinkLayerManager] Error extrayendo carpeta: {e}")
                print(f"[LinkLayerManager] Carpeta comprimida guardada en: {filename}")
        
        # Limpiar buffer
        del self.file_buffers[(sender_mac.lower(), file_id)]

    def _finalize_folder_file_reception(self, sender_mac, file_id, buffer_info):
        """NUEVO: Finalizar recepción de archivo dentro de carpeta"""
        fragments = buffer_info['fragments']
        filename = buffer_info['filename']
        original_filename = buffer_info['original_filename']
        folder_index = buffer_info.get('folder_index', 1)
        total_in_folder = buffer_info.get('total_in_folder', 1)
        
        # Ordenar y unir fragmentos
        fragments.sort(key=lambda tup: tup[0])
        file_data = b''.join([data for seq, data in fragments])
        
        # Guardar archivo
        with open(filename, 'wb') as f:
            f.write(file_data)
        
        print(f"[LinkLayerManager] ✓ Archivo {folder_index}/{total_in_folder}: {original_filename}")
        print(f"[LinkLayerManager]   Guardado en: {filename} ({len(file_data)} bytes)")
        
        # Limpiar buffer
        del self.file_buffers[(sender_mac.lower(), file_id)]

    def _finalize_normal_file_reception(self, sender_mac, file_id, buffer_info):
        """EXISTENTE: Finalizar recepción de archivo normal"""
        fragments = buffer_info['fragments']
        filename = buffer_info['filename']
        original_filename = buffer_info['original_filename']
        
        # Ordenar y unir fragmentos
        fragments.sort(key=lambda tup: tup[0])
        file_data = b''.join([data for seq, data in fragments])
        
        # Guardar en archivo
        with open(filename, 'wb') as f:
            f.write(file_data)
        
        print(f"[LinkLayerManager] Archivo completo {filename} recibido desde {sender_mac}")
        
        # Limpiar buffer
        del self.file_buffers[(sender_mac.lower(), file_id)]

    def _generate_safe_filename(self, filename, sender_mac):
        """NUEVO: Generar nombre de archivo seguro"""
        safe_filename = "".join(c for c in filename if c.isalnum() or c in ('_', '-', ' '))
        return f"received_files/{sender_mac.replace(':', '')}_{safe_filename}"

    def _cleanup_old_buffers(self):
        """Limpiar buffers de archivos viejos periódicamente"""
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

    def list_received_folders(self):
        """NUEVO: Listar carpetas recibidas"""
        received_dir = 'received_files'
        
        if not os.path.exists(received_dir):
            return "No hay archivos o carpetas recibidos"
        
        folders = []
        files = []
        
        # Buscar carpetas extraídas
        for item in os.listdir(received_dir):
            item_path = os.path.join(received_dir, item)
            if os.path.isdir(item_path) and item.endswith('_extracted'):
                folders.append(item)
            elif os.path.isfile(item_path):
                files.append(item)
        
        output = []
        output.append("=== Archivos y Carpetas Recibidos ===")
        
        if folders:
            output.append("\n📁 Carpetas extraídas:")
            for folder in folders:
                folder_path = os.path.join(received_dir, folder)
                # Contar archivos en la carpeta
                file_count = sum(len(files) for _, _, files in os.walk(folder_path))
                output.append(f"  {folder}/ ({file_count} archivos)")
        
        if files:
            output.append("\n📄 Archivos:")
            for file in files:
                file_path = os.path.join(received_dir, file)
                size = os.path.getsize(file_path)
                output.append(f"  {file} ({size} bytes)")
        
        return "\n".join(output) if len(output) > 1 else "No hay archivos recibidos"