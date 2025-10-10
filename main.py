import sys
import time
import os
import signal
from frame import MessageType
from link_layer_manager import LinkLayerManager
from discovery import HostDiscovery
from chat import ChatSystem
from filetransfer import FileTransferManager
from linkchat_security import SecurityLayer
import json

class LinkChatApp:
    """
    Aplicación principal Link-Chat
    Proporciona una interfaz de consola para todas las funcionalidades
    """
    
    def __init__(self, interface='eth0'):
        """
        Inicializa la aplicación
        
        Args:
            interface (str): Interfaz de red a usar
        """
        self.interface = interface
        self.running = False
        
        # Componentes principales
        self.link_manager = None
        self.discovery = None
        self.chat = None
        self.file_transfer = None
        self.security = None
        
        # Configurar manejador de señales para cierre limpio
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

    def _signal_handler(self, signum, frame):
        """Maneja señales de sistema para cierre limpio"""
        print(f"\nRecibida señal {signum}. Cerrando aplicación...")
        self.stop()
        sys.exit(0)

    def start(self):
        """Inicia la aplicación"""
        try:
            print("=== Link-Chat - Mensajería Capa de Enlace ===")
            print(f"Inicializando en interfaz: {self.interface}")
            
            # Verificar permisos de root
            if os.geteuid() != 0:
                print("ADVERTENCIA: Se requieren permisos de root para raw sockets")
                print("Ejecute como: sudo python3 main.py")
                return False
            
            # Inicializar componentes
            print("Configurando capa de enlace...")
            self.link_manager = LinkLayerManager(self.interface)

            print("Configurando capa de seguridad...")
            self.security = SecurityLayer(self.link_manager, key_size=2048)
            
            print("Configurando sistema de descubrimiento...")
            self.discovery = HostDiscovery(self.link_manager)
            
            print("Configurando sistema de chat...")
            self.chat = ChatSystem(self.link_manager, self.discovery, self.security)
            
            print("Configurando sistema de transferencia de archivos ...")
            self.file_transfer = FileTransferManager(self.link_manager)
            
            # Iniciar recepción asíncrona
            self.link_manager.start_listening()
            
            print(f"Link-Chat iniciado exitosamente!")
            print(f"MAC local: {self.link_manager.local_mac}")
            print("Escriba 'help' para ver comandos disponibles")
            
            self.running = True
            return True
            
        except Exception as e:
            print(f"Error iniciando aplicación: {e}")
            import traceback
            traceback.print_exc()
            return False

    def stop(self):
        """Detiene la aplicación"""
        if not self.running:
            return
        
        print("Deteniendo Link-Chat...")
        self.running = False
        
        if self.link_manager:
            self.link_manager.close()
        
        print("Link-Chat detenido")

    def run_interactive(self):
        """Ejecuta el bucle interactivo principal"""
        if not self.start():
            return
        
        try:
            while self.running:
                try:
                    command = input("\nlink-chat> ").strip()
                    
                    if not command:
                        continue
                    
                    self._process_command(command)
                    
                except EOFError:
                    break
                except KeyboardInterrupt:
                    break
                    
        finally:
            self.stop()

    def _process_command(self, command):
        """
        Procesa un comando del usuario
        
        Args:
            command (str): Comando a procesar
        """
        parts = command.split()
        if not parts:
            return
        
        cmd = parts[0].lower()
        
        if cmd == 'help':
            self._show_help()
        
        elif cmd == 'discover':
            self._cmd_discover()
        
        elif cmd == 'list' or cmd == 'hosts':
            self._cmd_list_hosts()
        elif cmd == 'secure':
            self._cmd_establish_secure_channel(parts[1:])
    
        elif cmd == 'securesend':
            self._cmd_send_secure_message(parts[1:])
    
        elif cmd == 'sessions':
            self._cmd_show_sessions()
        
        elif cmd == 'send':
            self._cmd_send_message(parts[1:])
        
        elif cmd == 'broadcast':
            self._cmd_broadcast(parts[1:])
        
        elif cmd == 'conversation' or cmd == 'conv':
            self._cmd_show_conversation(parts[1:])
        
        elif cmd == 'info':
            self._cmd_show_info()
        
        elif cmd == 'clear':
            os.system('clear' if os.name == 'posix' else 'cls')
        
        elif cmd == 'quit' or cmd == 'exit':
            self.stop()
        
        elif cmd == 'sendfile':
            self._cmd_send_file(parts[1:])
        
        elif cmd == 'sendfolder':
            self._cmd_send_folder(parts[1:])
        
        elif cmd == 'listfiles':
            self._cmd_list_files()
        
        else:
            print(f"Comando desconocido: {cmd}. Escriba 'help' para ayuda.")

    def _show_help(self):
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

    def _cmd_discover(self):
        """Comando para descubrir hosts"""
        print("Buscando hosts Link-Chat en la red...")
        hosts = self.discovery.discover_hosts(timeout=3.0)
        
        if hosts:
            print(f"Se encontraron {len(hosts)} hosts:")
            print(self.discovery.list_hosts())
        else:
            print("No se encontraron hosts Link-Chat en la red")

    def _cmd_list_hosts(self):
        """Comando para listar hosts"""
        hosts = self.discovery.discovered_hosts
        
        if hosts:
            print(self.discovery.list_hosts())
        else:
            print("No hay hosts descubiertos. Ejecute 'discover' primero.")
    
    def _cmd_establish_secure_channel(self, args):
        """Establece canal seguro con un host"""
        if not args:
            print("Uso: secure <MAC>")
            return
        
        target_mac = args[0]
        
        if not self._is_valid_mac(target_mac):
            print(f"MAC inválida: {target_mac}")
            return
    
        print(f"Estableciendo canal seguro con {target_mac}...")
        self.security.exchange_keys(target_mac)
        print("Intercambio de claves iniciado. Espere unos segundos...")

    def _cmd_send_secure_message(self, args):
        """Envía mensaje cifrado"""
        if len(args) < 2:
            print("Uso: securesend <MAC> <mensaje>")
            return
        
        target_mac = args[0]
        message = ' '.join(args[1:])
        
        if not self._is_valid_mac(target_mac):
            print(f"MAC inválida: {target_mac}")
            return
        
        # Verificar que existe canal seguro
        if not self.security.has_session_key(target_mac):
            print(f"⚠️  No hay canal seguro con {target_mac}")
            print("Ejecute primero: secure " + target_mac)
            return
        
        try:
            # Cifrar mensaje
            plaintext = message.encode('utf-8')
            encrypted_msg = self.security.encrypt_message(target_mac, plaintext)
            
            # Enviar como JSON
            data = json.dumps(encrypted_msg).encode('utf-8')
            self.link_manager.send_message(
                dst_mac=target_mac,
                msg_type=MessageType.CHAT,  # Reusar tipo CHAT
                data=data
            )
            
            print(f"🔒 Mensaje cifrado enviado a {target_mac}")
            
        except Exception as e:
            print(f"Error cifrando mensaje: {e}")

    def _cmd_show_sessions(self):
        """Muestra sesiones seguras activas"""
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

    def _cmd_send_message(self, args):
        """Comando para enviar mensaje"""
        if len(args) < 2:
            print("Uso: send <MAC> <mensaje>")
            print("Ejemplo: send aa:bb:cc:dd:ee:ff Hola mundo")
            return
        
        target_mac = args[0]
        message = ' '.join(args[1:])
        
        # Validar formato MAC básico
        if not self._is_valid_mac(target_mac):
            print(f"Formato de MAC inválido: {target_mac}")
            print("Use formato: XX:XX:XX:XX:XX:XX")
            return
        
        self.chat.send_message(target_mac, message)

    def _cmd_broadcast(self, args):
        """Comando para mensaje broadcast"""
        if not args:
            print("Uso: broadcast <mensaje>")
            print("Ejemplo: broadcast Hola a todos")
            return
        
        message = ' '.join(args)
        self.chat.broadcast_message(message)

    def _cmd_show_conversation(self, args):
        """Comando para mostrar conversación"""
        if not args:
            print("Uso: conversation <MAC>")
            print("Ejemplo: conversation aa:bb:cc:dd:ee:ff")
            return
        
        target_mac = args[0]
        
        if not self._is_valid_mac(target_mac):
            print(f"Formato de MAC inválido: {target_mac}")
            return
        
        self.chat.show_conversation(target_mac)

    def _cmd_send_file(self, args):
        """Comando para enviar archivo"""
        if len(args) < 2:
            print("Uso: sendfile <MAC> <ruta_archivo>")
            return
        
        target_mac = args[0]
        filepath = ' '.join(args[1:])
        
        if not self._is_valid_mac(target_mac):
            print(f"MAC inválida: {target_mac}")
            return
        
        if not os.path.isfile(filepath):
            print(f"Archivo no encontrado: {filepath}")
            return
        
        self.file_transfer.send_file(target_mac, filepath)

    def _cmd_send_folder(self, args):
        """ Comando para enviar carpetas"""
        if len(args) < 2:
            print("Uso: sendfolder <MAC> <ruta_carpeta> [comprimir]")
            print("Ejemplo: sendfolder 11:22:33:44:55:66 /ruta/carpeta")
            print("Ejemplo: sendfolder 11:22:33:44:55:66 /ruta/carpeta true")
            return
        
        target_mac = args[0]
        folder_path = ' '.join(args[1:])  # Por si tiene espacios
        
        # Detectar si incluye parámetro de compresión
        compress = True  # Por defecto comprimir
        if len(args) > 2 and args[-1].lower() in ['false', 'no', 'sin']:
            compress = False
            folder_path = ' '.join(args[1:-1])  # Quitar el último argumento
        
        if not self._is_valid_mac(target_mac):
            print(f"MAC inválida: {target_mac}")
            return
        
        if not os.path.isdir(folder_path):
            print(f"Carpeta no encontrada: {folder_path}")
            return
        
        print(f"Enviando carpeta '{os.path.basename(folder_path)}' a {target_mac}")
        print(f"Ruta completa: {folder_path}")
        print(f"Compresión: {'Sí' if compress else 'No'}")
        
        success = self.file_transfer.send_folder(target_mac, folder_path, compress=compress)
        
        if success:
            print(f"✅ Carpeta enviada exitosamente")
        else:
            print(f"❌ Error enviando carpeta")

    def _cmd_list_files(self):
        """NUEVO: Listar archivos y carpetas recibidas"""
        result = self.link_manager.list_received_folders()
        print(result)

    def _cmd_show_info(self):
        """Comando para mostrar información del sistema"""
        print("\n=== Información del Sistema ===")
        print(f"Interfaz de red: {self.interface}")
        print(f"MAC local: {self.link_manager.local_mac}")
        print(f"Hostname: {self.discovery.hostname}")
        print(f"Estado: {'Activo' if self.running else 'Inactivo'}")
        
        # Información adicional del sistema
        try:
            import socket
            hostname = socket.gethostname()
            print(f"Hostname del sistema: {hostname}")
        except:
            pass

    def _is_valid_mac(self, mac):
        """
        Valida formato de dirección MAC
        
        Args:
            mac (str): Dirección MAC a validar
            
        Returns:
            bool: True si el formato es válido
        """
        if not mac:
            return False
        
        parts = mac.split(':')
        if len(parts) != 6:
            return False
        
        for part in parts:
            if len(part) != 2:
                return False
            try:
                int(part, 16)
            except ValueError:
                return False
        
        return True

def main():
    """Función principal"""
    # Parsear argumentos de línea de comandos
    interface = 'eth0'  # Por defecto
    
    if len(sys.argv) > 1:
        interface = sys.argv[1]
    
    # Mostrar información inicial
    print("Link-Chat - Sistema de Mensajería Capa de Enlace")
    print("===============================================")
    print(f"Usando interfaz: {interface}")
    
    # Verificar si la interfaz existe
    try:
        with open(f'/sys/class/net/{interface}/address', 'r') as f:
            mac = f.read().strip()
            print(f"MAC de la interfaz: {mac}")
    except FileNotFoundError:
        print(f"ADVERTENCIA: No se pudo leer la interfaz {interface}")
        print("Interfaces disponibles en /sys/class/net/:")
        try:
            interfaces = os.listdir('/sys/class/net/')
            for iface in interfaces:
                if iface != 'lo':  # Omitir loopback
                    print(f"  - {iface}")
        except:
            pass
        
        response = input(f"¿Continuar con {interface}? (y/N): ")
        if response.lower() != 'y':
            sys.exit(1)
    
    # Crear y ejecutar aplicación
    app = LinkChatApp(interface)
    
    try:
        app.run_interactive()
    except Exception as e:
        print(f"Error fatal: {e}")
        import traceback
        traceback.print_exc()
        app.stop()
        sys.exit(1)

if __name__ == "__main__":
    main()