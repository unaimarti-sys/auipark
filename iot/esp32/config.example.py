# Copiar como config.py y rellenar (NO subir config.py a Git)
WIFI_SSID = "MiWifi"
WIFI_PASS = "contraseña_wifi"

MQTT_HOST = "192.168.1.50"      # IP del PC con Mosquitto (debe coincidir con el certificado)
MQTT_PORT = 8883                # puerto TLS
MQTT_USER = "barrera-1-entrada" # también es el id de la barrera (la ACL usa este nombre)
MQTT_PASS = "contraseña_mqtt"
CA_FILE = "ca.der"              # certificado de la CA en formato DER (gen_certs.sh lo genera)

SERVO_PIN = 13                  # señal (cable naranja) del SG90
LED_PIN = 2
ANGULO_CERRADA = 0
ANGULO_ABIERTA = 90
SEGUNDOS_ABIERTA = 5
