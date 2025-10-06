"""
Implementa la capa de enlace utilizando raw sockets.
Maneja el envío y recepción de tramas Link-Chat.
"""

import socket
import struct
import time
import threading
from frame import Frame, MessageType

ETHERTYPE_LINKCHAT = 0x88B7  # EtherType personalizado para Link-Chat
BROADCAST_MAC = 'ff:ff:ff:ff:ff:ff'

class LinkLayer:
    def __init__(self, interface='eth0'):  
        """ 
        Inicializa la capa de enlace
        
        Args:
            interface (str): Nombre de la interfaz de red (ej. 'eth0')
        """
        self.interface = interface
        self.local_mac = self._get_interface_mac()
        self.sock = None
        self.running = False
        self._create_socket()

    def _get_interface_mac(self):
        """
        Obtiene la dirección MAC de la interfaz local
        
        Returns:
            str: Dirección MAC en formato XX:XX:XX:XX:XX:XX
        """
        # Leer MAC desde /sys/class/net
        try:
            with open(f'/sys/class/net/{self.interface}/address', 'r') as f:
                mac = f.read().strip()
                return mac
        except FileNotFoundError:
            raise ValueError(f"Interfaz {self.interface} no encontrada")

    def _create_socket(self):
        """Crea y configura raw socket para la comunicación"""
        # AF_PACKET nivel de acceso capa 2 OSI para recibir/eviar paquetes en Linux
        # SOCK_RAW permite acceso a tramas Ethernet completas
        # htons(ETHERTYPE_LINKCHAT) filtra solo tramas con nuestro EtherType
        self.sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(ETHERTYPE_LINKCHAT))
        
        # asociación del socket a la interfaz de red
        self.sock.bind((self.interface, 0))

    def send_frame(self, frame):
        """Envía una trama Link-Chat a través del socket raw"""
        
        frame_bytes = self._build_ethernet_frame(frame)
        self.sock.send(frame_bytes)

    def _build_ethernet_frame(self, frame: Frame):
        """Construye la trama Ethernet completa con ethertype y payload"""
        
        ethertype = struct.pack('!H', ETHERTYPE_LINKCHAT)
        
        dst_mac = Frame.mac_to_bytes(frame.dst_mac)
        src_mac = Frame.mac_to_bytes(frame.src_mac)
        
        linkchat_payload = frame.to_bytes()[12:]  # Omitir las primeras 12 bytes (MACs)

        return dst_mac + src_mac + ethertype + linkchat_payload
    
    def receive_frame(self, timeout=None):
        """Recibe una trama Ethernet desde el socket raw"""
        # recvfrom(): Recibe datos y retorna tanto los datos como la dirección del remitente
        # 1500 bytes de datos + 18 bytes de cabecera Ethernet

        try:
            if timeout:
                self.sock.settimeout(timeout)
            else:
                self.sock.settimeout(None)

            eth_frame, addr = self.sock.recvfrom(1518)  # MTU Ethernet
            frame, sender_mac = self._parse_ethernet_frame(eth_frame)
            return frame, sender_mac
        except socket.timeout:
            return None, None
        except Exception as e:
            print(f"Error recibiendo trama: {e}")
            import traceback
            traceback.print_exc()
            return None, None
    
    def _parse_ethernet_frame(self, eth_frame):
        """Parsea una trama Ethernet y extrae el payload Link-Chat"""

        dst_mac = Frame.bytes_to_mac(eth_frame[0:6])
        src_mac = Frame.bytes_to_mac(eth_frame[6:12])

        ethertype = struct.unpack('!H', eth_frame[12:14])[0]

        if ethertype != ETHERTYPE_LINKCHAT:
            raise ValueError(f"EtherType incorrecto: {ethertype:04x}")
        
        # (agregar MACs al inicio para compatibilidad)
        linkchat_payload = eth_frame[6:12] + eth_frame[0:6] + eth_frame[14:]

        frame = Frame.from_bytes(linkchat_payload)

        return frame, src_mac

    def close(self):
        """Cierra el socket"""
        self.running = False
        if self.sock:
            self.sock.close()
            self.sock = None
            print("Socket cerrado")