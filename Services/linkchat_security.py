"""
Capa de seguridad para Link-Chat
Implementa cifrado híbrido (RSA + AES) y firma digital de mensajes
"""

import os
import json
import time
import hashlib
import hmac
from base64 import b64encode, b64decode
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend
from frame import MessageType

class SecurityLayer:
    """
    Maneja toda la criptografía de Link-Chat:
    - Generación de claves RSA (pública/privada)
    - Intercambio seguro de claves
    - Cifrado/descifrado de mensajes con AES-256
    - Firma digital de mensajes
    - Verificación de integridad
    """
    
    def __init__(self, link_manager, key_size=2048):
        """
        Inicializa la capa de seguridad
        
        Args:
            link_manager: Gestor de capa de enlace
            key_size: Tamaño de claves RSA (2048 o 4096)
        """

        self.link_manager = link_manager
        self.key_size = key_size
        
        # Claves propias
        self.private_key = None
        self.public_key = None
        
        # Claves públicas de otros hosts {mac: public_key}
        self.peer_public_keys = {}
        
        # Claves de sesión AES {mac: aes_key}
        self.session_keys = {}
        
        # Nonces para prevenir replay attacks
        self.used_nonces = set()
        self.nonce_max_age = 300  # 5 minutos
        
        # Generar par de claves
        self._generate_keypair()
        
        # Registrar handlers
        self.link_manager.register_handler(MessageType.KEY_EXCHANGE, self._handle_key_exchange)
        self.link_manager.register_handler(MessageType.SESSION_KEY, self._handle_session_key)
        
        print(f"[Security] Capa de seguridad inicializada (RSA-{key_size})")

    def _generate_keypair(self):
        """Genera par de claves RSA"""
        print("[Security] Generando par de claves RSA...")
        
        self.private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=self.key_size,
            backend=default_backend()
        )
        
        self.public_key = self.private_key.public_key()
        
        print("[Security] ✓ Claves generadas")

    def send_secure_msg(self, target_mac, message):
        try:
            # Cifrar mensaje
            plaintext = message.encode('utf-8')
            encrypted_msg = self.encrypt_message(target_mac, plaintext)
            
            # Enviar como JSON
            import json
            data = json.dumps(encrypted_msg).encode('utf-8')
            self.link_manager.send_message(
                dst_mac=target_mac,
                msg_type= MessageType.CHAT,  # Reusar tipo CHAT
                data=data
            )
            
        except Exception as e:
            print(f"Error cifrando mensaje: {e}")

    def get_public_key_bytes(self):
        """Obtiene la clave pública en formato bytes para transmisión"""
        pem = self.public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
        return pem

    def load_peer_public_key(self, mac, key_bytes):
        """
        Carga la clave pública de un peer
        
        Args:
            mac: MAC del peer
            key_bytes: Clave pública en formato PEM
        """
        try:
            public_key = serialization.load_pem_public_key(
                key_bytes,
                backend=default_backend()
            )
            self.peer_public_keys[mac.lower()] = public_key
            print(f"[Security] Clave pública de {mac} almacenada")
            return True
        except Exception as e:
            print(f"[Security] Error cargando clave pública: {e}")
            return False

    def exchange_keys(self, target_mac):
        """
        Inicia intercambio de claves con un host
        
        Args:
            target_mac: MAC del host destino
        """
        print(f"[Security] Intercambiando claves con {target_mac}")
        
        key_data = {
            'public_key': b64encode(self.get_public_key_bytes()).decode('utf-8'),
            'timestamp': time.time(),
            'is_request': True  # Marcar como solicitud inicial
        }
        
        data = json.dumps(key_data).encode('utf-8')
        
        self.link_manager.send_message(
            dst_mac=target_mac,
            msg_type=MessageType.KEY_EXCHANGE,
            data=data
        )

    def _handle_key_exchange(self, frame, sender_mac):
        """Maneja solicitudes de intercambio de claves"""
        try:
            key_data = json.loads(frame.data.decode('utf-8'))
            public_key_b64 = key_data['public_key']
            public_key_bytes = b64decode(public_key_b64)
            is_request = key_data.get('is_request', False)
            
            # Almacenar clave pública del peer
            self.load_peer_public_key(sender_mac, public_key_bytes)
            
            # Si esto es una solicitud inicial (is_request == True), el receptor
            # es responsable de responder y de generar la clave de sesión.
            if is_request:
                # 1. Responder con nuestra clave pública
                response_data = {
                    'public_key': b64encode(self.get_public_key_bytes()).decode('utf-8'),
                    'timestamp': time.time(),
                    'is_request': False  # Marcar como respuesta
                }
                
                self.link_manager.send_message(
                    dst_mac=sender_mac,
                    msg_type=MessageType.KEY_EXCHANGE,
                    data=json.dumps(response_data).encode('utf-8')
                )
                
                print(f"[Security] Respondiendo intercambio de claves a {sender_mac}")
            
                # 2. Generar y enviar la clave de sesión (solo si no existe ya)
                #    El que inicia la comunicación (cliente) NO hace esto, solo espera.
                if sender_mac.lower() not in self.session_keys:
                    self._generate_and_send_session_key(sender_mac)
            
        except Exception as e:
            print(f"[Security] Error en intercambio de claves: {e}")

    def _generate_and_send_session_key(self, target_mac):
        """
        Genera y envía clave de sesión AES cifrada con RSA
        
        Args:
            target_mac: MAC del destinatario
        """
        if target_mac.lower() not in self.peer_public_keys:
            print(f"[Security] No hay clave pública para {target_mac}")
            return False
        
        # Generar clave AES-256 aleatoria
        aes_key = os.urandom(32)  # 256 bits
        
        # Almacenar localmente
        self.session_keys[target_mac.lower()] = aes_key
        
        # Cifrar con clave pública del peer
        peer_public_key = self.peer_public_keys[target_mac.lower()]
        
        encrypted_key = peer_public_key.encrypt(
            aes_key,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None
            )
        )
        
        # Enviar clave cifrada
        session_data = {
            'encrypted_key': b64encode(encrypted_key).decode('utf-8'),
            'timestamp': time.time()
        }
        
        self.link_manager.send_message(
            dst_mac=target_mac,
            msg_type=MessageType.SESSION_KEY,
            data=json.dumps(session_data).encode('utf-8')
        )
        
        print(f"[Security] Clave de sesión generada y enviada a {target_mac}")
        return True

    def _handle_session_key(self, frame, sender_mac):
        """Maneja recepción de clave de sesión"""
        try:
            session_data = json.loads(frame.data.decode('utf-8'))
            encrypted_key_b64 = session_data['encrypted_key']
            encrypted_key = b64decode(encrypted_key_b64)
            
            # Descifrar con nuestra clave privada
            aes_key = self.private_key.decrypt(
                encrypted_key,
                padding.OAEP(
                    mgf=padding.MGF1(algorithm=hashes.SHA256()),
                    algorithm=hashes.SHA256(),
                    label=None
                )
            )
            
            # Almacenar clave de sesión
            self.session_keys[sender_mac.lower()] = aes_key
            
            print(f"[Security] ✓ Clave de sesión establecida con {sender_mac}")
            
        except Exception as e:
            print(f"[Security] Error procesando clave de sesión: {e}")

    def encrypt_message(self, target_mac, plaintext):
        """
        Cifra un mensaje con AES-256-GCM
        
        Args:
            target_mac: MAC del destinatario
            plaintext: Mensaje en texto plano (bytes)
            
        Returns:
            dict: Mensaje cifrado con metadata
        """
        mac_key = target_mac.lower()
        
        if mac_key not in self.session_keys:
            raise ValueError(f"No hay clave de sesión con {target_mac}")
        
        aes_key = self.session_keys[mac_key]
        
        # Generar IV aleatorio (12 bytes para GCM)
        iv = os.urandom(12)
        
        # Generar nonce único
        nonce = os.urandom(16)
        
        # Cifrar con AES-GCM (proporciona autenticación)
        cipher = Cipher(
            algorithms.AES(aes_key),
            modes.GCM(iv),
            backend=default_backend()
        )
        
        encryptor = cipher.encryptor()
        
        # Agregar timestamp como dato autenticado adicional
        aad = str(time.time()).encode('utf-8')
        encryptor.authenticate_additional_data(aad)
        
        ciphertext = encryptor.update(plaintext) + encryptor.finalize()
        
        # Obtener tag de autenticación
        tag = encryptor.tag
        
        # Retornar mensaje cifrado completo
        encrypted_msg = {
            'ciphertext': b64encode(ciphertext).decode('utf-8'),
            'iv': b64encode(iv).decode('utf-8'),
            'tag': b64encode(tag).decode('utf-8'),
            'nonce': b64encode(nonce).decode('utf-8'),
            'aad': b64encode(aad).decode('utf-8')
        }
        
        return encrypted_msg

    def decrypt_message(self, sender_mac, encrypted_msg):
        """
        Descifra un mensaje AES-256-GCM
        
        Args:
            sender_mac: MAC del remitente
            encrypted_msg: Diccionario con mensaje cifrado
            
        Returns:
            bytes: Mensaje descifrado
        """
        mac_key = sender_mac.lower()
        
        if mac_key not in self.session_keys:
            raise ValueError(f"No hay clave de sesión con {sender_mac}")
        
        aes_key = self.session_keys[mac_key]
        
        # Extraer componentes
        ciphertext = b64decode(encrypted_msg['ciphertext'])
        iv = b64decode(encrypted_msg['iv'])
        tag = b64decode(encrypted_msg['tag'])
        nonce = b64decode(encrypted_msg['nonce'])
        aad = b64decode(encrypted_msg['aad'])
        
        # Verificar nonce (prevenir replay attacks)
        if nonce in self.used_nonces:
            raise ValueError("Replay attack detectado: nonce duplicado")
        
        self.used_nonces.add(nonce)
        
        # Descifrar
        cipher = Cipher(
            algorithms.AES(aes_key),
            modes.GCM(iv, tag),
            backend=default_backend()
        )
        
        decryptor = cipher.decryptor()
        decryptor.authenticate_additional_data(aad)
        
        plaintext = decryptor.update(ciphertext) + decryptor.finalize()
        
        return plaintext

    def sign_data(self, data):
        """
        Firma digitalmente datos con clave privada
        
        Args:
            data: Datos a firmar (bytes)
            
        Returns:
            bytes: Firma digital
        """
        signature = self.private_key.sign(
            data,
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.MAX_LENGTH
            ),
            hashes.SHA256()
        )
        
        return signature

    def verify_signature(self, sender_mac, data, signature):
        """
        Verifica firma digital de un mensaje
        
        Args:
            sender_mac: MAC del remitente
            data: Datos originales (bytes)
            signature: Firma a verificar (bytes)
            
        Returns:
            bool: True si la firma es válida
        """
        mac_key = sender_mac.lower()
        
        if mac_key not in self.peer_public_keys:
            print(f"[Security] No hay clave pública para verificar firma de {sender_mac}")
            return False
        
        public_key = self.peer_public_keys[mac_key]
        
        try:
            public_key.verify(
                signature,
                data,
                padding.PSS(
                    mgf=padding.MGF1(hashes.SHA256()),
                    salt_length=padding.PSS.MAX_LENGTH
                ),
                hashes.SHA256()
            )
            return True
        except Exception:
            return False

    def has_session_key(self, mac):
        """
        Verifica si existe clave de sesión con un host
        
        Args:
            mac: MAC del host
            
        Returns:
            bool: True si existe clave de sesión
        """
        return mac.lower() in self.session_keys

    def clear_session_key(self, mac):
        """
        Elimina clave de sesión con un host
        
        Args:
            mac: MAC del host
        """
        mac_key = mac.lower()
        
        if mac_key in self.session_keys:
            del self.session_keys[mac_key]
            print(f"[Security] Clave de sesión con {mac} eliminada")

    def get_session_info(self):
        """
        Obtiene información sobre sesiones activas
        
        Returns:
            dict: Información de sesiones
        """
        return {
            'active_sessions': len(self.session_keys),
            'known_peers': len(self.peer_public_keys),
            'sessions': list(self.session_keys.keys())
        }

    def cleanup_old_nonces(self):
        """Limpia nonces antiguos para liberar memoria"""
        # En una implementación completa, deberías almacenar timestamps
        # Por ahora, limitar tamaño del set
        if len(self.used_nonces) > 10000:
            self.used_nonces.clear()
            print("[Security] Cache de nonces limpiado")