# Diagramas de componentes y de despliegue (UML 2.5)

**Actualizado:** 01-12-2026 · **Estado:** prototipo 1 (Cama A) en `huerto.mjvirtual.cl`

Complementa a [ARQUITECTURA.md](ARQUITECTURA.md). Los diagramas siguen la notación de UML 2.5,
dibujada con Mermaid (`flowchart`), que no tiene tipos UML propios para estos diagramas.

## Notación

| Elemento UML | Cómo se ve aquí |
| --- | --- |
| Componente | Rectángulo con `«component»` (o `«library»`, `«external»`) y el nombre en negrita |
| Interfaz ofrecida (bola) | Círculo con el nombre de la interfaz (`I…`), unido al componente que la ofrece con línea continua |
| Interfaz requerida | Flecha discontinua `«use»` desde el componente que la necesita hasta el círculo |
| Dependencia | Flecha discontinua con estereotipo (`«import»`, `«use»`) |
| Delegación | Flecha continua `«delegate»` desde una parte interna hasta la interfaz del componente que la contiene |
| Nodo | Recuadro `«device»` (hardware) o `«executionEnvironment»` (software que aloja a otros), anidables |
| Artefacto | Rectángulo `«artifact»` 📄 dentro del nodo donde está desplegado |
| Especificación de despliegue | Rectángulo `«deployment spec»` 📄 (configuración del despliegue) |
| Camino de comunicación | Línea continua **sin flecha**, con el protocolo como estereotipo (`«HTTPS»`, `«MQTT»`) |

## 1. Diagrama de componentes

### 1.1 Vista de caja negra

Cada componente, las interfaces que ofrece y las que necesita.

```mermaid
flowchart TB
  NAV["«component»<br/><b>Navegador</b>"]
  NODO["«component»<br/><b>FirmwareNodo</b>"]

  iPag(("IPaginas"))
  iSSE(("IEventos"))
  iLect(("ILecturas"))

  WEB["«component»<br/><b>web</b>"]
  PROC["«component»<br/><b>procesador</b>"]
  COMUN["«library»<br/><b>comun</b>"]

  iMqtt(("IMqtt"))
  iSql(("ISql"))
  iClima(("IClima"))
  iSmtp(("ISmtp"))

  MQ["«component»<br/><b>mosquitto</b>"]
  DB["«component»<br/><b>MariaDB</b>"]
  OM["«external»<br/><b>Open-Meteo</b>"]
  SM["«external»<br/><b>ServidorSMTP</b>"]

  %% Interfaces ofrecidas (bola)
  WEB --- iPag
  WEB --- iSSE
  WEB --- iLect
  MQ --- iMqtt
  DB --- iSql
  OM --- iClima
  SM --- iSmtp

  %% Interfaces requeridas
  NAV -. "«use»" .-> iPag
  NAV -. "«use»" .-> iSSE
  NODO -. "«use»" .-> iLect
  WEB -. "«use»" .-> iMqtt
  PROC -. "«use»" .-> iMqtt
  WEB -. "«use»" .-> iSmtp
  COMUN -. "«use»" .-> iSql
  COMUN -. "«use»" .-> iClima

  %% Dependencias entre componentes
  WEB -. "«import»" .-> COMUN
  PROC -. "«import»" .-> COMUN
  WEB -. "«use» validación" .-> PROC

  classDef comp fill:#e8f1fb,stroke:#2b5c8a,color:#000
  classDef ext fill:#f2f2f2,stroke:#666,stroke-dasharray:4 3,color:#000
  classDef iface fill:#fff,stroke:#000,color:#000
  class NAV,NODO,WEB,PROC,COMUN,MQ,DB comp
  class OM,SM ext
  class iPag,iSSE,iLect,iMqtt,iSql,iClima,iSmtp iface
```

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

Las partes de cada componente propio y a qué interfaz delegan.

```mermaid
flowchart TB
  subgraph NODO["«component» FirmwareNodo — firmware/nodo"]
    direction TB
    n1["sensores"] --> n2["calibracion"]
    n2 --> n3["buffer<br/>(LittleFS)"]
    n2 --> n5["pantalla + led"]
    n3 --> n4["envio"]
    n6["red + hora<br/>(WiFi, NTP)"] --> n4
  end

  iLect(("ILecturas"))
  n4 -. "«use»" .-> iLect

  subgraph WEB["«component» web — central/web"]
    direction TB
    w1["rutas_api"]
    w2["rutas_tablero, historial,<br/>tendencia, clima, modelos"]
    w3["rutas_config, rutas_exportar"]
    w4["difusor"]
    w5["rutas_piloto + correo"]
  end

  iLect --- WEB
  w1 -- "«delegate»" --> iLect

  iMqtt(("IMqtt"))
  w1 -. "«use»" .-> iMqtt
  w4 -. "«use»" .-> iMqtt

  subgraph PROC["«component» procesador — central/procesador"]
    direction TB
    p1["ingreso + validacion"] --> p2["reglas"]
    p2 --> p3["publicador"]
    p4["tareas periódicas<br/>(analítica, tendencia, clima)"]
    p5["sincronizador<br/>(vacío, iteración 2)"]
  end

  p1 -. "«use»" .-> iMqtt
  p3 -. "«use»" .-> iMqtt
  w1 -. "«use»" .-> p1

  subgraph COMUN["«library» comun — central/comun"]
    direction LR
    c1["db + migrar"]
    c2["sensores + calibracion"]
    c3["analitica"]
    c4["clima"]
  end

  WEB -. "«import»" .-> COMUN
  PROC -. "«import»" .-> COMUN

  classDef iface fill:#fff,stroke:#000,color:#000
  class iLect,iMqtt iface
```

## 2. Diagrama de despliegue

Dónde corre cada artefacto hoy, en el servidor `huerto.mjvirtual.cl`.

```mermaid
flowchart TB
  subgraph CAMA["«device» Cama A — colegio"]
    direction TB
    subgraph ESP["«device» ESP32"]
      direction TB
      aFw["«artifact» 📄<br/>nodo.ino.bin"]
      sCfg["«deployment spec» 📄<br/>config.h"]
      aBuf["«artifact» 📄<br/>buffer LittleFS"]
    end
    SUELO["«device»<br/>sonda de suelo<br/>DFRobot V2"]
    AMB["«device»<br/>DHT11 · fotorresistencia"]
    OLED["«device»<br/>OLED · LED"]
    SUELO ---|"«ADC»"| ESP
    AMB ---|"«GPIO / ADC»"| ESP
    OLED ---|"«I2C / GPIO»"| ESP
  end

  subgraph VPS["«device» VPS — huerto.mjvirtual.cl"]
    direction TB
    subgraph OS["«executionEnvironment» Debian Linux"]
      direction TB
      subgraph NGX["«executionEnvironment» nginx :80 / :443"]
        sNgx["«deployment spec» 📄<br/>nginx-huerto.mjvirtual.cl.conf"]
        aCert["«artifact» 📄<br/>certificado Let's Encrypt<br/>(certbot)"]
      end
      subgraph DK["«executionEnvironment» Docker Engine + Compose"]
        direction TB
        sDc["«deployment spec» 📄<br/>docker-compose.yml · .env"]
        subgraph CW["«executionEnvironment» contenedor web<br/>127.0.0.1:18020"]
          aWeb["«artifact» 📄<br/>imagen web<br/>(gunicorn + Flask)"]
        end
        subgraph CP["«executionEnvironment» contenedor procesador"]
          aProc["«artifact» 📄<br/>imagen procesador"]
        end
        subgraph CM["«executionEnvironment» contenedor mosquitto<br/>127.0.0.1:11883"]
          aMq["«artifact» 📄<br/>eclipse-mosquitto:2<br/>+ mosquitto.conf, acl"]
        end
        subgraph CD["«executionEnvironment» contenedor mariadb<br/>127.0.0.1:13306"]
          aDb["«artifact» 📄<br/>mariadb:11.4<br/>+ schema.sql, semillas.sql"]
        end
        vMq["«artifact» 📄<br/>volumen datos_mosquitto"]
        vDb["«artifact» 📄<br/>volumen datos_mariadb"]
      end
    end
  end

  subgraph CLI["«device» PC, celular o pantalla kiosco"]
    aNav["«executionEnvironment»<br/>navegador web"]
  end

  OMX["«device»<br/>Open-Meteo"]
  SMX["«device»<br/>servidor SMTP"]

  %% Caminos de comunicación (sin dirección)
  ESP ---|"«HTTPS» internet, WiFi del colegio"| NGX
  CLI ---|"«HTTPS» páginas + SSE"| NGX
  NGX ---|"«HTTP» proxy 127.0.0.1:18020"| CW
  CW ---|"«MQTT» red interna :1883"| CM
  CP ---|"«MQTT» red interna :1883"| CM
  CW ---|"«TCP/SQL» red interna :3306"| CD
  CP ---|"«TCP/SQL» red interna :3306"| CD
  CM --- vMq
  CD --- vDb
  CW ---|"«HTTPS»"| OMX
  CP ---|"«HTTPS»"| OMX
  CW ---|"«SMTP»"| SMX

  classDef art fill:#fffbe6,stroke:#8a6d00,color:#000
  classDef spec fill:#f3ecff,stroke:#5b3c8a,color:#000
  class aFw,aBuf,aCert,aWeb,aProc,aMq,aDb,vMq,vDb art
  class sCfg,sNgx,sDc spec
```

| Nodo | Artefactos desplegados | Componente que manifiestan |
| --- | --- | --- |
| «device» ESP32 | `nodo.ino.bin` + `config.h` (no se sube al repositorio) | FirmwareNodo |
| «executionEnvironment» nginx | `nginx-huerto.mjvirtual.cl.conf`, certificado de certbot | — (proxy inverso) |
| contenedor web | imagen construida de `central/web/Dockerfile` (incluye `comun` y la validación del procesador) | web, comun |
| contenedor procesador | imagen construida de `central/procesador/Dockerfile` (incluye `comun`) | procesador, comun |
| contenedor mosquitto | `eclipse-mosquitto:2` + `central/mosquitto/config` | mosquitto |
| contenedor mariadb | `mariadb:11.4` + `central/db/schema.sql`, `semillas.sql` | MariaDB |

Desde internet solo están abiertos los puertos 80 y 443 de nginx. Los puertos 18020, 11883 y 13306
escuchan solo en `127.0.0.1`.

**Variantes del mismo despliegue** (ver [ARQUITECTURA.md §8](ARQUITECTURA.md#8-despliegue)):

- **Desarrollo (PC Windows):** el mismo `docker-compose.yml` sin nginx; la web en `0.0.0.0:8080` y un
  contenedor extra `mariadb_test` (perfil `test`, en memoria, puerto 3307) para `pytest`.
- **Previsto en el colegio (Raspberry Pi):** el nodo `«device» VPS` se reemplaza por una
  `«device» Raspberry Pi` con las mismas imágenes (multi-arquitectura) en la red local; los ESP32 llegan
  directo a la web en `:8080` y la pantalla del huerto abre `/tablero?kiosco=1`.
