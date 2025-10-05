"""
Implementa la transferencia de archivos fragmentados
"""

from frame import MessageType, MAX_DATA_SIZE
import os
import time 
import json

class FileTransferManager:

    def __init__(self, link_manager):
        self.link_manager = link_manager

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