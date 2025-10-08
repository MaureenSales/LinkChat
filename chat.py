"""
Implementa el sistema de mensajería (mensajes de texto)
"""

import time
import json
import threading
from frame import MessageType, MAX_DATA_SIZE

class ChatSystem:

    def __init__(self, link_manager, discovery):
        
        self.link_manager = link_manager
        self.discovery = discovery
        self.message_history = []
        self.message_metadata = {}
        self.message_buffers_lock = threading.Lock()

        self.link_manager.register_handler(MessageType.CHAT, self._handle_chat_message)
        self.link_manager.register_handler(MessageType.MSG_DATA, self._handle_chat_message_data)
        self.link_manager.register_handler(MessageType.MSG_START, self._handle_chat_message_start)
        self.link_manager.register_handler(MessageType.MSG_END, self._handler_chat_message_end)
    

    def send_message(self, target_mac, message):

        message_bytes = message.encode('utf-8')
        
        chat_data = {
                'message': message,
                'timestamp': time.time(),
                'sender_hostname': self.discovery.hostname,
                'total_fragments': 1
            }
        data = json.dumps(chat_data).encode('utf-8')
        
        if len(data) < MAX_DATA_SIZE:
            self.link_manager.send_message(
                    dst_mac=target_mac,
                    msg_type=MessageType.CHAT,
                    data=data
                )
        else:
            fragments = []
            offset = 0
            while offset < len(message_bytes):
                chunk = message_bytes[offset:offset + MAX_DATA_SIZE]
                fragments.append(chunk)
                offset += MAX_DATA_SIZE
                
            chat_data['total_fragments'] = len(fragments)
            chat_data.pop('message', None)
            metadata_bytes = json.dumps(chat_data).encode('utf-8')

            self.link_manager.send_message(
                dst_mac=target_mac,
                msg_type= MessageType.MSG_START,
                data = metadata_bytes,
                sequence=0
            )

            for i, fragment in enumerate(fragments, start=1):
                self.link_manager.send_message(
                    dst_mac=target_mac,
                    msg_type=MessageType.MSG_DATA,
                    data=fragment,
                    sequence=i
                )
                time.sleep(0.005)
            
            self.link_manager.send_message(
                dst_mac =target_mac,
                msg_type = MessageType.MSG_END,
                data=b'',
                sequence = len(fragments) + 1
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

    def _handle_chat_message_start(self, frame, sender_mac):

        key = sender_mac.lower()
        
        try:
            metadata = json.loads(frame.data.decode('utf-8'))
            total_fragments = metadata.get('total_fragments', 0)
            sender_hostname = metadata.get('sender_hostname', 'Unknown')
            timestamp = metadata.get('timestamp', time.time())
        except:
            print(f"[Chat] Error parseando metadata de mensaje fragmentado")
            return
        
        with self.message_buffers_lock:
            self.message_metadata[key] = {
                'fragments': [],
                'total_fragments': total_fragments,
                'sender_hostname': sender_hostname,
                'timestamp': timestamp
            }

    def _handle_chat_message_data(self, frame, sender_mac):
        
        key = sender_mac.lower()
        
        with self.message_buffers_lock:
            if key not in self.message_metadata:
                print(f"[Chat] Fragmento recibido sin inicio (mensaje_id={frame.file_id})")
                return
            
            if not frame.verify_checksum():
                print(f"[Chat] Checksum inválido en fragmento {frame.sequence}")
                return
            
            self.message_metadata[key]['fragments'].append((frame.sequence, frame.data))
            
            # Mostrar progreso
            buffer_info = self.message_metadata[key]
            current = len(buffer_info['fragments'])
            total = buffer_info['total_fragments']
            
            if total > 0:
                progress = (current / total) * 100
                print(f"📊 Progreso: {current}/{total} fragmentos ({progress:.1f}%)", end='\r')
        

    def _handler_chat_message_end(self, frame, sender_mac):

        key = sender_mac.lower()
        
        with self.message_buffers_lock:
            if key not in self.message_metadata:
                print(f"[Chat] Fin de mensaje sin inicio (mensaje_id={frame.file_id})")
                return
            
            buffer_info = self.message_metadata[key]
            fragments = buffer_info['fragments'][:]
            sender_hostname = buffer_info['sender_hostname']
            timestamp = buffer_info['timestamp']
        
        # Ordenar fragmentos por secuencia
        fragments.sort(key=lambda tup: tup[0])
        
        # Ensamblar mensaje completo
        message_bytes = b''.join([data for seq, data in fragments])
        
        try:
            message = message_bytes.decode('utf-8')
        except UnicodeDecodeError:
            print(f"[Chat] Error decodificando mensaje fragmentado")
            with self.message_buffers_lock:
                del self.message_buffers[key]
            return
        
        # Agregar al historial
        self._add_to_history('received', sender_mac, message, sender_hostname)
        
        # Mostrar mensaje
        time_str = time.strftime('%H:%M:%S', time.localtime(timestamp))
        print(f"\n✓ Mensaje completo recibido!")
        print(f"[{time_str}] {sender_hostname} ({sender_mac}):")
        print(f"{message}")
        
        # Limpiar buffer
        with self.message_buffers_lock:
            del self.message_metadata[key]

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