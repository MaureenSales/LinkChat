
from frame import Frame # Importa Frame para usar is_valid_mac
from GUI.ConsoleInterface.command_interface  import (
    Help, Discover, ListHost, EstablishSecureChannel, SendSecureMsg, 
    ShowSessions, SendMesg, Broadcast, ShowConversation, SendFile, 
    SendFolder, ListFile, ShowInfo, ProfileName, Description
)

"""
Mejoras para la interfaz de comandos con:
- Autocompletado con TAB
- Historial de comandos
- Alias abreviados
- Comandos más intuitivos
- Colores en terminal
"""

import readline
import os
from typing import List, Optional
import time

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

class CommandParser:
    """
    Parser de comandos mejorado con autocompletado y alias
    """
    
    def __init__(self, app_instance):
        self.app = app_instance
        self.discovery = app_instance.discovery
        self.chat = app_instance.chat
        self.security = app_instance.security
        self.link_manager = app_instance.link_manager
        self.file_transfer = app_instance.file_transfer
        
        # Comandos con alias
        self.commands = {
            # Descubrimiento
            'discover': ['d', 'scan', 'buscar'],
            'list': ['l', 'ls', 'hosts'],
            
            # Mensajería
            'send': ['s', 'msg', 'enviar'],
            'broadcast': ['bc', 'all', 'todos'],
            'conversation': ['conv', 'c', 'history', 'hist'],
            
            # Archivos
            'sendfile': ['sf', 'file', 'archivo'],
            'sendfolder': ['sfd', 'folder', 'carpeta'],
            'listfiles': ['lf', 'files', 'archivos'],
            
            # Seguridad
            'secure': ['sec', 'lock'],
            'securesend': ['ss', 'sendenc', 'cifrar'],
            'sessions': ['sess', 'slist'],
            
            # Perfil
            'profilename': ['pn', 'name', 'nombre'],
            'description': ['desc', 'bio'],
            
            # Sistema
            'info': ['i', 'status'],
            'help': ['h', '?'],
            'clear': ['cls'],
            'exit': ['quit', 'q', 'salir'],
        }
        
        # Invertir para búsqueda rápida
        self.alias_map = {}
        for cmd, aliases in self.commands.items():
            self.alias_map[cmd] = cmd
            for alias in aliases:
                self.alias_map[alias] = cmd
        
        # Configurar autocompletado
        self._setup_autocomplete()
        
        # Historial de comandos
        self.history_file = os.path.expanduser('~/.link_chat_history')
        self._load_history()
    
    def _setup_autocomplete(self):
        """Configura el autocompletado con readline"""
        readline.set_completer(self._completer)
        readline.parse_and_bind('tab: complete')
        
        # Configurar delimitadores
        readline.set_completer_delims(' \t\n;')
    
    def _completer(self, text: str, state: int) -> Optional[str]:
        """Función de autocompletado"""
        options = [cmd for cmd in self.alias_map.keys() if cmd.startswith(text)]
        
        # Si estamos completando después de un comando, sugerir MACs
        line = readline.get_line_buffer()
        parts = line.split()
        
        if len(parts) >= 2:
            cmd = self.alias_map.get(parts[0].lower())
            if cmd in ['send', 'secure', 'securesend', 'conversation', 'sendfile', 'sendfolder']:
                # Autocompletar MACs
                hosts = self.discovery.discovered_hosts
                options = [mac for mac in hosts.keys() if mac.startswith(text.lower())]
        
        try:
            return options[state]
        except IndexError:
            return None
    
    def _load_history(self):
        """Carga el historial de comandos"""
        try:
            readline.read_history_file(self.history_file)
        except FileNotFoundError:
            pass
    
    def _save_history(self):
        """Guarda el historial de comandos"""
        try:
            readline.write_history_file(self.history_file)
        except:
            pass
    
    def parse_and_execute(self, user_input: str):
        """Analiza y ejecuta comandos con mejor feedback"""
        parts = user_input.split()
        if not parts:
            return
        
        cmd_input = parts[0].lower()
        args = parts[1:]
        
        # Resolver alias
        cmd_name = self.alias_map.get(cmd_input)
        
        if not cmd_name:
            print(f"{Colors.FAIL}✗ Comando desconocido: {cmd_input}{Colors.ENDC}")
            print(f"{Colors.WARNING}💡 Escriba 'help' o '?' para ver comandos disponibles{Colors.ENDC}")
            return
        
        # Ejecutar comando
        try:
            self._execute_command(cmd_name, args)
        except Exception as e:
            print(f"{Colors.FAIL}✗ Error: {e}{Colors.ENDC}")
    
    def _execute_command(self, cmd: str, args: List[str]):
        """Ejecuta el comando con validación mejorada"""
        
        # Comandos sin argumentos
        if cmd == 'help':
            self._show_enhanced_help()
        
        elif cmd == 'discover':
            print(f"{Colors.OKCYAN}🔍 Buscando hosts en la red...{Colors.ENDC}")
            hosts = self.discovery.discover_hosts(timeout=3.0)
            if hosts:
                print(f"{Colors.OKGREEN}✓ Se encontraron {len(hosts)} hosts{Colors.ENDC}")
                self._show_hosts_table()
            else:
                print(f"{Colors.WARNING}⚠ No se encontraron hosts{Colors.ENDC}")
        
        elif cmd == 'list':
            self._show_hosts_table()
        
        elif cmd == 'sessions':
            self._show_sessions()
        
        elif cmd == 'listfiles':
            result = self.file_transfer.list_received_folders()
            print(result)
        
        elif cmd == 'info':
            self._show_info()
        
        elif cmd == 'clear':
            os.system('clear' if os.name == 'posix' else 'cls')
        
        elif cmd == 'exit':
            print(f"{Colors.OKCYAN}👋 Cerrando Link-Chat...{Colors.ENDC}")
            self._save_history()
            self.app.stop()
        
        # Comandos con MAC
        elif cmd in ['send', 'secure', 'securesend', 'conversation', 'sendfile', 'sendfolder']:
            if not args:
                print(f"{Colors.FAIL}✗ Debe especificar una MAC address{Colors.ENDC}")
                print(f"💡 Uso: {cmd} <MAC> [argumentos...]")
                return
            
            target_mac = args[0]
            
            # Validar formato MAC
            if not self._is_valid_mac(target_mac):
                print(f"{Colors.FAIL}✗ Formato de MAC inválido: {target_mac}{Colors.ENDC}")
                print(f"💡 Use formato: aa:bb:cc:dd:ee:ff")
                return
            
            # Verificar si el host está en línea
            if not self.discovery.is_host_online(target_mac):
                host_info = self.discovery.get_host_info(target_mac)
                if host_info:
                    print(f"{Colors.WARNING}⚠ Advertencia: {host_info.get('profile_name', 'Host')} está offline{Colors.ENDC}")
                else:
                    print(f"{Colors.WARNING}⚠ Host desconocido: {target_mac}{Colors.ENDC}")
                    print(f"💡 Ejecute 'discover' para buscar hosts")
            
            # Ejecutar comando específico
            if cmd == 'send':
                if len(args) < 2:
                    print(f"{Colors.FAIL}✗ Debe especificar un mensaje{Colors.ENDC}")
                    return
                message = ' '.join(args[1:])
                self.chat.send_message(target_mac, message)
                print(f"{Colors.OKGREEN}✓ Mensaje enviado{Colors.ENDC}")
            
            elif cmd == 'secure':
                print(f"{Colors.OKCYAN}🔐 Estableciendo canal seguro...{Colors.ENDC}")
                self.security.exchange_keys(target_mac)
            
            elif cmd == 'securesend':
                if len(args) < 2:
                    print(f"{Colors.FAIL}✗ Debe especificar un mensaje{Colors.ENDC}")
                    return
                if not self.security.has_session_key(target_mac):
                    print(f"{Colors.FAIL}✗ No hay canal seguro establecido{Colors.ENDC}")
                    print(f"💡 Ejecute: secure {target_mac}")
                    return
                message = ' '.join(args[1:])
                self._send_secure_message(target_mac, message)
            
            elif cmd == 'conversation':
                self.chat.show_conversation(target_mac)
            
            elif cmd == 'sendfile':
                if len(args) < 2:
                    print(f"{Colors.FAIL}✗ Debe especificar un archivo{Colors.ENDC}")
                    return
                filepath = ' '.join(args[1:])
                if not os.path.isfile(filepath):
                    print(f"{Colors.FAIL}✗ Archivo no encontrado: {filepath}{Colors.ENDC}")
                    return
                self.file_transfer.send_file(target_mac, filepath)
            
            elif cmd == 'sendfolder':
                if len(args) < 2:
                    print(f"{Colors.FAIL}✗ Debe especificar una carpeta{Colors.ENDC}")
                    return
                folder_path = ' '.join(args[1:])
                compress = True
                if folder_path.lower().endswith((' false', ' no')):
                    compress = False
                    folder_path = folder_path.rsplit(' ', 1)[0]
                
                if not os.path.isdir(folder_path):
                    print(f"{Colors.FAIL}✗ Carpeta no encontrada: {folder_path}{Colors.ENDC}")
                    return
                
                self.file_transfer.send_folder(target_mac, folder_path, compress)
        
        elif cmd == 'broadcast':
            if not args:
                print(f"{Colors.FAIL}✗ Debe especificar un mensaje{Colors.ENDC}")
                return
            message = ' '.join(args)
            self.chat.broadcast_message(message)
        
        elif cmd in ['profilename', 'description']:
            if not args:
                print(f"{Colors.FAIL}✗ Debe especificar un texto{Colors.ENDC}")
                return
            text = ' '.join(args)
            if cmd == 'profilename':
                self.discovery.change_profile_name(text)
                print(f"{Colors.OKGREEN}✓ Nombre cambiado a: {text}{Colors.ENDC}")
            else:
                self.discovery.save_description(text)
                print(f"{Colors.OKGREEN}✓ Descripción actualizada{Colors.ENDC}")
    
    def _send_secure_message(self, target_mac: str, message: str):
        """Envía mensaje cifrado"""
        import json
        from frame import MessageType
        
        try:
            plaintext = message.encode('utf-8')
            encrypted_msg = self.security.encrypt_message(target_mac, plaintext)
            data = json.dumps(encrypted_msg).encode('utf-8')
            
            self.link_manager.send_message(
                dst_mac=target_mac,
                msg_type=MessageType.CHAT,
                data=data
            )
            print(f"{Colors.OKGREEN}✓ Mensaje cifrado enviado 🔒{Colors.ENDC}")
        except Exception as e:
            print(f"{Colors.FAIL}✗ Error cifrando mensaje: {e}{Colors.ENDC}")
    
    def _is_valid_mac(self, mac: str) -> bool:
        """Valida formato MAC"""
        from frame import Frame
        return Frame.is_valid_mac(mac)
    
    def _show_hosts_table(self):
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
            
            age = int(time.time() - info['last_seen'])
            if online:
                print(f"   {Colors.OKGREEN}Visto hace {age}s{Colors.ENDC}")
        
        print(f"\n{Colors.BOLD}╚{'═' * 30}╝{Colors.ENDC}\n")
    
    def _show_sessions(self):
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
    
    def _show_info(self):
        """Muestra información del sistema"""
        print(f"\n{Colors.BOLD}╔═══ Información del Sistema ═══╗{Colors.ENDC}")
        print(f"Interfaz: {Colors.OKCYAN}{self.app.config.interface}{Colors.ENDC}")
        print(f"MAC: {Colors.OKCYAN}{self.link_manager.local_mac}{Colors.ENDC}")
        print(f"Hostname: {self.discovery.hostname}")
        print(f"Nombre: {Colors.BOLD}{self.discovery.profile_name}{Colors.ENDC}")
        print(f"Descripción: {self.discovery.description}")
        print(f"Estado: {Colors.OKGREEN if self.app.running else Colors.FAIL}{'Activo' if self.app.running else 'Inactivo'}{Colors.ENDC}")
        print(f"{Colors.BOLD}╚{'═' * 40}╝{Colors.ENDC}\n")
    
    def _show_enhanced_help(self):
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
  sendfolder, sfd <MAC> <carpeta>    Enviar carpeta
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
  
{Colors.OKCYAN}📖 EJEMPLOS:{Colors.ENDC}
  s aa:bb:cc:dd:ee:ff Hola!
  sf aa:bb:cc:dd:ee:ff documento.pdf
  bc ¿Alguien disponible?
  conv aa:bb:cc:dd:ee:ff
"""
        print(help_text)