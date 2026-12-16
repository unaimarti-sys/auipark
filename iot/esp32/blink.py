# Fase 1 · Comprobación del firmware MicroPython: parpadeo del LED integrado (GPIO2)
# Uso:  mpremote connect /dev/tty.usbserial-XXXX run blink.py
from machine import Pin
import time

led = Pin(2, Pin.OUT)
print("MicroPython OK - parpadeando LED en GPIO2 (Ctrl+C para parar)")
while True:
    led.value(not led.value())
    time.sleep(0.5)
