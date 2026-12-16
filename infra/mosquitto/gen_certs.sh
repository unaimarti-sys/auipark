#!/usr/bin/env bash
# Genera una CA propia y el certificado del broker (con la IP/host del PC en el SAN).
# Uso:  ./gen_certs.sh 192.168.1.50 [nombre-dns]
set -euo pipefail
IP="${1:?Indica la IP del PC donde corre Mosquitto, p. ej. ./gen_certs.sh 192.168.1.50}"
DNS="${2:-auipark-mqtt.local}"
cd "$(dirname "$0")"
mkdir -p certs && cd certs

openssl req -x509 -newkey rsa:2048 -nodes -days 825 -sha256 \
  -keyout ca.key -out ca.crt -subj "/CN=AuiPark MQTT CA"

openssl req -newkey rsa:2048 -nodes -sha256 \
  -keyout server.key -out server.csr -subj "/CN=${IP}"
printf "subjectAltName=IP:%s,DNS:%s,DNS:localhost,IP:127.0.0.1\nextendedKeyUsage=serverAuth\n" "$IP" "$DNS" > ext.cnf
openssl x509 -req -in server.csr -CA ca.crt -CAkey ca.key -CAcreateserial \
  -days 825 -sha256 -extfile ext.cnf -out server.crt

# El ESP32 carga la CA en binario (DER)
openssl x509 -in ca.crt -outform der -out ca.der
rm -f server.csr ext.cnf ca.srl
chmod 644 ca.crt ca.der server.crt server.key   # el contenedor (usuario mosquitto) debe leer la clave
chmod 600 ca.key
echo "Certificados en $(pwd): ca.crt (lector), ca.der (ESP32), server.crt/server.key (broker)"
