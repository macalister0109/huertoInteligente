# CLAUDE.md — smartYusChaMau (Huerto Inteligente)

> Complementa `~/.claude/CLAUDE.md`. Aquí va solo lo propio de este proyecto.

## Qué es
Prototipo IoT para el huerto **YusChaMau** del colegio: un ESP32 mide temperatura y humedad (aire y suelo), guarda las lecturas en la base de datos y un tablero web muestra las tendencias. Producción: https://huerto.mjvirtual.cl.
Es un **proyecto grupal del curso MSI607 del Magíster** (no de la especialidad). Tiene apoyo de los docentes de Gastronomía.

## Componentes
- **Firmware:** ESP32 (las pruebas de sensores se hicieron en un Arduino Leonardo). Sketch en `firmware/nodo/` (Arduino IDE o arduino-cli); `firmware/diagnostico/` es PlatformIO.
- **Backend y tablero:** Flask + procesador MQTT + MariaDB en Docker (`central/`). Ingesta: `POST /api/lecturas` → tabla `lecturas`. Comandos y arquitectura en el `CLAUDE.md` de la raíz.

## Reglas propias
- **Hardware:** soy novata en electrónica. Cada conexión va con pin concreto del ESP32, voltaje (3.3 V vs 5 V) y si necesita resistencia. Advierte antes de cualquier cosa que pueda quemar una placa.
- **Sensor de suelo:** los resistivos se corroyeron. El definitivo es **capacitivo**: el código y la calibración deben pensarse para ese tipo.
- **Ingesta:** el endpoint autentica a cada nodo con su propio token (`python -m web.nodos crear <nodo>`): el token va en `firmware/nodo/config.h` y en la BD solo queda su hash. Las lecturas con valores absurdos **no se descartan**: se guardan con el campo marcado como inválido, y las lecturas crudas nunca se borran.
- **WiFi del colegio:** el ESP32 debe reintentar la conexión y no perder lecturas (buffer local) si se cae la red.

## Entregas del Magíster
Cada etapa requiere comparar la **arquitectura propuesta con la final** y hacer una demo en vivo. Si cambias la arquitectura, deja registrado qué cambió y por qué.
