"""
Utilidad para detectar automáticamente la interfaz de red correcta
"""
import socket
import fcntl
import struct
import netifaces

def get_mac_address(interface):
    """Obtiene la MAC address de una interfaz"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        info = fcntl.ioctl(s.fileno(), 0x8927, struct.pack('256s', bytes(interface, 'utf-8')[:15]))
        return ':'.join('%02x' % b for b in info[18:24])
    except:
        return None

def get_interface_info(interface):
    """Obtiene información completa de una interfaz"""
    try:
        addrs = netifaces.ifaddresses(interface)
        info = {
            'name': interface,
            'mac': None,
            'ipv4': None,
            'is_up': False,
            'is_loopback': interface.startswith('lo'),
            'is_wireless': interface.startswith('wl') or interface.startswith('wlan')
        }
        
        # MAC address
        if netifaces.AF_LINK in addrs:
            info['mac'] = addrs[netifaces.AF_LINK][0].get('addr', None)
        
        # IPv4 address
        if netifaces.AF_INET in addrs:
            info['ipv4'] = addrs[netifaces.AF_INET][0].get('addr', None)
            info['is_up'] = True
        
        return info
    except:
        return None

def list_network_interfaces():
    """Lista todas las interfaces de red disponibles con su información"""
    interfaces = netifaces.interfaces()
    interface_list = []
    
    print("\n" + "="*60)
    print("INTERFACES DE RED DISPONIBLES")
    print("="*60)
    
    for iface in interfaces:
        info = get_interface_info(iface)
        if info and info['mac']:
            interface_list.append(info)
            
            # Formatear salida
            status = "✅ UP" if info['is_up'] else "❌ DOWN"
            iface_type = ""
            if info['is_loopback']:
                iface_type = "🔄 Loopback"
            elif info['is_wireless']:
                iface_type = "📡 WiFi"
            else:
                iface_type = "🔌 Ethernet"
            
            print(f"\n{status} {iface_type}")
            print(f"  Nombre: {info['name']}")
            print(f"  MAC:    {info['mac']}")
            if info['ipv4']:
                print(f"  IPv4:   {info['ipv4']}")
    
    print("\n" + "="*60 + "\n")
    return interface_list

def select_interface_interactive():
    """Permite al usuario seleccionar una interfaz interactivamente"""
    interface_list = list_network_interfaces()
    
    if not interface_list:
        print("❌ No se encontraron interfaces de red disponibles")
        return None
    
    # Filtrar solo las que están UP
    active_interfaces = [i for i in interface_list if i['is_up']]
    
    if not active_interfaces:
        print("⚠️  No hay interfaces activas disponibles")
        return None
    
    print("Seleccione una interfaz:")
    for idx, info in enumerate(active_interfaces, 1):
        iface_type = ""
        if info['is_loopback']:
            iface_type = "🔄 Loopback"
        elif info['is_wireless']:
            iface_type = "📡 WiFi"
        else:
            iface_type = "🔌 Ethernet"
        
        print(f"  {idx}. {info['name']:<10} {iface_type:<15} MAC: {info['mac']}")
    
    try:
        choice = int(input("\nIngrese el número de interfaz (o 0 para auto-detectar): "))
        
        if choice == 0:
            return auto_select_interface()
        elif 1 <= choice <= len(active_interfaces):
            selected = active_interfaces[choice - 1]
            print(f"\n✅ Seleccionada: {selected['name']} ({selected['mac']})")
            return selected['name']
        else:
            print("❌ Opción inválida")
            return None
    except (ValueError, KeyboardInterrupt):
        print("\n❌ Operación cancelada")
        return None

def check_interface_capabilities(interface):
    """Verifica si la interfaz soporta las capacidades necesarias"""
    print(f"\n🔍 Verificando capacidades de {interface}...")
    
    info = get_interface_info(interface)
    if not info:
        print(f"❌ No se pudo obtener información de {interface}")
        return False
    
    checks = {
        'MAC disponible': info['mac'] is not None,
        'Interfaz activa': info['is_up'],
        'IP asignada': info['ipv4'] is not None,
    }
    
    print("\nResultados:")
    all_ok = True
    for check, status in checks.items():
        icon = "✅" if status else "❌"
        print(f"  {icon} {check}")
        if not status:
            all_ok = False
    
    # Advertencias específicas
    if info['is_loopback']:
        print("\n⚠️  ADVERTENCIA: Esta es una interfaz loopback")
        print("   Solo funciona para pruebas locales (Docker/localhost)")
    
    if info['is_wireless']:
        print("\n⚠️  ADVERTENCIA: Interfaz WiFi detectada")
        print("   Posibles limitaciones:")
        print("   - El router puede bloquear broadcast")
        print("   - Puede haber AP Isolation activo")
        print("   - Recomendado: usar red Ad-Hoc o cable Ethernet")
    
    return all_ok

# Función de utilidad para el config
def get_default_interface():
    """Obtiene la interfaz por defecto, priorizando no-loopback"""
    for iface in netifaces.interfaces():
        info = get_interface_info(iface)
        if info and info['mac'] and info['is_up'] and not info['is_loopback']:
            return iface
    
    # Si no hay ninguna, usar loopback
    return 'lo'


if __name__ == "__main__":
    print("🌐 DETECTOR DE INTERFACES DE RED")
    
    # Listar todas
    list_network_interfaces()
    
    # Selección interactiva
    selected = select_interface_interactive()
    
    if selected:
        check_interface_capabilities(selected)
