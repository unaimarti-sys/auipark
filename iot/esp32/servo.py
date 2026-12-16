# Control del servo SG90 por PWM (50 Hz, pulso de 0,5 ms a 2,5 ms = 0° a 180°)
from machine import Pin, PWM
import time


class Servo:
    def __init__(self, pin, min_us=500, max_us=2500):
        self.pwm = PWM(Pin(pin), freq=50)
        self.min_us = min_us
        self.max_us = max_us
        self.angulo = None

    def mover(self, angulo, paso=3, pausa_ms=8):
        """Mueve el brazo poco a poco para que la barrera no dé golpes."""
        angulo = max(0, min(180, angulo))
        actual = angulo if self.angulo is None else self.angulo
        sentido = 1 if angulo >= actual else -1
        for a in range(actual, angulo, sentido * paso):
            self._escribir(a)
            time.sleep_ms(pausa_ms)
        self._escribir(angulo)
        self.angulo = angulo

    def _escribir(self, angulo):
        us = self.min_us + (self.max_us - self.min_us) * angulo // 180
        self.pwm.duty_ns(us * 1000)
