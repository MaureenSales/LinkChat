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

    def close(self):
        """Cierra el gestor"""
        self.stop_listening()
        self.link_layer.close()

    @property
    def local_mac(self):
        """Obtiene la MAC local"""
        return self.link_layer.local_mac