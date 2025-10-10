"""
Implementación completa de envío de archivos y carpetas
"""

from frame import MessageType, MAX_DATA_SIZE
import os
import time 
import json

class FileTransferManager:
    def __init__(self, link_manager):
        self.link_layer = link_manager

    def send_file(self, dst_mac, filepath, file_id=1):
        """Envía un archivo individual"""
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

            metadata = json.dumps({
                'filename': os.path.basename(filepath),
                'total_fragments': len(fragments),
                'file_size': file_size,
                'type': 'file'
            }).encode('utf-8')
        
            self.link_layer.send_message(dst_mac, MessageType.FILE_START, metadata, 
                                     sequence=0, file_id=file_id)

            for i, frag in enumerate(fragments, start=1):
                self.link_layer.send_message(dst_mac, MessageType.FILE_DATA, frag, 
                                         sequence=i, file_id=file_id)
                time.sleep(0.01)

            self.link_layer.send_message(dst_mac, MessageType.FILE_END, b'', 
                                     sequence=len(fragments)+1, file_id=file_id)

            print(f"[FileTransfer] Archivo '{filepath}' enviado a {dst_mac} en {len(fragments)} fragmentos.")
            return True
        
        except Exception as e:
            print(f"[FileTransfer] Error enviando archivo: {e}")
            return False

    def send_folder(self, dst_mac, folder_path, folder_id=1, compress=True):
        """ENVÍO DE CARPETAS """
        if not os.path.isdir(folder_path):
            print(f"[FileTransfer] Carpeta no encontrada: {folder_path}")
            return False
        
        try:
            folder_name = os.path.basename(folder_path)
            print(f"[FileTransfer] Preparando carpeta '{folder_name}' para enviar a {dst_mac}")
            
            if compress:
                return self._send_folder_compressed(dst_mac, folder_path, folder_id)
            else:
                return self._send_folder_raw(dst_mac, folder_path, folder_id)
                
        except Exception as e:
            print(f"[FileTransfer] Error enviando carpeta: {e}")
            return False

    def _send_folder_compressed(self, dst_mac, folder_path, folder_id):
        """COMPRESIÓN MANUAL DE CARPETA """
        try:
            folder_name = os.path.basename(folder_path)
            
            # COMPRESIÓN SIMPLE: Concatenar archivos con headers
            print(f"[FileTransfer] Comprimiendo carpeta '{folder_name}'...")
            
            # Obtener lista de archivos
            files_data = []
            total_uncompressed = 0
            
            for root, dirs, files in os.walk(folder_path):
                for file in files:
                    file_path = os.path.join(root, file)
                    relative_path = os.path.relpath(file_path, folder_path)
                    
                    # Leer archivo
                    with open(file_path, 'rb') as f:
                        content = f.read()
                    
                    # FORMATO DE COMPRESIÓN SIMPLE:
                    # [LONGITUD_RUTA:4bytes][RUTA][LONGITUD_DATOS:4bytes][DATOS]
                    path_bytes = relative_path.encode('utf-8')
                    path_len = len(path_bytes).to_bytes(4, 'big')
                    data_len = len(content).to_bytes(4, 'big')
                    
                    # Empaquetar: header + ruta + header + datos
                    packed_file = path_len + path_bytes + data_len + content
                    files_data.append(packed_file)
                    total_uncompressed += len(content)
                    
                    print(f"[FileTransfer] Agregando: {relative_path} ({len(content)} bytes)")
            
            # Unir todos los archivos
            compressed_data = b''.join(files_data)
            compressed_size = len(compressed_data)
            
            print(f"[FileTransfer] Carpeta 'comprimida': {compressed_size} bytes (original: {total_uncompressed})")
            
            # Dividir en fragmentos
            fragments = []
            for i in range(0, len(compressed_data), MAX_DATA_SIZE):
                fragments.append(compressed_data[i:i + MAX_DATA_SIZE])
            
            # METADATA ESPECIAL para carpetas
            metadata = json.dumps({
                'filename': folder_name + '.folder',
                'total_fragments': len(fragments),
                'file_size': compressed_size,
                'type': 'folder',
                'compressed': True,
                'compression_method': 'simple_concat',  # Método propio
                'original_size': total_uncompressed,
                'file_count': len(files_data)
            }).encode('utf-8')
            
            # Enviar inicio
            self.link_layer.send_message(dst_mac, MessageType.FILE_START, metadata, 
                                     sequence=0, file_id=folder_id)
            
            # Enviar fragmentos con progreso
            for i, frag in enumerate(fragments, start=1):
                self.link_layer.send_message(dst_mac, MessageType.FILE_DATA, frag, 
                                         sequence=i, file_id=folder_id)
                
                # Mostrar progreso
                if i % 10 == 0 or i == len(fragments):
                    progress = (i / len(fragments)) * 100
                    print(f"[FileTransfer] Progreso: {i}/{len(fragments)} fragmentos ({progress:.1f}%)")
                
                time.sleep(0.01)
            
            # Enviar fin
            self.link_layer.send_message(dst_mac, MessageType.FILE_END, b'', 
                                     sequence=len(fragments)+1, file_id=folder_id)
            
            print(f"[FileTransfer] ✓ Carpeta '{folder_name}' enviada exitosamente")
            return True
            
        except Exception as e:
            print(f"[FileTransfer] Error comprimiendo carpeta: {e}")
            return False

    def _send_folder_raw(self, dst_mac, folder_path, folder_id):
        """ENVÍO SIN COMPRESIÓN - Archivo por archivo"""
        try:
            print(f"[FileTransfer] Enviando carpeta sin comprimir...")
            
            # Obtener lista de archivos
            files_to_send = []
            total_size = 0
            
            for root, dirs, files in os.walk(folder_path):
                for file in files:
                    file_path = os.path.join(root, file)
                    relative_path = os.path.relpath(file_path, folder_path)
                    file_size = os.path.getsize(file_path)
                    
                    files_to_send.append({
                        'path': file_path,
                        'relative_path': relative_path,
                        'size': file_size
                    })
                    total_size += file_size
            
            print(f"[FileTransfer] Encontrados {len(files_to_send)} archivos, total: {total_size} bytes")
            
            # ENVIAR MANIFEST primero
            files_metadata = json.dumps({
                'type': 'folder_manifest',
                'folder_name': os.path.basename(folder_path),
                'total_files': len(files_to_send),
                'total_size': total_size,
                'files': files_to_send
            }).encode('utf-8')
            
            # Enviar manifest
            self.link_layer.send_message(dst_mac, MessageType.FILE_START, files_metadata, 
                                     sequence=0, file_id=folder_id)
            
            # Enviar cada archivo individualmente
            for i, file_info in enumerate(files_to_send, start=1):
                print(f"[FileTransfer] Enviando archivo {i}/{len(files_to_send)}: {file_info['relative_path']}")
                
                # ID único para cada archivo
                file_id_individual = folder_id * 1000 + i
                
                # Metadata individual
                file_metadata = json.dumps({
                    'filename': file_info['relative_path'],
                    'size': file_info['size'],
                    'type': 'folder_file',
                    'folder_index': i,
                    'total_in_folder': len(files_to_send)
                }).encode('utf-8')
                
                # Enviar archivo individual
                success = self._send_single_file(dst_mac, file_info['path'], file_id_individual, file_metadata)
                
                if not success:
                    print(f"[FileTransfer] ❌ Error enviando {file_info['relative_path']}")
                    return False
                
                print(f"[FileTransfer] ✓ {file_info['relative_path']} enviado")
            
            print(f"[FileTransfer] ✓ Carpeta completa enviada ({len(files_to_send)} archivos)")
            return True
            
        except Exception as e:
            print(f"[FileTransfer] Error enviando carpeta raw: {e}")
            return False

    def _send_single_file(self, dst_mac, file_path, file_id, metadata):
        """Enviar archivo individual con metadata personalizada"""
        try:
            file_size = os.path.getsize(file_path)
            
            with open(file_path, 'rb') as f:
                fragments = []
                while True:
                    chunk = f.read(MAX_DATA_SIZE)
                    if not chunk:
                        break
                    fragments.append(chunk)
            
            # Enviar con metadata personalizada
            self.link_layer.send_message(dst_mac, MessageType.FILE_START, metadata, 
                                     sequence=0, file_id=file_id)
            
            # Enviar fragmentos
            for i, frag in enumerate(fragments, start=1):
                self.link_layer.send_message(dst_mac, MessageType.FILE_DATA, frag, 
                                         sequence=i, file_id=file_id)
                time.sleep(0.01)
            
            # Enviar fin
            self.link_layer.send_message(dst_mac, MessageType.FILE_END, b'', 
                                     sequence=len(fragments)+1, file_id=file_id)
            
            return True
            
        except Exception as e:
            print(f"[FileTransfer] Error enviando archivo individual: {e}")
            return False