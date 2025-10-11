from abc import ABC, abstractmethod
from dataclasses import dataclass

class Command(ABC):
     @abstractmethod
     def execute(self, *args, **kwargs):
         pass


class Help(Command):

    def execute(self, *args, **kwargs):
        """Muestra la ayuda de comandos"""
        help_text = """
=== Comandos Disponibles ===

Descubrimiento:
  discover              - Buscar hosts Link-Chat en la red
  list, hosts          - Listar hosts descubiertos

Mensajería:
  send <MAC> <mensaje> - Enviar mensaje a un host específico
  broadcast <mensaje>  - Enviar mensaje a todos los hosts

Archivos:
  sendfile <MAC> <archivo> - Enviar archivo a un host
  sendfolder <MAC> <carpeta> [comprimir] - Enviar carpeta completa
  listfiles             - Listar archivos y carpetas recibidas

Seguridad:
  secure <MAC>              - Establecer canal seguro con un host
  securesend <MAC> <msg>    - Enviar mensaje cifrado
  sessions                  - Ver sesiones seguras activas

Historial:
  conversation <MAC>   - Ver conversación con un host
  conv <MAC>          - Alias para conversation

Información:
  info                - Mostrar información del sistema

Perfil:
    profilename       - Cambiar nombre de perfil de usuario
    description       - Agregar o cambiar descripción del perfil 

Sistema:
  clear               - Limpiar pantalla
  help                - Mostrar esta ayuda
  quit, exit          - Salir de la aplicación

Ejemplos:
  send aa:bb:cc:dd:ee:ff Hola, ¿cómo estás?
  sendfile aa:bb:cc:dd:ee:ff documento.pdf
  sendfolder aa:bb:cc:dd:ee:ff /ruta/mi_carpeta
  sendfolder aa:bb:cc:dd:ee:ff /ruta/mi_carpeta false  # Sin compresión
    """
        print(help_text)

@dataclass
class Discover(Command):
    discovery: 'HostDiscovery'

    def execute(self, *args, **kwargs):
        print("Buscando hosts Link-Chat en la red...")
        hosts = self.discovery.discover_hosts(timeout=3.0)
        if hosts:
            print(f"Se encontraron {len(hosts)} hosts:")
            print(self.discovery.list_hosts())
        else:
            print("No se encontraron hosts Link-Chat en la red")

@dataclass
class ListHost(Command):
    discovery: 'HostDiscovery'

    def execute(self, *args, **kwargs):
        hosts = self.discovery.discovered_hosts
        
        if hosts:
            print(self.discovery.list_hosts())
        else:
            print("No hay hosts descubiertos. Ejecute 'discover' primero.")

@dataclass
class EstablishSecureChannel(Command):
    security: 'SecurityLayer'
    target_mac: str

    def execute(self, *args, **kwargs):
    
        print(f"Estableciendo canal seguro con {self.target_mac}...")
        self.security.exchange_keys(self.target_mac)
        print("Intercambio de claves iniciado. Espere unos segundos...")

@dataclass 
class SendSecureMsg(Command):
    security: 'SecurityLayer'
    link_manager: 'LinkLayerManager'
    target_mac: str
    message: str

    def execute(self, *args, **kwargs):
        
        # Verificar que existe canal seguro
        if not self.security.has_session_key(self.target_mac):
            print(f"⚠️  No hay canal seguro con {self.target_mac}")
            print("Ejecute primero: secure " + self.target_mac)
            return
        
        try:
            # Cifrar mensaje
            plaintext = self.message.encode('utf-8')
            encrypted_msg = self.security.encrypt_message(self.target_mac, plaintext)
            
            # Enviar como JSON
            import json
            data = json.dumps(encrypted_msg).encode('utf-8')
            self.link_manager.send_message(
                dst_mac=self.target_mac,
                msg_type=self.security.MessageType.CHAT,  # Reusar tipo CHAT
                data=data
            )
            
            print(f"🔒 Mensaje cifrado enviado a {self.target_mac}")
            
        except Exception as e:
            print(f"Error cifrando mensaje: {e}")

@dataclass
class ShowSessions(Command):
    security: 'SecurityLayer'
    discovery: 'HostDiscovery'

    def execute(self, *args, **kwargs):
        info = self.security.get_session_info()
        
        print("\n=== Sesiones Seguras ===")
        print(f"Sesiones activas: {info['active_sessions']}")
        print(f"Peers conocidos: {info['known_peers']}")
        
        if info['sessions']:
            print("\nHosts con canal seguro:")
            for mac in info['sessions']:
                host_info = self.discovery.get_host_info(mac)
                hostname = host_info['hostname'] if host_info else 'Unknown'
                print(f"  🔐 {mac} ({hostname})")
        else:
            print("No hay sesiones activas")

@dataclass
class SendMesg(Command):
    chat_system: 'ChatSystem'
    target_mac: str
    message: str

    def execute(self, *args, **kwargs):

        self.chat_system.send_message(self.target_mac, self.message)

@dataclass
class Broadcast(Command):
    chat_system: 'ChatSystem'
    message: str

    def execute(self, *args, **kwargs):
        self.chat_system.broadcast_message(self.message)

@dataclass
class ShowConversation(Command):
    chat_system: 'ChatSystem'
    target_mac: str

    def execute(self, *args, **kwargs):
        
        self.chat_system.show_conversation(self.target_mac)

@dataclass
class SendFile(Command):
    file_transfer: 'FileTransferManager'
    target_mac: str
    file_path: str

    def execute(self, *args, **kwargs):
        
        import os
        if not os.path.isfile(self.filepath):
            print(f"Archivo no encontrado: {self.file_path}")
            return
        
        self.file_transfer.send_file(self.target_mac, self.file_path)

@dataclass
class SendFolder(Command):
    file_transfer: 'FileTransferManager'
    target_mac: str
    folder_path: str
    compress: bool

    def execute(self, *args, **kwargs):

        import os
        if not os.path.isdir(self.folder_path):
            print(f"Carpeta no encontrada: {self.folder_path}")
            return
        
        print(f"Enviando carpeta '{os.path.basename(self.folder_path)}' a {self.target_mac}")
        print(f"Ruta completa: {self.folder_path}")
        print(f"Compresión: {'Sí' if self.compress else 'No'}")
        
        success = self.file_transfer.send_folder(self.target_mac, self.folder_path, self.compress)
        
        if success:
            print(f"✅ Carpeta enviada exitosamente")
        else:
            print(f"❌ Error enviando carpeta")

@dataclass
class ListFile(Command):
    file_transfer: 'FileTransferManager'

    def execute(self, *args, **kwargs):
        result = self.file_transfer.list_received_folders()
        print(result)

@dataclass
class ShowInfo(Command):
    link_manager: 'LinkLayerManager'
    discovery: 'HostDiscovery'
    interface: str
    running: bool
    

    def execute(self, *args, **kwargs):
        print("\n=== Información del Sistema ===")
        print(f"Interfaz de red: {self.interface}")
        print(f"MAC local: {self.link_manager.local_mac}")
        print(f"Hostname: {self.discovery.hostname}")
        print(f"Nombre: {self.discovery.profile_name}")
        print(f"Descripción: {self.discovery.description}")
        print(f"Estado: {'Activo' if self.running else 'Inactivo'}")
        
        # Información adicional del sistema
        try:
            import socket
            hostname = socket.gethostname()
            print(f"Hostname del sistema: {hostname}")
        except:
            pass

@dataclass 
class ProfileName(Command):
    discovery: 'HostDiscovery'
    text: str

    def execute(self, *args, **kwargs):
        self.discovery.change_profile_name(self.text)
        print(f"Nombre cambiado correctamente a {self.text}")

@dataclass 
class Description(Command):
    discovery: 'HostDiscovery'
    text: str

    def execute(self, *args, **kwargs):
        self.discovery.save_description(self.text)
        print(f"Descripción actual: {self.text}")