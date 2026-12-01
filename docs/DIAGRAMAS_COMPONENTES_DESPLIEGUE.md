# Diagramas de componentes y de despliegue

**Actualizado:** 01-12-2026 · **Estado:** prototipo 1 (Cama A) en `huerto.mjvirtual.cl`

Complementa a [ARQUITECTURA.md](ARQUITECTURA.md). Mermaid no tiene un tipo propio para diagramas
UML de componentes ni de despliegue, así que se dibujan con `flowchart`: los **subgrafos** son
componentes o nodos físicos, y las flechas indican quién usa a quién (con el protocolo en la etiqueta).

## 1. Diagrama de componentes

Qué piezas de software hay y qué interfaces usan entre ellas.

```mermaid
flowchart TB
  subgraph NODO["«componente» Firmware del nodo (firmware/nodo)"]
    direction TB
    SEN["sensores<br/>suelo, DHT11, luz"]
    CAL["calibracion<br/>% y color local"]
    BUF["buffer<br/>LittleFS, 720 lecturas"]
    ENV["envio<br/>cliente HTTPS"]
    UI["pantalla + led<br/>OLED y LED"]
    HORA["hora + red<br/>NTP y WiFi"]
    SEN --> CAL --> BUF --> ENV
    CAL --> UI
    HORA --> ENV
  end

  subgraph WEB["«componente» web (central/web, Flask)"]
    direction TB
    API["rutas_api<br/>POST /api/lecturas"]
    TAB["rutas_tablero / historial /<br/>tendencia / clima / modelos"]
    CONF["rutas_config<br/>PIN + CSRF"]
    EXP["rutas_exportar<br/>CSV"]
    DIF["difusor<br/>SSE /api/eventos"]
    PIL["rutas_piloto + correo<br/>formulario portada"]
  end

  subgraph PROC["«componente» procesador (central/procesador)"]
    direction TB
    ING["ingreso + validacion"]
    REG["reglas<br/>suelo, temperatura, luz"]
    PUB["publicador<br/>tarjeta y estado"]
    TAR["tareas periódicas<br/>analitica, tendencia, clima"]
    SIN["sincronizador<br/>(vacío, iteración 2)"]
    ING --> REG --> PUB
  end

  subgraph COMUN["«librería» comun (central/comun)"]
    direction LR
    CDB["db + migrar"]
    CSE["sensores +<br/>calibracion"]
    CAN["analitica"]
    CCL["clima<br/>proveedores + caché"]
  end

  MQ[["«componente» mosquitto<br/>broker MQTT"]]
  DB[("«componente» MariaDB<br/>base huerto")]
  OM(["«externo» Open-Meteo<br/>(DMC / OpenWeather opc.)"])
  SMTP(["«externo» servidor SMTP"])
  NAV(["«actor» Navegador<br/>tablero / kiosco"])

  ENV -- "HTTPS + token<br/>JSON lectura" --> API
  API -. "usa validación" .-> ING
  API -- "publica id<br/>huerto/central/lectura" --> MQ
  MQ -- "suscribe" --> ING
  PUB -- "retenidos<br/>huerto/tablero/cama/#lt;nodo#gt;" --> MQ
  MQ -- "suscribe" --> DIF
  DIF -- "SSE" --> NAV
  NAV -- "HTTPS" --> TAB
  NAV -- "HTTPS" --> CONF
  PIL -- "SMTP" --> SMTP

  WEB -. "importa" .-> COMUN
  PROC -. "importa" .-> COMUN
  CDB -- "SQL" --> DB
  CCL -- "HTTPS" --> OM
```

| Componente | Interfaz que ofrece | Interfaces que usa |
| --- | --- | --- |
| Firmware del nodo | OLED y LED (local) | `POST /api/lecturas` (HTTPS), NTP, WiFi |
| web | `/api/lecturas`, páginas, `/api/eventos` (SSE), exportación | MQTT (publica y suscribe), SQL, SMTP, clima |
| procesador | Tópicos `huerto/tablero/cama/<nodo>` y `huerto/cama/<nodo>/estado` (retenidos) | MQTT (suscribe), SQL, clima |
| mosquitto | MQTT con usuario y ACL por servicio | — |
| MariaDB | SQL (base `huerto`) | — |
| comun | Código compartido: BD, migraciones, calibración, análisis, clima | SQL, HTTPS a proveedores de clima |

## 2. Diagrama de despliegue

Dónde corre cada componente hoy, en el servidor `huerto.mjvirtual.cl`.

```mermaid
flowchart TB
  subgraph CAMPO["«dispositivo» Cama A — colegio"]
    direction TB
    ESP["«dispositivo» ESP32<br/>firmware nodo.ino"]
    SENS["sonda de suelo DFRobot V2<br/>DHT11 · fotorresistencia<br/>OLED · LED"]
    SENS --- ESP
  end

  WIFI(["WiFi del colegio<br/>→ internet"])
  ESP -- "WiFi" --> WIFI

  subgraph VPS["«nodo» VPS Debian — huerto.mjvirtual.cl"]
    direction TB
    NGX["«servicio» nginx + certbot<br/>:443 / :80 público"]

    subgraph DOCKER["«entorno de ejecución» Docker Compose (central/)"]
      direction TB
      CW["«contenedor» web<br/>gunicorn + Flask<br/>127.0.0.1:18020"]
      CP["«contenedor» procesador<br/>Python"]
      CM["«contenedor» mosquitto<br/>eclipse-mosquitto:2<br/>127.0.0.1:11883"]
      CD["«contenedor» mariadb<br/>mariadb:11.4<br/>127.0.0.1:13306"]
      VM[("«volumen»<br/>datos_mosquitto")]
      VD[("«volumen»<br/>datos_mariadb")]
      V3[("hardware/3d<br/>montado solo lectura")]
      CM --- VM
      CD --- VD
      CW --- V3
    end

    NGX -- "HTTP proxy<br/>127.0.0.1:18020" --> CW
    CW -- "MQTT 1883<br/>(red interna)" --> CM
    CP -- "MQTT 1883<br/>(red interna)" --> CM
    CW -- "SQL 3306<br/>(red interna)" --> CD
    CP -- "SQL 3306<br/>(red interna)" --> CD
  end

  WIFI -- "HTTPS 443<br/>POST /api/lecturas" --> NGX
  PC(["«dispositivo» Navegador<br/>PC, celular o kiosco"]) -- "HTTPS 443<br/>páginas + SSE" --> NGX
  CW -- "HTTPS" --> OM(["Open-Meteo"])
  CP -- "HTTPS" --> OM
  CW -- "SMTP" --> SM(["Servidor de correo"])
```

| Nodo | Artefactos | Puertos |
| --- | --- | --- |
| ESP32 (Cama A) | `firmware/nodo` compilado con su `config.h` (no se sube) | Sale por WiFi, HTTPS 443 |
| VPS Debian | nginx (`central/despliegue/nginx-huerto.mjvirtual.cl.conf`), certificados de certbot | 80 y 443 abiertos a internet |
| Docker Compose | Imágenes `web` y `procesador` (construidas del repo), `eclipse-mosquitto:2`, `mariadb:11.4`, `central/.env` | 18020, 11883 y 13306 solo en `127.0.0.1` |

**Variantes del mismo despliegue** (ver [ARQUITECTURA.md §8](ARQUITECTURA.md#8-despliegue)):

- **Desarrollo (PC Windows):** el mismo `docker-compose.yml` sin nginx; la web en `0.0.0.0:8080` y un
  contenedor extra `mariadb_test` (perfil `test`, en memoria, puerto 3307) para `pytest`.
- **Previsto en el colegio (Raspberry Pi):** las mismas imágenes multi-arquitectura en la red local;
  los ESP32 llegan directo a la web en `:8080` y la pantalla del huerto abre `/tablero?kiosco=1`.
