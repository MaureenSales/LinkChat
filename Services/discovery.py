"""
Implementa el descubrimiento de hosts Link-Chat en la red local usando broadcast.
"""

import time
import json
import threading
import socket
from frame import MessageType

class HostDiscovery:

    def __init__(self, link_manager):
        self.link_manager = link_manager
        self.discovered_hosts = {}  # MAC -> (host_name, last_seen, capabilities)
        self.hostname = self._get_hostname()
        self.capabilities = ['chat', 'file_transfer']
        self.profile_name = self.hostname
        self.description = " "
        self.running = True  

        self.link_manager.register_handler(MessageType.DISCOVERY, self._handle_discovery)
        self.link_manager.register_handler(MessageType.DISCOVERY_REPLY, self._handle_discovery_reply)

    def _get_hostname(self):
        """Obtiene hostname del sistema """
        return socket.gethostname()
    
    def discover_hosts(self, timeout=3.0):
        """Inicia el descubrimiento de hosts en la red local"""

        # Limpiar hosts anteriores
        self.discovered_hosts.clear()

        discovery_data = {
            'hostname': self.hostname,
            'profile_name': self.profile_name,
            'description': self.description,
            'capabilities': self.capabilities,
            'timestamp': time.time()
        }

        data = json.dumps(discovery_data).encode('utf-8')
        self.link_manager.send_message(
                dst_mac='ff:ff:ff:ff:ff:ff',
                msg_type=MessageType.DISCOVERY,
                data=data
            )
        time.sleep(timeout)

        return dict(self.discovered_hosts)

    def _handle_discovery(self, frame, sender_mac):
        """Maneja mensajes de descubrimiento entrantes"""

        discovery_data = json.loads(frame.data.decode('utf-8'))

        reply_data = {
                'hostname': self.hostname,
                'capabilities': self.capabilities,
                'timestamp': time.time(),
                'profile_name': self.profile_name,
                'description': self.description
            }

        reply_payload = json.dumps(reply_data).encode('utf-8')

        self.link_manager.send_message(
                dst_mac=sender_mac,
                msg_type=MessageType.DISCOVERY_REPLY,
                data=reply_payload
            )
        self._add_discovered_host(sender_mac, discovery_data)

    def _handle_discovery_reply(self, frame, sender_mac):
        """Maneja las respuestas a mensajes de descubrimientos"""

        reply_data = json.loads(frame.data.decode('utf-8'))

        self._add_discovered_host(sender_mac, reply_data)
    
    def _add_discovered_host(self, mac, host_data):
        """Agrega un host descubierto a la lista"""
        
        self.discovered_hosts[mac.lower()] = {
            'hostname': host_data.get('hostname', 'Unknown'),
            'profile_name': host_data.get('profile_name', 'Unknown'),
            'description': host_data.get('description', 'Unknown'),
            'capabilities': host_data.get('capabilities', []),
            'last_seen': time.time(),
            'first_seen': host_data.get('timestamp', time.time())
        }

    def get_discovered_hosts(self):  
        return dict(self.discovered_hosts)  

    def get_host_info(self, mac):
        return self.discovered_hosts.get(mac.lower())
    
    def change_profile_name(self, name):
        self.profile_name = name
    
    def save_description(self, description):
        self.description = description

    def is_host_online(self, mac, max_age=3000):
        host_info = self.get_host_info(mac)
        if not host_info: 
            return False
        age = time.time() - host_info['last_seen']
        return age <= max_age
    
    def start_periodic_discovery(self, interval=60):
       
        discovery_thread = threading.Thread(
            target=self.periodic_discover, 
            args=(interval,), 
            daemon=True
        )
        discovery_thread.start()

    def periodic_discover(self, interval):
        
        while self.running:
            time.sleep(interval)
            if self.running:  # Verificar nuevamente después del sleep
                self.discover_hosts(timeout=2.0)
    
    def stop(self):
        """Detiene el descubrimiento periódico"""
        self.running = False

    def list_hosts(self):
        """
        Lista hosts descubiertos en formato amigable
        
        Returns:
            str: Lista formateada de hosts
        """
        if not self.discovered_hosts:
            return "No hay hosts descubiertos"
        
        output = []
        output.append("=== Hosts Descubiertos ===")
        
        for mac, info in self.discovered_hosts.items():
            age = time.time() - info['last_seen']
            status = "Online" if self.is_host_online(mac) else "Offline"
            
            output.append(f"MAC: {mac.upper()}")
            output.append(f"  Hostname: {info['hostname']}")
            output.append(f"  Capacidades: {', '.join(info['capabilities'])}")
            output.append(f"  Estado: {status} (visto hace {age:.0f}s)")
            output.append(f"  Nombre: {info['profile_name']}")
            output.append(f"  Descripcion: {info['description']}")
            output.append("")
        
        return "\n".join(output)