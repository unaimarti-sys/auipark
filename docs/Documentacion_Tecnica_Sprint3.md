# AuiPark · Sprint 3 · Barrera física con ESP32, cámara y MQTT

## 1. Objetivo

Simular la entrada y la salida de vehículos de un parking con una barrera real. Una cámara lee la matrícula, la aplicación comprueba si tiene una reserva pagada y, si la tiene, envía por MQTT la orden de abrir a un ESP32 que mueve un servo.

## 2. Arquitectura

```
 Webcam ──► Lector de matrículas (PC, Python) ──HTTPS──► API AuiPark (Vercel) ──► Supabase (PostgreSQL)
                    │                                    registrar_acceso()       tabla accesos
                    │ MQTT sobre TLS (8883), usuario "lector"
                    ▼
            Mosquitto (Docker, infra/) ──► ESP32 "barrera-1-entrada" ──PWM──► Servo SG90 (barrera)
                                       └─► ESP32 "barrera-1-salida"
```

Flujo de una entrada:

1. La webcam enseña el coche y OpenCV + EasyOCR leen el texto. El script se queda con lo que encaja con una matrícula española (`1234BCD`) y corrige confusiones típicas (O↔0, I↔1, B↔8).
2. El lector llama a `POST /api/barrier/check` con la cabecera `X-Device-Key`.
3. La función de Postgres `registrar_acceso()` busca una reserva **confirmada** (pagada) de esa matrícula en ese parking, dentro de su franja horaria. Guarda el intento en `accesos` y responde `permitido: true/false`.
4. Si se permite, el lector publica `{"accion":"abrir","matricula":"1234BCD"}` en `auipark/barrera/barrera-1-entrada/cmd`.
5. El ESP32 recibe la orden, sube la barrera 90°, publica `abierta`, espera 5 s, la baja y publica `cerrada`.
6. En la salida se repite el proceso. La reserva pasa a `finalizada` y se libera la plaza.

## 3. Tecnologías

| Parte | Tecnología |
|---|---|
| Microcontrolador | ESP32 DevKit con firmware MicroPython 1.24 |
| Actuador | Servo SG90 (PWM 50 Hz, pulso de 0,5 a 2,5 ms) |
| Broker | Eclipse Mosquitto 2 en Docker |
| Cliente MQTT del ESP32 | `umqtt.simple` (incluido en MicroPython) |
| Lector de matrículas | Python 3, OpenCV, EasyOCR, paho-mqtt 2, requests |
| API | Node 20 + Express (Vercel), endpoint nuevo `/api/barrier/check` |
| Base de datos | Supabase PostgreSQL: tabla `accesos` y función `registrar_acceso()` |
| Seguridad | TLS 1.2 con CA propia (OpenSSL), contraseñas PBKDF2 (`mosquitto_passwd`), ACL |

## 4. Fase 1 · Firmware MicroPython en el ESP32

```bash
pip install esptool mpremote
# Descargar el .bin de https://micropython.org/download/ESP32_GENERIC/
esptool.py --chip esp32 --port /dev/tty.usbserial-0001 erase_flash
esptool.py --chip esp32 --port /dev/tty.usbserial-0001 --baud 460800 write_flash -z 0x1000 ESP32_GENERIC-v1.24.1.bin
mpremote connect /dev/tty.usbserial-0001 run iot/esp32/blink.py      # el LED azul (GPIO2) parpadea
```

En Windows el puerto es `COMx`. Si no aparece, falta el driver CP210x o CH340.

**Incidencia real con nuestra WeMos D1 R32:** el borrado terminaba «en 0.0 segundos» y la grabación fallaba con `MD5 of file does not match data in flash`. La placa seguía arrancando el sketch de Arduino que traía. El registro de estado de la flash valía `0x5200`: con el bit **CMP** activo y los BP a 0, toda la memoria queda protegida contra escritura. Se arregló quitando la protección y volviendo a flashear:

```bash
esptool --chip esp32 --port /dev/cu.usbserial-120 read-flash-status --bytes 2              # 0x5200
esptool --chip esp32 --port /dev/cu.usbserial-120 write-flash-status --non-volatile --bytes 2 0x0200
```

Después el borrado tardó 4,6 s, la grabación quedó verificada (`Hash of data verified`) y arrancó `MicroPython v1.29.0`.

## 5. Fase 2 · Conexión de la barrera

| SG90 | ESP32 |
|---|---|
| Marrón (GND) | GND |
| Rojo (+5 V) | VIN / 5V |
| Naranja (señal) | GPIO 13 |

Si el servo hace reiniciar el ESP32 al moverse, aliméntalo con una fuente de 5 V aparte y une las masas.

Subir el programa:

```bash
cd iot/esp32
cp config.example.py config.py        # WiFi, IP del broker y usuario/contraseña MQTT
cp ../../infra/mosquitto/certs/ca.der .
mpremote connect /dev/tty.usbserial-0001 cp config.py servo.py main.py ca.der :
mpremote connect /dev/tty.usbserial-0001 reset    # main.py arranca solo
```

Código principal: `iot/esp32/main.py` (WiFi, NTP, TLS, MQTT con reconexión y Last Will) y `iot/esp32/servo.py` (movimiento suave del servo).

## 6. Fase 3 · Lectura de matrículas y validación

- Script: `iot/lector/lector_matriculas.py`.
- Modos: webcam en directo, `--imagen foto.jpg` y `--manual` (plan B para la demo).
- API: `server/controllers/barrier.controller.js`, `server/models/access.model.js` y `server/middlewares/device.js` (clave del dispositivo comparada en tiempo constante).
- Base de datos: `supabase/sprint3_barrera.sql`.

| Caso | Resultado |
|---|---|
| Reserva confirmada para ahora (o en los próximos 30 min) | Abre y guarda `entrada_real` |
| Llega antes de su franja | Denegado: «Llega antes de la hora de su reserva» |
| Ya está dentro | Denegado: «El vehículo ya está dentro del parking» |
| Sin reserva, cancelada o en otro parking | Denegado |
| Salida de un coche que entró | Abre, finaliza la reserva y libera la plaza |

El panel del empleado y la pestaña **Barrera** del admin muestran los accesos en tiempo casi real (se refrescan cada 5 s).

```bash
cd iot/lector
uv venv --python 3.12 .venv && source .venv/bin/activate   # OpenCV/PyTorch aún no soportan Python 3.15
uv pip install -r requirements.txt
cp .env.example .env                  # URL de la API, BARRIER_API_KEY, MQTT
python lector_matriculas.py --sentido entrada
```

## 7. Fase 4 · Servidor MQTT

Mosquitto se añade al `docker-compose.yml` de `infra/` y solo publica el puerto **8883** (TLS).

```bash
cd infra/mosquitto
./gen_certs.sh 192.168.1.50           # IP del PC: va en el certificado
./gen_users.sh                        # lector, monitor, barrera-1-entrada, barrera-1-salida
cd .. && docker compose up -d mosquitto
docker logs -f auipark-mosquitto
```

Temas:

| Tema | Quién escribe | Quién lee |
|---|---|---|
| `auipark/barrera/<id>/cmd` | lector | la barrera `<id>` |
| `auipark/barrera/<id>/estado` | la barrera `<id>` (retenido, con Last Will `offline`) | lector y monitor |

## 8. Fase 5 · Seguridad MQTT

1. **Usuario y contraseña:** `allow_anonymous false`. Las contraseñas se guardan con hash PBKDF2-SHA512 en `passwd`.
2. **ACL** (`infra/mosquitto/config/acl`):
   - `lector` solo escribe órdenes y lee estados.
   - `monitor` solo lee.
   - Cada barrera, gracias al patrón `%u`, solo puede leer **sus** órdenes y escribir **su** estado. Así, una barrera comprometida no puede abrir otra.
3. **Cifrado:** TLS 1.2+ con CA propia. El certificado del broker lleva la IP en el SAN. El ESP32 y el lector **verifican** el certificado (`CERT_REQUIRED`), así que un broker falso no sirve. El ESP32 sincroniza la hora por NTP para validar las fechas.
4. **Extra en la aplicación:** el endpoint de la barrera exige `X-Device-Key`. La decisión se toma en la base de datos, nunca en el ESP32, y se registran todos los intentos.

Pruebas realizadas (broker local con esta misma configuración):

| Prueba | Resultado |
|---|---|
| Conexión anónima | `Connection Refused: not authorised` |
| Contraseña incorrecta | `Connection Refused: not authorised` |
| Conexión sin TLS al 8883 | Conexión cortada |
| `lector` publica en `barrera-1-entrada/cmd` | La barrera la recibe |
| `barrera-1-salida` intenta leer órdenes de `barrera-1-entrada` | No recibe nada |
| `barrera-1-salida` y `monitor` intentan publicar una orden | El broker la descarta |
| Lector `--manual` con 1234BCD (pagada) y 9999XYZ (sin reserva) | Abre la primera y deniega la segunda |

## 9. Ficheros nuevos o modificados

```
supabase/sprint3_barrera.sql                 tabla accesos + función registrar_acceso()
server/routes.js                             /barrier/check, /empleado/accesses, /admin/accesses
server/controllers/barrier.controller.js
server/models/access.model.js
server/middlewares/device.js
server/config.js, server/errors.js, .env.example
client/src/components/panels/AccessLog.jsx   tabla de accesos (empleado y admin)
client/src/views/EmpleadoPage.jsx, AdminPage.jsx
infra/docker-compose.yml                     servicio mosquitto
infra/mosquitto/                             mosquitto.conf, acl, gen_certs.sh, gen_users.sh
iot/esp32/                                   blink.py, main.py, servo.py, config.example.py
iot/lector/                                  lector_matriculas.py, requirements.txt, .env.example
```

## 10. Bibliografía

- MicroPython. *Quick reference for the ESP32*. https://docs.micropython.org/en/latest/esp32/quickref.html
- MicroPython. *umqtt.simple*. https://github.com/micropython/micropython-lib/tree/master/micropython/umqtt.simple
- Eclipse Mosquitto. *mosquitto.conf man page*. https://mosquitto.org/man/mosquitto-conf-5.html
- Eclipse Paho. *paho-mqtt Python client*. https://eclipse.dev/paho/files/paho.mqtt.python/html/
- JaidedAI. *EasyOCR*. https://github.com/JaidedAI/EasyOCR
- OpenCV. *Documentation*. https://docs.opencv.org/
- Espressif. *esptool.py*. https://docs.espressif.com/projects/esptool/
- Supabase. *Database Functions*. https://supabase.com/docs/guides/database/functions
- OASIS. *MQTT Version 5.0*. https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html
