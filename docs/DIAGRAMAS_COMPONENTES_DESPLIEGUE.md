# Diagramas de componentes y de despliegue (UML 2.5)

**Actualizado:** 01-12-2026 · **Estado:** prototipo 1 (Cama A) en `huerto.mjvirtual.cl`

Complementa a [ARQUITECTURA.md](ARQUITECTURA.md). Los diagramas están escritos en **PlantUML**: la
fuente son los `.puml` de [diagramas/](diagramas/) y las imágenes son los `.svg` exportados desde ahí.

| Diagrama | Fuente | Imagen |
| --- | --- | --- |
| Componentes, caja negra | [componentes.puml](diagramas/componentes.puml) | `componentes.svg` |
| Componentes, vista interna | [componentes_interna.puml](diagramas/componentes_interna.puml) | `componentes_interna.svg` |
| Despliegue | [despliegue.puml](diagramas/despliegue.puml) | `despliegue.svg` |

## 1. Diagrama de componentes

### 1.1 Vista de caja negra

Cada componente, las interfaces que ofrece (bola) y las que necesita (dependencia `«use»`).

![Diagrama de componentes, caja negra](diagramas/componentes.svg)

| Interfaz | La ofrece | Operaciones | La usan |
| --- | --- | --- | --- |
| `ILecturas` | web | `POST /api/lecturas` (JSON, token por nodo) → `201`, `200`, `409` | FirmwareNodo |
| `IPaginas` | web | `/`, `/tablero`, `/historial`, `/configuracion` (PIN), `/exportar`, `/modelos` | Navegador |
| `IEventos` | web | `GET /api/eventos` (Server-Sent Events) | Navegador |
| `IMqtt` | mosquitto | `huerto/central/lectura` (web → procesador, QoS 1); `huerto/tablero/cama/<nodo>` y `huerto/cama/<nodo>/estado` (procesador → web, retenidos) | web, procesador |
| `ISql` | MariaDB | Base `huerto` | comun (por la web y el procesador) |
| `IClima` | Open-Meteo (DMC, OpenWeather opcionales) | Clima actual de la zona | comun |
| `ISmtp` | Servidor de correo | Envío del formulario «Sumarse al piloto» | web |

La web y el procesador no se llaman directamente: se comunican a través de `IMqtt`. La única
dependencia directa es que la web reutiliza la validación del procesador (`procesador/ingreso.py`).

### 1.2 Vista interna (caja blanca)

Las partes de cada componente propio, con el puerto y la delegación hacia `ILecturas`.

![Diagrama de componentes, vista interna](diagramas/componentes_interna.svg)

## 2. Diagrama de despliegue

Dónde corre cada artefacto hoy, en el servidor `huerto.mjvirtual.cl`. Los nodos son `«device»`
(hardware) o `«executionEnvironment»` / `«container»` (software que aloja a otros); las conexiones son
caminos de comunicación sin dirección, con el protocolo como estereotipo.

![Diagrama de despliegue](diagramas/despliegue.svg)

| Nodo | Artefactos desplegados | Componente que manifiestan |
| --- | --- | --- |
| «device» ESP32 | `nodo.ino.bin` + `config.h` (no se sube al repositorio) | FirmwareNodo |
| «executionEnvironment» nginx | `nginx-huerto.mjvirtual.cl.conf`, certificado de certbot | — (proxy inverso) |
| «container» web | imagen construida de `central/web/Dockerfile` (incluye `comun` y la validación del procesador) | web, comun |
| «container» procesador | imagen construida de `central/procesador/Dockerfile` (incluye `comun`) | procesador, comun |
| «container» mosquitto | `eclipse-mosquitto:2` + `central/mosquitto/config` | mosquitto |
| «container» mariadb | `mariadb:11.4` + `central/db/schema.sql`, `semillas.sql` | MariaDB |

Desde internet solo están abiertos los puertos 80 y 443 de nginx. Los puertos 18020, 11883 y 13306
escuchan solo en `127.0.0.1`.

**Variantes del mismo despliegue** (ver [ARQUITECTURA.md §8](ARQUITECTURA.md#8-despliegue)):

- **Desarrollo (PC Windows):** el mismo `docker-compose.yml` sin nginx; la web en `0.0.0.0:8080` y un
  contenedor extra `mariadb_test` (perfil `test`, en memoria, puerto 3307) para `pytest`.
- **Previsto en el colegio (Raspberry Pi):** el `«device» VPS` se reemplaza por una
  `«device» Raspberry Pi` con las mismas imágenes (multi-arquitectura) en la red local; los ESP32 llegan
  directo a la web en `:8080` y la pantalla del huerto abre `/tablero?kiosco=1`.

## Cómo regenerar las imágenes

Con Java instalado y el `plantuml.jar` oficial
([descarga](https://github.com/plantuml/plantuml/releases/latest)), desde la raíz del repositorio:

```bash
java -jar plantuml.jar -tsvg -Playout=smetana docs/diagramas/*.puml
```

`-Playout=smetana` usa el motor de dibujo que trae PlantUML, así no hace falta instalar Graphviz.
También sirve la extensión *PlantUML* de VS Code (jebbs.plantuml): abrir el `.puml`, `Alt+D` para la
vista previa y «Export Current Diagram» para el SVG.
