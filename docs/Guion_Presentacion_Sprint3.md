# Guion de la presentación · Sprint 3

## 1. Demo en directo (5 min)

Preparar antes: una reserva de **1234BCD** para ahora, una de **5555FFF** para dentro de 3 h y la matrícula **9999XYZ** sin reserva, todas impresas en papel. Dejar abierto el panel del empleado.

| Paso | Qué se enseña | Resultado esperado |
|---|---|---|
| 1 | 1234BCD en la entrada | Se abre la barrera y aparece «Abierta» en el panel |
| 2 | 1234BCD otra vez | «Ya está dentro» |
| 3 | 9999XYZ | «Sin reserva pagada», la barrera no se mueve |
| 4 | 5555FFF | «Llega antes de la hora» |
| 5 | 1234BCD en la salida | Se abre, la reserva pasa a finalizada y la plaza queda libre |
| 6 | Desenchufar el ESP32 | El monitor MQTT muestra `offline` (Last Will) |

Plan B si el OCR falla con la luz de la sala: `python lector_matriculas.py --manual`.

## 2. Características técnicas y mejoras

- La decisión de abrir se toma en la base de datos, con una transacción y bloqueo de fila.
- Se registran todos los accesos, también los denegados, y se ven en el panel.
- La reserva guarda la hora real de entrada y de salida, y la plaza se libera sola al salir.
- El OCR corrige confusiones típicas y no repite la misma matrícula durante 15 s.
- El ESP32 se reconecta solo y avisa si se cae (Last Will). El servo se mueve suave.

## 3. Seguridad

Usuario y contraseña con hash, ACL por barrera (`%u`), TLS con CA propia y verificación del certificado, clave de dispositivo en la API y sin puerto en claro. Enseñar la tabla de pruebas de la documentación técnica.

## 4. Planificación (Gantt)

Ajustar los nombres y las fechas reales del grupo.

```mermaid
gantt
  title AuiPark · Sprint 3
  dateFormat YYYY-MM-DD
  section IoT
  Flashear MicroPython y blink        :a1, 2026-12-01, 2d
  Montaje servo y main.py             :a2, after a1, 3d
  section MQTT
  Mosquitto en Docker                 :b1, 2026-12-02, 2d
  Seguridad (usuarios, ACL, TLS)      :b2, after b1, 3d
  section Aplicación
  Función SQL y endpoint barrera      :c1, 2026-12-03, 3d
  Lector de matrículas (OCR)          :c2, after c1, 4d
  Panel de accesos                    :c3, after c1, 2d
  section Cierre
  Pruebas integradas                  :d1, 2026-12-12, 3d
  Documentación, vídeo y presentación :d2, after d1, 3d
```

| Miembro | Tareas |
|---|---|
| (nombre) | ESP32, firmware y montaje de la barrera |
| (nombre) | Mosquitto y seguridad MQTT |
| (nombre) | Lector de matrículas, API y base de datos |

## 5. Bibliografía

Ver el apartado 10 de la documentación técnica.

## Entrega

- [ ] Presentación + documento de presentación
- [ ] Documentación técnica (`docs/Documentacion_Tecnica_Sprint3.md`)
- [ ] Vídeo: los 6 pasos de la demo, grabados con el móvil enfocando la barrera y la pantalla
