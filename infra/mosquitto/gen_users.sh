#!/usr/bin/env bash
# Crea el fichero de contraseñas (hash PBKDF2-SHA512) con mosquitto_passwd dentro de Docker.
# Uso:  ./gen_users.sh   (pide las contraseñas de lector, monitor y cada barrera)
set -euo pipefail
cd "$(dirname "$0")/config"
USUARIOS=(lector monitor barrera-1-entrada barrera-1-salida)
: > passwd
for u in "${USUARIOS[@]}"; do
  read -r -s -p "Contraseña para ${u}: " p; echo
  docker run --rm -v "$PWD":/c eclipse-mosquitto:2 mosquitto_passwd -b /c/passwd "$u" "$p"
done
chmod 644 passwd
echo "Usuarios creados en $(pwd)/passwd"
