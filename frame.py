"""
Define la estructura de una trama ethernet para la capa de enlace y el protocolo personalizado de LinkChat
"""

import struct
import re
from enum import IntEnum

class MessageType(IntEnum):
    DISCOVERY = 1
    DISCOVERY_REPLY = 2
    CHAT = 3
    MSG_START = 4
    MSG_DATA = 5
    MSG_END = 6
    FILE_START = 7
    FILE_DATA =  8
    FILE_END = 9
    ACK = 10
    ERROR = 11
    KEY_EXCHANGE = 12     
    SESSION_KEY = 13      


MAX_DATA_SIZE = 1450 # Margen para encabezados y otros datos
HEADER_FORMAT = '!BBIHIH' # Formato del encabezado: !bit mas significativo primero, Version, Message Type, Seq Num, Data Len, File ID, Reserved, Checksum (cada letra representa un tipo de dato)
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
class Frame:
    """
    Trama del protocolo Link-Chat para capa de enlace
    
    Formato del encabezado (14 bytes):
    - Version (1 byte): Versión del protocolo
    - Message Type (1 byte): Tipo de mensaje
    - Sequence Number (4 bytes): Número de secuencia
    - Data Length (2 bytes): Longitud de los datos
    - File ID (4 bytes): Identificador de archivo (si aplica)
    - Checksum (2 bytes): Checksum de los datos
    """
    def __init__(self, src_mac, dst_mac, msg_type = MessageType.CHAT, data=b'', 
                 sequence=0, file_id=0, version=1):
        self.version = version
        self.src_mac = src_mac
        self.dst_mac = dst_mac
        self.msg_type = msg_type
        self.sequence = sequence
        self.data = data
        self.data_len = len(data)
        self.file_id = file_id
        self.checksum = self._calculate_checksum()
      
          

    def _calculate_checksum(self):
        """Calcula checksum simple de los datos"""
        if not self.data:
            return 0
        return sum(self.data) & 0xFFFF

    def to_bytes(self):
        """
        Serializa la trama completa a bytes para envío
        """
        header = struct.pack(
            HEADER_FORMAT,
            self.version,
            self.msg_type,
            self.sequence,
            self.data_len,
            self.file_id,
            self.checksum  
        )
        
        # Agregar direcciones MAC + encabezado + datos
        src_mac_bytes = Frame.mac_to_bytes(self.src_mac)
        dst_mac_bytes = Frame.mac_to_bytes(self.dst_mac)
        
        return dst_mac_bytes + src_mac_bytes + header + self.data

    @classmethod
    def from_bytes(cls, frame_bytes):
        """
        Deserializa bytes en una trama Link-Chat
        """
        if len(frame_bytes) < 12 + HEADER_SIZE:
            raise ValueError("Trama demasiado pequeña")
        
        # Extraer MACs
        dst_mac = cls.bytes_to_mac(frame_bytes[0:6])
        src_mac = cls.bytes_to_mac(frame_bytes[6:12])
        
        # Extraer encabezado
        header_start = 12
        header_end = header_start + HEADER_SIZE
        header_data = frame_bytes[header_start:header_end]
        
        version, msg_type, sequence, data_length, file_id, checksum = struct.unpack(HEADER_FORMAT, header_data)
        
        # Extraer datos
        data_start = header_end
        data_end = data_start + data_length
        data = frame_bytes[data_start:data_end]
        
        # Crear objeto
        frame = cls(src_mac, dst_mac, MessageType(msg_type), data, sequence, file_id, version)
        frame.checksum = checksum
        
        return frame
    
    @staticmethod
    def mac_to_bytes(mac_str):
        """Convierte MAC string a bytes"""
        return bytes.fromhex(mac_str.replace(':', ''))
    
    @staticmethod
    def bytes_to_mac(mac_bytes):
        """Método para conversión a MAC"""
        return ':'.join(f'{b:02x}' for b in mac_bytes)
    
    @staticmethod
    def is_valid_mac(mac_str):
        """
        Verifica si una cadena es una dirección MAC válida (XX:XX:XX:XX:XX:XX)
        
        Args:
            mac_str (str): Cadena a verificar.
            
        Returns:
            bool: True si es una MAC válida, False en caso contrario.
        """
        # Expresión regular para el formato MAC estándar con dos puntos
        mac_pattern = r'^([0-9A-Fa-f]{2}[:-]){5}([0-9A-Fa-f]{2})$'
        return re.match(mac_pattern, mac_str) is not None
    
    def verify_checksum(self):
            """Verifica la integridad de los datos"""
            calculated = self._calculate_checksum()
            return calculated == self.checksum
   
    def is_broadcast(self):
        """Verifica si es una trama broadcast"""
        return self.dst_mac.upper() == 'FF:FF:FF:FF:FF:FF'
    

    