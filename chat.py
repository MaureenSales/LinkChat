"""
Implementa el sistema de mensajería (mensajes de texto)
"""

import time
import json
import threading
from frame import MessageType

class ChatSystem:

    def __init__(self, link_manager, discovery):
        
        self.link_manager = link_manager
        self.discovery = discovery
        self.message_history = []

        self.link_manager.register_handler(MessageType.CHAT, self._handle_chat_message)

    def send_message(self, target_mac, message):

        chat_data = {
                'message':message,
                'timestamp':time.time(),
                'sender_hostname':self.discovery.hostname
            }
        
        data = json.dumps(chat_data).encode('utf-8')

        self.link_manager.send_message(
                dst_mac=target_mac,
                msg_type=MessageType.CHAT,
                data=data
            )
        self._add_to_history('sent', target_mac, message,self.discovery.hostname)

    def _handle_chat_message(self, frame, sender_mac):
        chat_data = json.loads(frame.data.decode('utf-8'))
            
        message = chat_data.get('message', '')
        timestamp = chat_data.get('timestamp', time.time())
        sender_hostname = chat_data.get('sender_hostname', 'Unknown')

        self._add_to_history('received', sender_mac, message, sender_hostname)

        time_str = time.strftime('%H:%M:%S', time.localtime(timestamp))
        print(f"\n[{time_str}] {sender_hostname} ({sender_mac}): {message}")

    def _add_to_history(self, direction, mac, message, hostname):
        entry = {
            'direction': direction,
            'mac': mac,
            'hostname': hostname,
            'message': message,
            'timestamp': time.time()
        }
        
        self.message_history.append(entry)
        
        # Mantener solo los últimos 100 mensajes
        if len(self.message_history) > 100:
            self.message_history.pop(0)

    def get_conversation(self, mac, limit=20):
        """
        Obtiene el historial de conversación con un host específico
        """
        conversation = []
        
        for entry in reversed(self.message_history):
            if entry['mac'].lower() == mac.lower():
                conversation.append(entry)
                if len(conversation) >= limit:
                    break
        
        return list(reversed(conversation))
    
    def show_conversation(self, mac):
        """
        Muestra el historial de conversación con un host
        """
        host_info = self.discovery.get_host_info(mac)
        hostname = host_info['hostname'] if host_info else 'Unknown'
        
        conversation = self.get_conversation(mac)
        
        if not conversation:
            print(f"No hay conversación con {hostname} ({mac})")
            return
        
        print(f"\n=== Conversación con {hostname} ({mac}) ===")
        
        for entry in conversation:
            time_str = time.strftime('%H:%M:%S', time.localtime(entry['timestamp']))
            direction_symbol = "→" if entry['direction'] == 'sent' else "←"
            
            print(f"[{time_str}] {direction_symbol} {entry['message']}")

    def broadcast_message(self, message):
        """
        Envía un mensaje broadcast a todos los hosts conocidos
        
        Args:
            message (str): Mensaje a enviar
            
        Returns:
            int: Número de hosts a los que se envió el mensaje
        """
        hosts = self.discovery.discovered_hosts
        
        if not hosts:
            print("No hay hosts descubiertos para enviar mensaje broadcast")
            return 0
        
        sent_count = 0
        
        for mac in hosts.keys():
            self.send_message(mac, f"[BROADCAST] {message}")
            sent_count += 1
        
        print(f"Mensaje broadcast enviado a {sent_count} hosts")
        return sent_count