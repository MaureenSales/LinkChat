from dataclasses import dataclass
from typing import Optional
from link_layer_manager import LinkLayerManager
from Services.discovery import HostDiscovery
from Services.chat import ChatSystem
from GUI.ConsoleInterface.command_parser import CommandParser
from Services.filetransfer import FileTransferManager
from Services.linkchat_security import SecurityLayer
from Services.ack_system import AckSystem
from interface_detector import select_interface_interactive
@dataclass
class AppConfig:
    interface: str = select_interface_interactive()
    rsa_key_size: int = 2048


class DependencyContainer:
    def __init__(self, config: AppConfig):
        self.config = config

        self._link_manager: Optional[LinkLayerManager] = None
        self._chat: Optional[ChatSystem] = None
        self._discovery: Optional[HostDiscovery] = None
        self._file_transfer: Optional[FileTransferManager] = None
        self._command_parser: Optional[CommandParser] = None
        self._security: Optional[SecurityLayer] = None
        self._ack_system: Optional[AckSystem] = None

    @property
    def link_manager(self) -> LinkLayerManager:
        """Singleton: LinkLayerManager"""
        if self._link_manager is None:
            print("📦 Inicializando LinkLayerManager...")
            self._link_manager = LinkLayerManager(self.config.interface)
        return self._link_manager
    
    @property
    def ack_system(self) -> AckSystem:
        """Singleton: AckSystem - Depende de link_manager"""
        if self._ack_system is None:
            print("✅ Inicializando AckSystem...")
            self._ack_system = AckSystem(link_manager=self.link_manager)
        return self._ack_system
    
    @property
    def security(self) -> SecurityLayer:
        """Singleton: SecurityLayer - Depende de link_manager"""
        if self._security is None:
            print("🔐 Inicializando SecurityLayer...")
            self._security = SecurityLayer(
                link_manager=self.link_manager,
                key_size=self.config.rsa_key_size
            )
        return self._security
    
    @property
    def discovery(self) -> HostDiscovery:
        """Singleton: HostDiscovery - Depende de link_manager"""
        if self._discovery is None:
            print("🔍 Inicializando HostDiscovery...")
            self._discovery = HostDiscovery(
                link_manager=self.link_manager
            )
        return self._discovery
    
    @property
    def chat(self) -> ChatSystem:
        """Singleton: ChatSystem - Depende de link_manager, discovery, security, ack_system"""
        if self._chat is None:
            print("💬 Inicializando ChatSystem...")
            self._chat = ChatSystem(
                link_manager=self.link_manager,
                discovery=self.discovery,
                security=self.security,
                ack_system=self.ack_system
            )
        return self._chat
    
    @property
    def file_transfer(self) -> FileTransferManager:
        """Singleton: FileTransferManager - Depende de link_manager"""
        if self._file_transfer is None:
            print("📁 Inicializando FileTransferManager...")
            self._file_transfer = FileTransferManager(
                link_manager=self.link_manager
            )
        return self._file_transfer
    
    
    def get_command_parser(self, app) -> CommandParser:
        """Singleton: CommandParser - Depende de app"""
        if self._command_parser is None:
            print("⌨️ Inicializando CommandParser...")
            self._command_parser = CommandParser(app)
        return self._command_parser
    
    def initialize_all(self, app=None):
        """Inicializa todos los componentes en orden correcto"""
        # 1. Capa de enlace (base)
        _ = self.link_manager
        
        # 2. Capas que dependen de link_manager
        _ = self.ack_system
        _ = self.security
        _ = self.discovery
        
        # 3. Capas de aplicación
        _ = self.chat
        _ = self.file_transfer

        if app:
            _ = self.get_command_parser(app)
        
        print("✅ Todos los componentes inicializados")

    def cleanup(self):
        """Limpia recursos en orden inverso"""
        print("🧹 Limpiando recursos...")
        
        if self._discovery:
            self._discovery.stop()
        
        if self._link_manager:
            self._link_manager.close()
        
        print("✅ Recursos liberados")