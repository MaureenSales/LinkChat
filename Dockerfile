# Usa una imagen base de Python ligera
FROM python:3.9-slim

# Establece el directorio de trabajo dentro del contenedor
WORKDIR /app

RUN pip install --no-cache-dir cryptography
RUN pip install --no-cache-dir netifaces

# Copia todos los archivos de tu proyecto al directorio de trabajo
COPY . .

# El comando por defecto para ejecutar la aplicación.
# Nota: La interfaz dentro del contenedor macvlan será 'eth0'.
CMD ["python3", "main.py", "eth0"]