from dataclasses import dataclass
import time
from typing import Dict, Callable, Optional
import threading
from frame import MessageType
import json

@dataclass
class PendingMessage:
    msg_id: str
    target_mac: str
    message: str
    timestamp: float
    retry_count: int = 0
    max_retries: int = 1
    timeout: float = 5.0
    on_ack_callback: Optional[Callable] = None

    def should_retry(self) -> bool:
        return (time.time() - self.timestamp > self.timeout and self.retry_count < self.max_retries)

    def is_expired(self) -> bool:
        return self.retry_count >= self.max_retries
    

class AckSystem:

    def __init__(self, link_manager):
        self.link_manager = link_manager
        self.pending_messages: Dict[str, PendingMessage] = {}
        self.lock = threading.Lock()
        self.running = False
        self.retry_thread = None
        
        self.link_manager.register_handler(MessageType.ACK, self._handle_ack)

    def add_pending_message(self, msg_id: str, target_mac: str, 
                            message: str, on_ack_callback: Optional[Callable] = None,
                            timeout: float = 5.0):
        """
        Agrega un mensaje pendiente de confirmación
        
        Args:
            msg_id: ID único del mensaje
            target_mac: MAC del destinatario
            message: Contenido del mensaje
            on_ack_callback: Función a ejecutar cuando se reciba el ACK
            timeout: Tiempo de espera para el ACK
        """
        with self.lock:
            self.pending_messages[msg_id] = PendingMessage(
                msg_id=msg_id,
                target_mac=target_mac,
                message=message,
                timestamp=time.time(),
                on_ack_callback=on_ack_callback,
                timeout=timeout
            )
    
    def _handle_ack(self, frame, sender_mac):
        """Maneja la recepción de un ACK"""
        try:
            ack_data = json.loads(frame.data.decode('utf-8')) 
            msg_id = ack_data.get('msg_id')
            status = ack_data.get('status', 'ok')

            if not msg_id: 
                return
            
            with self.lock:
                if msg_id in self.pending_messages:
                    pending = self.pending_messages[msg_id]
                    
                    # Ejecutar callback si existe
                    if pending.on_ack_callback:
                        try:
                            pending.on_ack_callback(msg_id, status)
                        except Exception as e:
                            print(f"Error en callback de ACK: {e}")
                    
                    # Eliminar de pendientes
                    del self.pending_messages[msg_id]
                    
        except Exception as e:
            print(f"Error procesando ACK: {e}")

    def send_ack(self, target_mac: str, msg_id: str, status: str = 'ok'):
        """
        Envía un ACK al remitente
        
        Args:
            target_mac: MAC del remitente original
            msg_id: ID del mensaje a confirmar
            status: Estado del ACK ('ok', 'error', etc)
        """
        ack_data = {
            'msg_id': msg_id,
            'status': status,
            'timestamp': time.time()
        }

        data = json.dumps(ack_data).encode('utf-8')

        self.link_manager.send_message(
            dst_mac=target_mac,
            msg_type=MessageType.ACK,
            data=data
        )
    
    def is_pending(self, msg_id: str) -> bool:
        """Verifica si un mensaje está pendiente de ACK"""
        with self.lock:
            return msg_id in self.pending_messages
    
    def get_pending_count(self) -> int:
        """Retorna la cantidad de mensajes pendientes"""
        with self.lock:
            return len(self.pending_messages)
    
    # Métodos para implementación futura de retry
    def start_retry(self): 
        """TODO: Implementación futura de sistema de reintentos"""
        pass
    
    def stop_retry(self): 
        """TODO: Implementación futura de sistema de reintentos"""
        pass
    
    def _retry_loop(self): 
        """TODO: Implementación futura de sistema de reintentos"""
        pass