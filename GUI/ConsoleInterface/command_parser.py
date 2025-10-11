from frame import Frame # Importa Frame para usar is_valid_mac
from GUI.ConsoleInterface.command_interface  import (
    Help, Discover, ListHost, EstablishSecureChannel, SendSecureMsg,
    ShowSessions, SendMesg, Broadcast, ShowConversation, SendFile,
    SendFolder, ListFile, ShowInfo, ProfileName, Description, Colors
)
from GUI.ConsoleInterface.command_interface import Colors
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

# La clase Colors ya está importada desde command_interface, se puede eliminar de aquí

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

        # Mapeo directo de nombre de comando base a la clase Command
        self.command_classes = {
            'discover': Discover,
            'list': ListHost,
            'send': SendMesg,
            'broadcast': Broadcast,
            'conversation': ShowConversation,
            'sendfile': SendFile,
            'sendfolder': SendFolder,
            'listfiles': ListFile,
            'secure': EstablishSecureChannel,
            'securesend': SendSecureMsg,
            'sessions': ShowSessions,
            'profilename': ProfileName,
            'description': Description,
            'info': ShowInfo,
            'help': Help,
            # 'clear' y 'exit' se manejan internamente
        }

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

        # Comandos del sistema que no necesitan la clase Command
        if cmd_name == 'clear':
            os.system('clear' if os.name == 'posix' else 'cls')
            return
        elif cmd_name == 'exit':
            print(f"{Colors.OKCYAN}👋 Cerrando Link-Chat...{Colors.ENDC}")
            self._save_history()
            self.app.stop()
            return

        # Ejecutar comando
        try:
            self._execute_command(cmd_name, args)
        except Exception as e:
            print(f"{Colors.FAIL}✗ Error en la ejecución: {e}{Colors.ENDC}")

    def _execute_command(self, cmd: str, args: List[str]):
        """Crea la instancia de Command y la ejecuta con validación mejorada"""

        CommandClass = self.command_classes.get(cmd)
        command = None

        if not CommandClass:
            # Esto no debería ocurrir si el manejo de 'clear'/'exit' es correcto
            print(f"{Colors.FAIL}✗ Error interno: Clase de comando no encontrada para '{cmd}'{Colors.ENDC}")
            return

        # Validar argumentos y crear instancia de Command

        # 1. Comandos sin argumentos (Help, ListFile, ShowSessions, ListHost)
        if cmd in ['help', 'listfiles', 'sessions', 'list']:
            if cmd == 'help':
                command = Help() # Help no tiene dependencias
            elif cmd == 'listfiles':
                command = ListFile(file_transfer=self.file_transfer)
            elif cmd == 'sessions':
                command = ShowSessions(security=self.security, discovery=self.discovery)
            elif cmd == 'list':
                 # Se usa directamente ListHost aunque tenga dependencias, ListHost maneja la impresión de la tabla
                command = ListHost(discovery=self.discovery)

        # 2. Comandos que requieren solo una dependencia (Discover, Info)
        elif cmd == 'discover':
            command = Discover(discovery=self.discovery)
        elif cmd == 'info':
            # La implementación de ShowInfo necesita app_instance
            command = ShowInfo(
                link_manager=self.link_manager,
                discovery=self.discovery,
                interface=self.app.config.interface,
                running=self.app.running
            )

        # 3. Comandos con un argumento de texto (ProfileName, Description)
        elif cmd in ['profilename', 'description']:
            if not args:
                print(f"{Colors.FAIL}✗ Debe especificar un texto para el {cmd}{Colors.ENDC}")
                return
            text = ' '.join(args)
            if cmd == 'profilename':
                command = ProfileName(discovery=self.discovery, text=text)
            else: # description
                command = Description(discovery=self.discovery, text=text)

        # 4. Comandos con MAC como primer argumento
        elif cmd in ['send', 'secure', 'securesend', 'conversation', 'sendfile', 'sendfolder']:
            if not args:
                print(f"{Colors.FAIL}✗ Debe especificar una MAC address{Colors.ENDC}")
                print(f"💡 Uso: {cmd} <MAC> [argumentos...]")
                return

            target_mac = args[0]
            if not self._is_valid_mac(target_mac):
                print(f"{Colors.FAIL}✗ Formato de MAC inválido: {target_mac}{Colors.ENDC}")
                print(f"💡 Use formato: aa:bb:cc:dd:ee:ff")
                return

            # Advertencia de host offline (no bloquea la ejecución)
            if not self.discovery.is_host_online(target_mac):
                host_info = self.discovery.get_host_info(target_mac)
                name = host_info.get('profile_name', 'Host') if host_info else target_mac
                print(f"{Colors.WARNING}⚠ Advertencia: {name} está offline o es desconocido{Colors.ENDC}")
                if not host_info:
                    print(f"💡 Ejecute 'discover' para buscar hosts")

            # Comandos específicos
            if cmd == 'secure':
                command = EstablishSecureChannel(security=self.security, target_mac=target_mac)
            elif cmd == 'conversation':
                command = ShowConversation(chat_system=self.chat, target_mac=target_mac)

            # Comandos que requieren MAC y un argumento de texto/ruta
            elif cmd == 'send':
                if len(args) < 2:
                    print(f"{Colors.FAIL}✗ Debe especificar un mensaje{Colors.ENDC}")
                    return
                message = ' '.join(args[1:])
                command = SendMesg(chat_system=self.chat, target_mac=target_mac, message=message)
                

            elif cmd == 'securesend':
                if len(args) < 2:
                    print(f"{Colors.FAIL}✗ Debe especificar un mensaje{Colors.ENDC}")
                    return
                # La verificación de sesión segura la hace el propio SendSecureMsg
                message = ' '.join(args[1:])
                command = SendSecureMsg(
                    security=self.security,
                    target_mac=target_mac,
                    message=message
                )

            elif cmd == 'sendfile':
                if len(args) < 2:
                    print(f"{Colors.FAIL}✗ Debe especificar un archivo{Colors.ENDC}")
                    return
                filepath = ' '.join(args[1:])
                # La validación de existencia de archivo la hace el propio SendFile
                command = SendFile(file_transfer=self.file_transfer, target_mac=target_mac, file_path=filepath)

            elif cmd == 'sendfolder':
                if len(args) < 2:
                    print(f"{Colors.FAIL}✗ Debe especificar una carpeta{Colors.ENDC}")
                    return

                folder_path_raw = ' '.join(args[1:])
                compress = True
                # Manejo de la opción 'compress' si se pasa como último argumento
                if folder_path_raw.lower().endswith((' false', ' no')):
                    compress = False
                    folder_path = folder_path_raw.rsplit(' ', 1)[0]
                else:
                    folder_path = folder_path_raw
                
                # La validación de existencia de carpeta la hace el propio SendFolder
                command = SendFolder(
                    file_transfer=self.file_transfer,
                    target_mac=target_mac,
                    folder_path=folder_path,
                    compress=compress
                )
        
        # 5. Comandos con un argumento de texto, sin MAC (Broadcast)
        elif cmd == 'broadcast':
            if not args:
                print(f"{Colors.FAIL}✗ Debe especificar un mensaje{Colors.ENDC}")
                return
            message = ' '.join(args)
            command = Broadcast(chat_system=self.chat, message=message)
        
        # 6. Ejecutar el Comando
        if command:
            try:
                command.execute()
            except Exception as e:
                print(f"{Colors.FAIL}❌ Error durante la ejecución del comando '{cmd}': {e}{Colors.ENDC}")
        else:
             print(f"{Colors.FAIL}✗ Error en la lógica del parser. Comando no inicializado: {cmd}{Colors.ENDC}")


    def _is_valid_mac(self, mac: str) -> bool:
        """Valida formato MAC"""
        # La clase Frame debe estar disponible globalmente o importada correctamente.
        return Frame.is_valid_mac(mac)