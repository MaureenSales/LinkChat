"""
Implementa el sistema de mensajería (mensajes de texto) con soporte para ACK
"""

import time
import json
import threading
from frame import MessageType, MAX_DATA_SIZE
from base64 import b64decode

class Colors:
    """Códigos ANSI para colores"""
    GRAY = '\033[90m'
    BLUE = '\033[94m'
    ENDC = '\033[0m'

class ChatSystem:

    def __init__(self, link_manager, discovery, security=None, ack_system=None):
        
        self.link_manager = link_manager
        self.discovery = discovery
        self.message_history = []
        self.message_metadata = {}
        self.message_buffers_lock = threading.Lock()
        self.security = security
        self.ack_system = ack_system
        
        # Diccionario para tracking de mensajes enviados (para actualizar palomitas)
        self.sent_messages_display = {}  # msg_id -> línea de texto
        self.sent_messages_lock = threading.Lock()

        self.link_manager.register_handler(MessageType.CHAT, self._handle_chat_message)
        self.link_manager.register_handler(MessageType.MSG_DATA, self._handle_chat_message_data)
        self.link_manager.register_handler(MessageType.MSG_START, self._handle_chat_message_start)
        self.link_manager.register_handler(MessageType.MSG_END, self._handler_chat_message_end)
    
    def send_message(self, target_mac, message):
        """Envía un mensaje de chat (simple o fragmentado)"""
        message_bytes = message.encode('utf-8')
        msg_id = self.generate_msg_id()
        
        chat_data = {
            'message': message,
            'timestamp': time.time(),
            'sender_hostname': self.discovery.hostname,
            'total_fragments': 1,
            'msg_id': msg_id
        }
        data = json.dumps(chat_data).encode('utf-8')
        
        # MENSAJE SIMPLE (sin fragmentar)
        if len(data) < MAX_DATA_SIZE:
            self.link_manager.send_message(
                dst_mac=target_mac,
                msg_type=MessageType.CHAT,
                data=data
            )
            
            # Mostrar con palomitas grises y registrar para ACK
            time_str = time.strftime('%H:%M:%S', time.localtime())
            display_text = f"[{time_str}] Tú → {target_mac}: {message} {Colors.GRAY}✓✓{Colors.ENDC}"
            print(f"\n{display_text}")
            print("link-chat> ", end='', flush=True)
            
            # Guardar para actualizar cuando llegue el ACK
            with self.sent_messages_lock:
                self.sent_messages_display[msg_id] = {
                    'time': time_str,
                    'target': target_mac,
                    'message': message
                }
            
            # Registrar mensaje pendiente de ACK
            if self.ack_system:
                self.ack_system.add_pending_message(
                    msg_id=msg_id,
                    target_mac=target_mac,
                    message=message,
                    on_ack_callback=self._on_message_acked
                )
        
        # MENSAJE FRAGMENTADO (sin ACK por ahora)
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
                msg_type=MessageType.MSG_START,
                data=metadata_bytes,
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
                dst_mac=target_mac,
                msg_type=MessageType.MSG_END,
                data=b'',
                sequence=len(fragments) + 1
            )
            
            # Mensajes fragmentados: mostrar sin palomitas (implementación futura)
            print(f"\n📤 Mensaje largo enviado a {target_mac}")
            print("link-chat> ", end='', flush=True)

        self._add_to_history('sent', target_mac, message, self.discovery.profile_name)

    def _on_message_acked(self, msg_id: str, status: str):
        """
        Callback ejecutado cuando se recibe un ACK.
        Actualiza las palomitas de gris a azul.
        """
        with self.sent_messages_lock:
            if msg_id in self.sent_messages_display:
                msg_info = self.sent_messages_display[msg_id]
                
                # Reimprimir el mensaje con palomitas azules
                print(f"\r\033[K", end='')  # Limpiar línea actual
                display_text = (f"[{msg_info['time']}] Tú → {msg_info['target']}: "
                               f"{msg_info['message']} {Colors.BLUE}✓✓{Colors.ENDC}")
                print(f"{display_text}")
                print("link-chat> ", end='', flush=True)
                
                # Limpiar del tracking
                del self.sent_messages_display[msg_id]

    def generate_msg_id(self):
        """Genera un ID único para el mensaje"""
        return f"{self.link_manager.local_mac}:{time.time()}"

    def _handle_chat_message(self, frame, sender_mac):
        """
        Maneja un mensaje CHAT entrante.
        Intenta descifrarlo; si falla, lo trata como un mensaje JSON no cifrado.
        """
        message = ""
        sender_profile_name = "Unknown"
        sender_hostname = "Unknown"
        timestamp = time.time()
        is_secure = False
        msg_id = "Unknown"

        try:
            # Decodificar el payload y parsearlo como JSON
            data_str = frame.data.decode('utf-8')
            chat_data = json.loads(data_str)
            
            # 1. VERIFICAR SI ES UN MENSAJE CIFRADO
            if self.security and 'ciphertext' in chat_data and 'tag' in chat_data:
                try:
                    decrypted_bytes = self.security.decrypt_message(sender_mac, chat_data)
                    message = decrypted_bytes.decode('utf-8')
                    is_secure = True
                    # Obtener información del host
                    host_info = self.discovery.get_host_info(sender_mac)
                    if host_info:
                        sender_profile_name = host_info.get('profile_name', 'Unknown')
                        sender_hostname = host_info.get('hostname', 'Unknown')
                    # El timestamp se recupera del campo 'aad'
                    if 'aad' in chat_data:
                        try:
                            timestamp = float(b64decode(chat_data['aad']).decode('utf-8'))
                        except (ValueError, TypeError):
                            pass
                except ValueError as e:
                    print(f"\n[Security] ⚠️ Error al descifrar mensaje de {sender_mac}: {e}")
                    return
            
            # 2. SI NO, TRATARLO COMO MENSAJE JSON NORMAL (SIN CIFRAR)
            else:
                message = chat_data.get('message', '')
                sender_hostname = chat_data.get('sender_hostname', 'Unknown')
                timestamp = chat_data.get('timestamp', time.time())
                msg_id = chat_data.get('msg_id', '')
                # Obtener profile_name desde discovery
                host_info = self.discovery.get_host_info(sender_mac)
                sender_profile_name = host_info.get('profile_name', sender_hostname) if host_info else sender_hostname

        except (json.JSONDecodeError, UnicodeDecodeError):
            # Fallback por si llega un mensaje que no es JSON
            print("\n[Chat] Recibido mensaje en formato de texto plano no esperado.")
            message = frame.data.decode('utf-8', errors='ignore')
            host_info = self.discovery.get_host_info(sender_mac)
            if host_info:
                sender_profile_name = host_info.get('profile_name', 'Unknown')
                sender_hostname = host_info.get('hostname', 'Unknown')

        # Guardar en el historial y mostrar en pantalla si el mensaje es válido
        if message:
            self._add_to_history('received', sender_mac, message, sender_profile_name)
            time_str = time.strftime('%H:%M:%S', time.localtime(timestamp))
            secure_indicator = "🔒" if is_secure else ""
            
            # Mostrar con profile_name
            print(f"\n{secure_indicator}[{time_str}] {sender_profile_name} ({sender_mac}): {message}")
            print("link-chat> ", end='', flush=True)
            
            # ENVIAR ACK si tenemos el sistema de ACK y el msg_id
            if self.ack_system and msg_id and msg_id != "Unknown":
                self.ack_system.send_ack(target_mac=sender_mac, msg_id=msg_id, status='ok')

    def _handle_chat_message_start(self, frame, sender_mac):
        """
        Maneja el inicio de un mensaje fragmentado.
        Guarda la metadata, incluyendo si el mensaje está cifrado (tiene campos de seguridad).
        """
        key = sender_mac.lower()
        is_secure = False

        try:
            metadata = json.loads(frame.data.decode('utf-8'))
            total_fragments = metadata.get('total_fragments', 0)
            sender_hostname = metadata.get('sender_hostname', 'Unknown')
            timestamp = metadata.get('timestamp', time.time())
            
            # Detectar si la metadata corresponde a un mensaje cifrado
            if self.security and 'ciphertext' in metadata and 'tag' in metadata:
                is_secure = True
                
                # Para mensajes cifrados, el timestamp se recupera del campo 'aad'
                if 'aad' in metadata:
                    try:
                        timestamp = float(b64decode(metadata['aad']).decode('utf-8'))
                    except (ValueError, TypeError):
                        pass

        except:
            print(f"[Chat] Error parseando metadata de mensaje fragmentado")
            return
        
        with self.message_buffers_lock:
            self.message_metadata[key] = {
                'fragments': [],
                'total_fragments': total_fragments,
                'sender_hostname': sender_hostname,
                'timestamp': timestamp,
                'is_secure': is_secure,
                'security_metadata': metadata if is_secure else None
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
            is_secure = buffer_info['is_secure']
            security_metadata = buffer_info['security_metadata']
            
            # Limpiar buffer inmediatamente
            del self.message_metadata[key]
        
        # Obtener profile_name del discovery
        host_info = self.discovery.get_host_info(sender_mac)
        sender_profile_name = host_info.get('profile_name', sender_hostname) if host_info else sender_hostname
        
        # Ordenar fragmentos por secuencia
        fragments.sort(key=lambda tup: tup[0])
        
        # Ensamblar mensaje completo (cifrado o sin cifrar)
        message_bytes = b''.join([data for seq, data in fragments])
        
        # DESCIFRAR SI ES NECESARIO
        message = None
        if is_secure and self.security and security_metadata:
            # Reconstruir el objeto de seguridad incluyendo el mensaje_bytes (el ciphertext)
            decryption_payload = {
                'ciphertext': message_bytes,
                'tag': security_metadata['tag'],
                'aad': security_metadata['aad']
            }
            try:
                decrypted_bytes = self.security.decrypt_message(sender_mac, decryption_payload)
                message = decrypted_bytes.decode('utf-8')
            except ValueError as e:
                print(f"\n[Security] ⚠️ Error al descifrar mensaje fragmentado de {sender_mac}: {e}")
                return
        else:
            # Mensaje no cifrado
            try:
                message = message_bytes.decode('utf-8')
            except UnicodeDecodeError:
                print(f"[Chat] Error decodificando mensaje fragmentado")
                return
        
        if not message:
             print(f"[Chat] Mensaje fragmentado inválido o vacío de {sender_mac}")
             return

        # Agregar al historial con profile_name
        self._add_to_history('received', sender_mac, message, sender_profile_name)
        
        # Mostrar mensaje con profile_name
        time_str = time.strftime('%H:%M:%S', time.localtime(timestamp))
        secure_indicator = "🔒" if is_secure else ""
        
        print(f"\n{secure_indicator}✓ Mensaje completo recibido!")
        print(f"[{time_str}] {sender_profile_name} ({sender_mac}):")
        print(f"{message}")
        print("link-chat> ", end='', flush=True)
        
        # TODO: ACK para mensajes fragmentados (implementación futura)

    def _add_to_history(self, direction, mac, message, display_name):
        """
        display_name puede ser profile_name o hostname según corresponda
        """
        entry = {
            'direction': direction,
            'mac': mac,
            'display_name': display_name,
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
        display_name = host_info.get('profile_name', 'Unknown') if host_info else 'Unknown'
        
        conversation = self.get_conversation(mac)
        
        if not conversation:
            print(f"No hay conversación con {display_name} ({mac})")
            return
        
        print(f"\n╔══ Conversación con {display_name} ({mac}) ═══╗")
        
        for entry in conversation:
            time_str = time.strftime('%H:%M:%S', time.localtime(entry['timestamp']))
            direction_symbol = "→" if entry['direction'] == 'sent' else "←"
            
            print(f"[{time_str}] {direction_symbol} {entry['message']}")
        
        print("╚" + "═" * 50 + "╝")

    def broadcast_message(self, message):
        """
        Envía un mensaje broadcast a todos los hosts conocidos
        """
        hosts = self.discovery.discovered_hosts
        
        if not hosts:
            print("No hay hosts descubiertos para enviar mensaje broadcast")
            return 0
        
        sent_count = 0
        
        for mac in hosts.keys():
            self.send_message(mac, f"[BROADCAST] {message}")
            sent_count += 1
        
        print(f"📢 Mensaje broadcast enviado a {sent_count} hosts")
        return sent_count