import sys
import os
import signal
from dependency_container import AppConfig, DependencyContainer

class LinkChatApp:
    """
    Aplicación principal Link-Chat
    Proporciona una interfaz de consola para todas las funcionalidades
    """
    
    def __init__(self, config: AppConfig):
        """
        Inicializa la aplicación
        """
        self.config = config
        self.running = False

        self.container = DependencyContainer(config)
        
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
            
            # Verificar permisos de root
            if os.geteuid() != 0:
                print("⚠️  ADVERTENCIA: Se requieren permisos de root")
                print("Ejecute: sudo python3 main.py")
                return False
            
            # Inicializar componentes
            self.container.initialize_all(app=self)

            # Iniciar recepción asíncrona
            self.link_manager.start_listening()
            
            print(f"\n✅ Link-Chat iniciado exitosamente!")
            print(f"🏷️  MAC local: {self.container.link_manager.local_mac}")
            print(f"💡 Escriba 'help' para ver comandos")
            
            self.running = True
            return True
            
        except Exception as e:
            print(f"❌ Error iniciando aplicación: {e}")
            import traceback
            traceback.print_exc()
            return False

    def stop(self):
        """Detiene la aplicación"""
        if not self.running:
            return
        
        print("\n🛑 Deteniendo Link-Chat...")
        self.running = False
        
        # Cleanup vía contenedor
        self.container.cleanup()
        
        print("✅ Link-Chat detenido")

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
                    print("\n👋 Saliendo...")
                    break
                except KeyboardInterrupt:
                    print("\n👋 Saliendo...")
                    break
                    
        finally:
            self.stop()

    def _process_command(self, command):
        """
        Procesa un comando del usuario
        
        Args:
            command (str): Comando a procesar
        """
        command_parser = self.container.get_command_parser(self)
        command_parser.parse_and_execute(command)

    @property
    def link_manager(self):
        return self.container.link_manager
    
    @property
    def discovery(self):
        return self.container.discovery
    
    @property
    def chat(self):
        return self.container.chat
    
    @property
    def file_transfer(self):
        return self.container.file_transfer
    
    @property
    def security(self):
        return self.container.security

def main():
    """Función principal"""
    config = AppConfig()

    # Mostrar información inicial
    print("=" * 50)
    print("🚀 Link-Chat - Inicializando")
    print("=" * 50)
    print(f"📡 Interfaz: {config.interface}")
    print(f"🔐 RSA Key Size: {config.rsa_key_size} bits")
    print("=" * 50)

    # Verificar si la interfaz existe
    try:
        with open(f'/sys/class/net/{config.interface}/address', 'r') as f:
            mac = f.read().strip()
    except FileNotFoundError:
        print(f"ADVERTENCIA: No se pudo leer la interfaz {config.interface}")
        print("Interfaces disponibles en /sys/class/net/:")
        try:
            interfaces = os.listdir('/sys/class/net/')
            for iface in interfaces:
                if iface != 'lo':  # Omitir loopback
                    print(f"  - {iface}")
        except:
            pass
        
        response = input(f"¿Continuar con {config.interface}? (y/N): ")
        if response.lower() != 'y':
            sys.exit(1)
    
    # Crear y ejecutar aplicación
    app = LinkChatApp(config)
    
    try:
        app.run_interactive()
    except Exception as e:
        print(f"💥 Error fatal: {e}")
        import traceback
        traceback.print_exc()
        app.stop()
        sys.exit(1)

if __name__ == "__main__":
    main()