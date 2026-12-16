#!/usr/bin/env python3
"""AuiPark · Lector de matrículas (Sprint 3).

Cámara → OpenCV + EasyOCR → API de AuiPark (¿tiene reserva pagada?) → MQTT (TLS) → ESP32 abre la barrera.

Modos:
  python lector_matriculas.py --sentido entrada             # webcam en directo
  python lector_matriculas.py --sentido salida --imagen coche.jpg
  python lector_matriculas.py --sentido entrada --manual    # escribir la matrícula (plan B en la demo)
"""
import argparse
import json
import os
import re
import ssl
import sys
import time

import paho.mqtt.client as mqtt
import requests
from dotenv import load_dotenv

BASE = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE, ".env"))
ENV = os.environ
# Rutas relativas del .env (el certificado de la CA) se resuelven desde esta carpeta, no desde donde se lance
if ENV.get("MQTT_CA") and not os.path.isabs(ENV["MQTT_CA"]):
    ENV["MQTT_CA"] = os.path.normpath(os.path.join(BASE, ENV["MQTT_CA"]))

# Matrícula española actual: 4 números + 3 consonantes (sin vocales, Ñ ni Q)
PATRON = re.compile(r"(\d{4})\s*-?\s*([BCDFGHJKLMNPRSTVWXYZ]{3})")
# Confusiones típicas del OCR
A_NUMERO = str.maketrans({"O": "0", "D": "0", "Q": "0", "I": "1", "L": "1", "Z": "2", "S": "5", "B": "8", "G": "6"})
A_LETRA = str.maketrans({"0": "D", "1": "L", "2": "Z", "5": "S", "8": "B", "6": "G", "4": "A"})


def normalizar(texto):
    """Extrae una matrícula válida del texto leído, corrigiendo confusiones número/letra."""
    t = re.sub(r"[^A-Z0-9]", "", texto.upper())
    t = t.removeprefix("E")  # banda azul europea
    m = PATRON.search(t)
    if m:
        return m.group(1) + m.group(2)
    if len(t) == 7:  # 4 cifras + 3 letras con algún carácter confundido
        candidata = t[:4].translate(A_NUMERO) + t[4:].translate(A_LETRA)
        m = PATRON.fullmatch(candidata)
        if m:
            return candidata
    return None


class LectorOCR:
    def __init__(self):
        import easyocr  # tarda en cargar: solo si se usa la cámara o una imagen
        print("Cargando modelo OCR (la primera vez descarga ~100 MB)...")
        self.reader = easyocr.Reader(["en"], gpu=False, verbose=False)

    def leer(self, imagen):
        import cv2
        gris = cv2.cvtColor(imagen, cv2.COLOR_BGR2GRAY)
        gris = cv2.bilateralFilter(gris, 11, 17, 17)
        textos = self.reader.readtext(gris, allowlist="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -", detail=1)
        # Probamos cada fragmento y también todo junto (a veces separa 1234 y BCD)
        candidatos = [t for _, t, conf in textos if conf > 0.3] + [" ".join(t for _, t, _ in textos)]
        for c in candidatos:
            mat = normalizar(c)
            if mat:
                return mat
        return None


class Barreras:
    """Cliente MQTT del lector: usuario/contraseña + TLS validando la CA propia."""

    def __init__(self):
        self.c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="auipark-lector")
        self.c.username_pw_set(ENV["MQTT_USER"], ENV["MQTT_PASS"])
        self.c.tls_set(ca_certs=ENV["MQTT_CA"], cert_reqs=ssl.CERT_REQUIRED, tls_version=ssl.PROTOCOL_TLS_CLIENT)
        self.c.on_connect = lambda c, u, f, rc, p: (print("MQTT conectado:", rc), c.subscribe("auipark/barrera/+/estado"))
        self.c.on_message = lambda c, u, m: print(f"  [{m.topic}] {m.payload.decode(errors='replace')}")
        self.c.connect(ENV["MQTT_HOST"], int(ENV.get("MQTT_PORT", 8883)), keepalive=60)
        self.c.loop_start()

    def abrir(self, barrera, matricula):
        orden = json.dumps({"accion": "abrir", "matricula": matricula, "t": int(time.time())})
        info = self.c.publish(f"auipark/barrera/{barrera}/cmd", orden, qos=1)
        info.wait_for_publish(5)


def consultar_api(matricula, sentido, barrera):
    r = requests.post(
        ENV["API_URL"].rstrip("/") + "/barrier/check",
        headers={"X-Device-Key": ENV["BARRIER_API_KEY"]},
        json={"parking_id": int(ENV["PARKING_ID"]), "matricula": matricula, "sentido": sentido, "barrera": barrera},
        timeout=10,
    )
    if r.status_code != 200:
        return {"permitido": False, "motivo": f"API {r.status_code}: {r.text[:120]}"}
    return r.json()


def procesar(matricula, sentido, barreras):
    barrera = ENV["BARRERA_ENTRADA"] if sentido == "entrada" else ENV["BARRERA_SALIDA"]
    res = consultar_api(matricula, sentido, barrera)
    if res.get("permitido"):
        print(f"✔ {matricula}: {res['motivo']} → abriendo {barrera}")
        barreras.abrir(barrera, matricula)
    else:
        print(f"✘ {matricula}: {res.get('motivo')} → barrera cerrada")
    return res


def modo_camara(sentido, barreras, ocr, indice):
    import cv2
    cam = cv2.VideoCapture(indice)
    if not cam.isOpened():
        sys.exit("No se puede abrir la cámara")
    ultima, ultima_t, cada = None, 0, 0
    print("Cámara en marcha. Enseña la matrícula · Q para salir")
    while True:
        ok, frame = cam.read()
        if not ok:
            break
        cada += 1
        if cada % 10 == 0:  # OCR cada 10 fotogramas para no saturar la CPU
            mat = ocr.leer(frame)
            # Evita repetir la misma matrícula mientras el coche sigue delante (15 s)
            if mat and (mat != ultima or time.time() - ultima_t > 15):
                ultima, ultima_t = mat, time.time()
                procesar(mat, sentido, barreras)
        if ultima:
            cv2.putText(frame, ultima, (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 0), 3)
        cv2.imshow(f"AuiPark - {sentido}", frame)
        if cv2.waitKey(1) & 0xFF in (ord("q"), ord("Q")):
            break
    cam.release()
    cv2.destroyAllWindows()


def main():
    ap = argparse.ArgumentParser(description="Lector de matrículas AuiPark")
    ap.add_argument("--sentido", choices=["entrada", "salida"], default="entrada")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--imagen", help="leer la matrícula de una foto")
    g.add_argument("--manual", action="store_true", help="escribir las matrículas a mano")
    args = ap.parse_args()

    barreras = Barreras()
    if args.manual:
        while (texto := input("Matrícula (vacío para salir): ").strip()):
            mat = normalizar(texto)
            procesar(mat, args.sentido, barreras) if mat else print("Formato no válido (ej. 1234BCD)")
    elif args.imagen:
        import cv2
        img = cv2.imread(args.imagen)
        if img is None:
            sys.exit("No se puede leer la imagen")
        mat = LectorOCR().leer(img)
        procesar(mat, args.sentido, barreras) if mat else print("No se ha encontrado ninguna matrícula")
    else:
        modo_camara(args.sentido, barreras, LectorOCR(), int(ENV.get("CAMARA", 0)))
    time.sleep(1)  # deja llegar el último estado de la barrera


if __name__ == "__main__":
    main()
