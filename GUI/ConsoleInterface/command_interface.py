from abc import ABC, abstractmethod
from dataclasses import dataclass


class Colors:
    """Códigos ANSI para colores en terminal"""
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

class Command(ABC):
     @abstractmethod
     def execute(self, *args, **kwargs):
         pass


class Help(Command):

    def execute(self, *args, **kwargs):
        """Muestra ayuda mejorada con colores"""
        help_text = f"""
{Colors.BOLD}╔═══════════════════════════════════════════════╗
║        LINK-CHAT - COMANDOS DISPONIBLES       ║
╚═══════════════════════════════════════════════╝{Colors.ENDC}

{Colors.HEADER}🔍 DESCUBRIMIENTO{Colors.ENDC}
  discover, d, scan       Buscar hosts en la red
  list, l, ls, hosts      Listar hosts descubiertos

{Colors.HEADER}💬 MENSAJERÍA{Colors.ENDC}
  send, s <MAC> <msg>     Enviar mensaje
  broadcast, bc <msg>     Mensaje a todos
  conv, c <MAC>           Ver conversación

{Colors.HEADER}📁 ARCHIVOS{Colors.ENDC}
  sendfile, sf <MAC> <archivo>       Enviar archivo
  sendfolder, sfd <MAC> <carpeta> [compress]    Enviar carpeta
  listfiles, lf                      Listar recibidos

{Colors.HEADER}🔐 SEGURIDAD{Colors.ENDC}
  secure, sec <MAC>       Establecer canal seguro
  securesend, ss <MAC>    Enviar mensaje cifrado
  sessions, sess          Ver sesiones activas

{Colors.HEADER}👤 PERFIL{Colors.ENDC}
  profilename, pn <nombre>       Cambiar nombre
  description, desc <texto>      Actualizar bio

{Colors.HEADER}⚙️  SISTEMA{Colors.ENDC}
  info, i                 Información del sistema
  clear, cls              Limpiar pantalla
  help, h, ?              Mostrar ayuda
  exit, quit, q           Salir

{Colors.OKGREEN}💡 TIPS:{Colors.ENDC}
  • Use TAB para autocompletar comandos y MACs
  • Los alias cortos están disponibles (ej: 's' en vez de 'send')
  • Presione ↑/↓ para navegar el historial de comandos
  • Use 'compress' al final para comprimir carpetas
  
{Colors.OKCYAN}📖 EJEMPLOS:{Colors.ENDC}
  s aa:bb:cc:dd:ee:ff Hola!
  sf aa:bb:cc:dd:ee:ff documento.pdf
  sfd aa:bb:cc:dd:ee:ff /ruta/carpeta compress
  bc ¿Alguien disponible?
  conv aa:bb:cc:dd:ee:ff
"""
        print(help_text)

@dataclass
class Discover(Command):
    discovery: 'HostDiscovery'

    def execute(self, *args, **kwargs):
        print(f"{Colors.OKCYAN}🔍 Buscando hosts en la red...{Colors.ENDC}")
        hosts = self.discovery.discover_hosts(timeout=3.0)
        if hosts:
            print(f"{Colors.OKGREEN}✓ Se encontraron {len(hosts)} hosts{Colors.ENDC}")
        else:
            print(f"{Colors.WARNING}⚠ No se encontraron hosts{Colors.ENDC}")

@dataclass
class ListHost(Command):
    discovery: 'HostDiscovery'

    def execute(self, *args, **kwargs):
        """Muestra hosts en formato tabla mejorado"""
        hosts = self.discovery.discovered_hosts
        
        if not hosts:
            print(f"{Colors.WARNING}⚠ No hay hosts descubiertos{Colors.ENDC}")
            print(f"💡 Ejecute 'discover' para buscar hosts")
            return
        
        print(f"\n{Colors.BOLD}╔═══ Hosts Descubiertos ═══╗{Colors.ENDC}")
        
        for mac, info in hosts.items():
            online = self.discovery.is_host_online(mac)
            status_color = Colors.OKGREEN if online else Colors.WARNING
            status = "●" if online else "○"
            
            print(f"\n{status_color}{status}{Colors.ENDC} {Colors.BOLD}{info['profile_name']}{Colors.ENDC}")
            print(f"   MAC: {Colors.OKCYAN}{mac}{Colors.ENDC}")
            print(f"   Host: {info['hostname']}")
            if info['description'].strip():
                print(f"   Bio: {info['description']}")
            import time
            age = int(time.time() - info['last_seen'])
            if online:
                print(f"   {Colors.OKGREEN}Visto hace {age}s{Colors.ENDC}")
        
        print(f"\n{Colors.BOLD}╚{'═' * 30}╝{Colors.ENDC}\n")
    

@dataclass
class EstablishSecureChannel(Command):
    security: 'SecurityLayer'
    target_mac: str

    def execute(self, *args, **kwargs):
    
        print(f"{Colors.OKCYAN}🔐 Estableciendo canal seguro...{Colors.ENDC}")
        self.security.exchange_keys(self.target_mac)
        print("Intercambio de claves iniciado. Espere unos segundos...")

@dataclass 
class SendSecureMsg(Command):
    security: 'SecurityLayer'
    target_mac: str
    message: str

    def execute(self, *args, **kwargs):
        
        # Verificar que existe canal seguro
        if not self.security.has_session_key(self.target_mac):
            print(f"{Colors.FAIL}✗ ⚠️  No hay canal seguro con {self.target_mac}")
            print("💡Ejecute primero: secure " + self.target_mac)
            return
        try: 
            self.security.send_secure_msg(target_mac=self.target_mac, message=self.message)
            print(f"{Colors.OKGREEN}✓ 🔒 Mensaje cifrado enviado a {self.target_mac}{Colors.ENDC}")
        except: pass
            
@dataclass
class ShowSessions(Command):
    security: 'SecurityLayer'
    discovery: 'HostDiscovery'

    def execute(self, *args, **kwargs):
        """Muestra sesiones seguras activas"""
        info = self.security.get_session_info()
        
        print(f"\n{Colors.BOLD}╔═══ Sesiones Seguras ═══╗{Colors.ENDC}")
        print(f"Activas: {Colors.OKGREEN}{info['active_sessions']}{Colors.ENDC}")
        print(f"Peers: {info['known_peers']}")
        
        if info['sessions']:
            print(f"\n{Colors.BOLD}Canales seguros:{Colors.ENDC}")
            for mac in info['sessions']:
                host_info = self.discovery.get_host_info(mac)
                name = host_info.get('profile_name', 'Unknown') if host_info else 'Unknown'
                print(f"  🔒 {name} ({Colors.OKCYAN}{mac}{Colors.ENDC})")
        else:
            print(f"\n{Colors.WARNING}No hay sesiones activas{Colors.ENDC}")
        
        print(f"{Colors.BOLD}╚{'═' * 30}╝{Colors.ENDC}\n")

@dataclass
class SendMesg(Command):
    chat_system: 'ChatSystem'
    target_mac: str
    message: str

    def execute(self, *args, **kwargs):
        self.chat_system.send_message(self.target_mac, self.message)
        # print(f"{Colors.OKGREEN}✓ Mensaje enviado{Colors.ENDC}")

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
        if not os.path.isfile(self.file_path):  # ✅ CORREGIDO: era self.filepath
            print(f"{Colors.FAIL}✗ Archivo no encontrado: {self.file_path}")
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
            print(f"{Colors.FAIL}✗ Carpeta no encontrada: {self.folder_path}")
            return
        
        print(f"{Colors.OKCYAN}📦 Enviando carpeta '{os.path.basename(self.folder_path)}' a {self.target_mac}{Colors.ENDC}")
        print(f"{Colors.OKCYAN}📂 Ruta completa: {self.folder_path}{Colors.ENDC}")
        print(f"{Colors.OKBLUE}🗜️  Compresión: {'✅ Sí' if self.compress else '❌ No'}{Colors.ENDC}")
        
        # ✅ CORREGIDO: Pasar folder_id y compress correctamente
        success = self.file_transfer.send_folder(
            dst_mac=self.target_mac, 
            folder_path=self.folder_path, 
            folder_id=1,  # Puedes generar un ID único si es necesario
            compress=self.compress
        )
        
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
        """Muestra información del sistema"""
        print(f"\n{Colors.BOLD}╔═══ Información del Sistema ═══╗{Colors.ENDC}")
        print(f"Interfaz: {Colors.OKCYAN}{self.interface}{Colors.ENDC}")
        print(f"MAC: {Colors.OKCYAN}{self.link_manager.local_mac}{Colors.ENDC}")
        print(f"Hostname: {self.discovery.hostname}")
        print(f"Nombre: {Colors.BOLD}{self.discovery.profile_name}{Colors.ENDC}")
        print(f"Descripción: {self.discovery.description}")
        print(f"Estado: {Colors.OKGREEN if self.running else Colors.FAIL}{'Activo' if self.running else 'Inactivo'}{Colors.ENDC}")
        print(f"{Colors.BOLD}╚{'═' * 40}╝{Colors.ENDC}\n")

@dataclass 
class ProfileName(Command):
    discovery: 'HostDiscovery'
    text: str

    def execute(self, *args, **kwargs):
        self.discovery.change_profile_name(self.text)
        print(f"{Colors.OKGREEN}✓ Nombre cambiado a: {self.text}{Colors.ENDC}")

@dataclass 
class Description(Command):
    discovery: 'HostDiscovery'
    text: str

    def execute(self, *args, **kwargs):
        self.discovery.save_description(self.text)
        print(f"{Colors.OKGREEN}✓ Descripción actualizada{Colors.ENDC}")