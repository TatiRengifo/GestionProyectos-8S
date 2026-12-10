# 01. Manual de Arquitectura del Sistema (`PI2-GP-2026-8S`)

> **Navegación:** [Índice `docs/`](./README.md) · **01. Arquitectura** · [02. Instalación y Ejecución](./02_Guia_de_Instalacion_y_Ejecucion.md) · [03. Manual de Usuario](./03_Manual_de_Usuario.md) · [Contratos JSON (`../contracts/schemas.md`)](../contracts/schemas.md)

---

## 1. Visión Arquitectónica General

El **Sistema IoT Inteligente para el Monitoreo y Mantenimiento Predictivo de Motores Eléctricos** implementa una arquitectura ciberfísica desacoplada en **cinco capas cooperativas**, diseñada bajo los atributos de calidad **ISO/IEC 25010** definidos en [`06_Plan_de_Calidad.md`](../DOCUMENTOS_GESTION_PROYECTOS/06_Plan_de_Calidad.md) y gobernada por la restricción presupuestal **M09** (uso exclusivo de tecnologías abiertas y libres).

### Principios Rectores de Diseño
1. **Autonomía en el Borde (*Edge-First Safety*, `HU-02`, `HU-08`, `R06`):** El nodo `ESP32` evalúa los umbrales de advertencia/críticos en un lazo determinista de `50 ms` (`< 2 s`) accionando LEDs, buzzer y relé optoacoplado sin depender de Wi-Fi, y persiste hasta `60 min` (`3.600` tramas en `LittleFS`) ante cortes de red.
2. **Transporte Dual Resiliente (`MQTT + HTTP Fallback`):** Soporta mensajería pub/sub vía **Eclipse Mosquitto (`:1883`)** y degradación transparente a peticiones `HTTP REST` directas hacia el Backend (`:8000`) cuando se ejecuta de forma nativa sin broker MQTT.
3. **Contrato Único de Integración (`R05`):** Todos los subsistemas obedecen estrictamente los nombres de campos, unidades del SI, códigos de estado HTTP y rangos físicos documentados en [`contracts/schemas.md`](../contracts/schemas.md).
4. **Idempotencia y Anti-Spam (`R07`, `R14`):** La base de datos impone `UNIQUE(motor_id, timestamp_iso)` para absorber reenvíos de lotes offline con `0 %` de duplicidad, mientras que el motor de alertas aplica enfriamiento configurable (*cooldown* de `300 s`) con auditoría explícita de eventos enviados vs. suprimidos.

---

## 2. Diagrama de Componentes y Topología de Red

```mermaid
flowchart TB
    subgraph EDGE["Capa 1 · Borde Ciberfísico (Planta / Banco)"]
        SENS["4 Sensores Físicos<br/>DS18B20 (°C) · MPU6050 (g, mm/s)<br/>ACS712-20A (A) · FC-03 (RPM)"]
        ACT["Actuadores Locales (< 2 s)<br/>LEDs Verde/Amarillo/Rojo<br/>Buzzer NPN · Relé PC817"]
        ESP["Nodo Firmware C++<br/>ESP32 DOIT DevKit V1<br/>+ Búfer Circular LittleFS (3600 tramas)"]
        SIM["Gemelo Digital Interactivo<br/>simulator/ (FastAPI :8002)<br/>5 Modos + Fallos Red/Energía"]
        SENS --> ESP --> ACT
    end

    subgraph BROKER["Capa 2 · Mensajería IoT"]
        MOSQ["Eclipse Mosquitto 2.x<br/>Puerto TCP :1883<br/>QoS 1 + Retained Config"]
    end

    subgraph CORE["Capa 3 · Backend e Inteligencia Artificial"]
        BE["Backend Core IoT<br/>backend/ (FastAPI :8000)<br/>Validación · Watchdog 5 s · Alertas · CSV"]
        DB[("SQLite WAL / PostgreSQL<br/>telemetry_records<br/>motor_thresholds<br/>notifications_log")]
        AI["Microservicio de IA<br/>ai-service/ (FastAPI :8001)<br/>RandomForest (Acc 94,49% · < 25 ms)"]
        OUTBOX["SMTP / Bandeja Local JSONL<br/>notifications_outbox.jsonl<br/>Ventana Anti-Spam (300 s)"]
    end

    subgraph UI["Capa 4 · Presentación Industrial"]
        WEB["Dashboard Web Responsivo<br/>frontend/ (React 18 + TS + Vite :5173)<br/>4 Pestañas + Consola Banco ESP32"]
    end

    ESP -- "MQTT :1883 / HTTP :8000" --> MOSQ & BE
    SIM -- "MQTT :1883 / HTTP :8000" --> MOSQ & BE
    MOSQ <--> BE
    BE <--> AI
    BE <--> DB
    BE --> OUTBOX
    BE -- "WebSocket /ws/telemetry (< 2 s)" --> WEB
    WEB -- "REST API (:8000) / Control (:8002)" --> BE & SIM
```

---

## 3. Mapa de Servicios y Puertos

| Servicio | Directorio | Tecnología Base | Puerto | Rol y Responsabilidad |
| :--- | :--- | :--- | :---: | :--- |
| **Mosquitto Broker** | [`mosquitto/`](../mosquitto/mosquitto.conf) | Eclipse Mosquitto `2.x` | `1883` | Broker MQTT ligero para telemetría continua, lotes offline y retención de umbrales (`retain=true`). |
| **Backend Core** | [`backend/`](../backend/app/main.py) | Python + FastAPI + SQLAlchemy + `paho-mqtt` | `8000` | Ingesta validada, persistencia idempotente, cliente hacia IA, difusión WebSocket, watchdog `5 s`, alertas anti-spam y exportación CSV. |
| **AI Service** | [`ai-service/`](../ai-service/app/main.py) | Python + FastAPI + `scikit-learn` (`SEED=42`) | `8001` | Inferencia multiclase en `< 300 ms` (`~16 ms` P95), probabilidades por las 5 clases, cálculo de *Health Score* (`0–100 %`) y RUL estimado. |
| **Simulator (Twin)** | [`simulator/`](../simulator/app.py) | Python + FastAPI + `httpx` + `paho-mqtt` | `8002` | Gemelo digital del `ESP32` (`motor-01`) con síntesis electromecánica de 5 regímenes, búfer `LittleFS` en disco e inyección de fallos para QA y Hito 5. |
| **Frontend Dashboard** | [`frontend/`](../frontend/src/App.tsx) | React `18` + TypeScript + Tailwind + Recharts | `5173` | Interfaz operativa de monitoreo en tiempo real, velocímetro/curva de salud de 7 días, historial filtrable + CSV, configuración de umbrales y consola de pruebas. |
| **Firmware Borde** | [`firmware/`](../firmware/platformio.ini) | C++17 / Arduino Framework (`PlatformIO`) | Serial `115200` | Adquisición física no bloqueante en `ESP32 DevKit V1`, filtrado digital, alarma local autónoma `50 ms` y cola persistente en flash `LittleFS`. |

---

## 4. Flujos de Datos Extremo a Extremo (Diagramas de Secuencia)

### 4.1 Flujo Nominal de Telemetría, Inferencia IA y Alertas (`< 2,0 s`, `MQ-01`)

```mermaid
sequenceDiagram
    autonumber
    participant Node as ESP32 / Simulator (:8002)
    participant BE as Backend Core (:8000)
    participant AI as AI Service (:8001)
    participant DB as SQLite WAL / PostgreSQL
    participant WS as Dashboard React (:5173)

    Node->>Node: Muestreo 4 variables + Alarma local (50 ms)
    Node->>BE: POST /api/v1/telemetry (o MQTT motors/motor-01/telemetry)
    BE->>BE: Validar esquema JSON, límites físicos y ausencia de NaN/Inf
    alt Trama Corrupta (CP-04)
        BE-->>Node: HTTP 422 + incrementa rejected_corrupt_frames
    else Trama Válida
        BE->>AI: POST /api/v1/predict (vector enriquecido + ventana reciente)
        AI-->>BE: 200 OK (predicted_class, confidence %, health_score, RUL)
        BE->>DB: INSERT idempotente UNIQUE(motor_id, timestamp_iso)
        BE->>BE: Evaluar umbrales + motor notificaciones anti-spam (cooldown 300s)
        BE-->>WS: WS broadcast telemetry_update (+ alert_created si aplica)
        BE-->>Node: 200 OK (status: "accepted")
    end
```

### 4.2 Flujo de Corte Wi-Fi, Búfer Circular `LittleFS` y Resincronización (`CP-05`, `HU-08`)

```mermaid
sequenceDiagram
    autonumber
    participant Node as ESP32 / Simulator (:8002)
    participant Flash as Cola Circular LittleFS (3600 slots)
    participant BE as Backend Core (:8000)
    participant DB as SQLite WAL / PostgreSQL

    Note over Node,BE: Se interrumpe la red Wi-Fi ( >= 30 min )
    loop Cada 1.0 s durante desconexión
        Node->>Node: Evalúa alarma física local autónoma (< 2 s, LED/Buzzer/Relé)
        Node->>Flash: push(sequence_id, timestamp_iso, sensors, local_status)
    end
    Note over Node,BE: Reconexión Wi-Fi detectada
    Node->>Flash: peekChronologicalBatch(50..200 tramas, orden tail -> head)
    Node->>BE: POST /api/v1/telemetry/batch (is_buffered: true)
    BE->>BE: Ordena por timestamp_iso ascendente
    BE->>DB: Inserción por lote ignorando duplicados previos (R07)
    BE-->>Node: 200 OK {inserted, duplicates_ignored}
    Node->>Flash: popBatch() -> buffered_frames_count = 0
```

### 4.3 Propagación Dinámica de Umbrales (`< 5,0 s`, `CP-09`, `MQ-07`)

1. El usuario edita los umbrales de advertencia y crítico en la pestaña **Umbrales y Notificaciones** (`frontend`).
2. La interfaz valida en cliente `min_allowed <= warning < critical <= max_allowed` y envía `PUT /api/v1/thresholds` al `backend`.
3. `backend` revalida la regla metrológica en servidor (rechazando con `HTTP 422` en español si es inválida), incrementa `version` en `motor_thresholds`, publica en MQTT `motors/motor-01/config/thresholds` con `retain=true`, empuja por HTTP `POST /control/thresholds` hacia el simulador (`< 100 ms`) y emite `thresholds_updated` por WebSocket.
4. El nodo `ESP32` recibe el mensaje retenido por MQTT (o mediante su sondeo HTTP de respaldo cada `2,5 s`), persiste la nueva versión en `NVS Preferences` y actualiza su máquina de alertas locales sin reiniciar el microcontrolador.

---

## 5. Modelo Relacional de Base de Datos (`backend/app/models.py`)

El motor SQLAlchemy utiliza **SQLite en modo `WAL` (*Write-Ahead Logging*)** por defecto para lecturas y escrituras concurrentes sin bloqueos, siendo 100 % compatible con **PostgreSQL** mediante la variable `DATABASE_URL`.

```mermaid
erDiagram
    MOTOR_THRESHOLDS {
        string motor_id PK "Ej. motor-01"
        int version "Versión incremental sincronizada"
        string updated_at "Estampa UTC ISO 8601"
        text thresholds_json "Pares warning/critical de las 4 variables"
        string recipient_email "Destinatario alertas remotas"
        int cooldown_seconds "Ventana anti-spam (defecto 300 s)"
        boolean smtp_enabled "Habilita envío SMTP además de outbox local"
        float operating_hours_base "Horas acumuladas base (184.5 h)"
    }

    TELEMETRY_RECORDS {
        int id PK "Autoincremental"
        string motor_id "UK1 junto con timestamp_iso"
        string timestamp_iso "UK1 ISO 8601 UTC exacto"
        float timestamp_epoch "Índice numérico para rangos rápidos"
        string date_day "YYYY-MM-DD para agregación de 7 días"
        int sequence_id "Consecutivo del nodo"
        boolean is_buffered "True si provino de resincronización LittleFS"
        float temperature_c "Temperatura (°C)"
        float vibration_mms "Vibración RMS (mm/s)"
        float vibration_g "Aceleración RMS (g)"
        float vibration_crest_factor "Factor de cresta adimensional"
        float vibration_kurtosis "Curtosis espectral/temporal"
        float current_a "Corriente True-RMS (A)"
        float rpm "Velocidad rotacional (RPM)"
        string alert_level "normal | warning | critical"
        string predicted_class "normal | desbalance | sobrecalentamiento | sobrecarga | desgaste_rodamiento"
        float confidence_pct "Confianza del clasificador (0-100%)"
        float health_score_pct "Índice de salud (0-100%)"
        string health_band "verde | amarillo | rojo"
        int rul_hours_estimate "Vida útil remanente estimada (h)"
    }

    NOTIFICATIONS_LOG {
        int id PK "Autoincremental"
        string motor_id "Identificador del motor"
        string status "sent_smtp | logged_local_outbox | suppressed_cooldown"
        string trigger_source "threshold | ai_prediction"
        string anomaly_key "Clave de deduplicación anti-spam"
        string variable_or_fault "Descripción legible en español"
        string measured_value "Valor registrado con unidad"
        string severity "warning | critical"
        string recipient "Correo destinatario"
        int cooldown_seconds "Ventana aplicada"
        string created_at "Estampa UTC ISO 8601"
        float dispatch_latency_ms "Latencia de despacho medida"
    }

    MOTOR_THRESHOLDS ||--o{ TELEMETRY_RECORDS : "gobierna evaluación de"
    MOTOR_THRESHOLDS ||--o{ NOTIFICATIONS_LOG : "configura enfriamiento de"
```

---

## 6. Catálogo de Tópicos MQTT y Resumen de Contratos REST

### 6.1 Tópicos MQTT (`mosquitto:1883`)

| Tópico | Productor → Consumidor | QoS | `Retain` | Propósito |
| :--- | :--- | :---: | :---: | :--- |
| `motors/{motor_id}/telemetry` | `ESP32 / Simulator → Backend` | `1` | `false` | Publicación continua de tramas a `1 Hz`. |
| `motors/{motor_id}/telemetry/batch` | `ESP32 / Simulator → Backend` | `1` | `false` | Volcado por lotes del búfer `LittleFS` tras reconectar Wi-Fi. |
| `motors/{motor_id}/config/thresholds` | `Backend → ESP32 / Simulator` | `1` | **`true`** | Sincronización inmediata de umbrales vigentes en `< 5 s`. |
| `motors/{motor_id}/status` | `ESP32 / Simulator → Backend` | `1` | `true` | Estado de presencia (`online` / *Last Will* `offline`). |

### 6.2 Endpoints Principales por Microservicio

- **Backend Core (`http://localhost:8000`):**
  - `GET /health` — Estado de BD, alcance del `ai-service`, estado MQTT y contador `rejected_corrupt_frames`.
  - `POST /api/v1/telemetry` y `POST /api/v1/telemetry/batch` — Ingesta individual y por lotes idempotente.
  - `GET /api/v1/live` y `GET /api/v1/motors/{motor_id}/live` — Snapshot vigente con cálculo automático de `Desconectado / Dato no disponible` tras `> 5,0 s` sin datos (`CP-07`).
  - `WS /ws/telemetry` — Difusión en vivo de eventos `telemetry_update`, `node_status`, `thresholds_updated` y `alert_created`.
  - `GET /api/v1/thresholds` y `PUT /api/v1/thresholds` — Lectura y actualización validada de umbrales y correo/cooldown.
  - `GET /api/v1/history` y `GET /api/v1/history/export.csv` — Consulta paginada con filtros combinados y exportación CSV UTF-8 con cabeceras ISO.
  - `GET /api/v1/health-score/history?days=7` — Estado actual de salud, RUL, horas de operación y curva histórica de 7 días.
  - `GET /api/v1/notifications` — Bitácora auditada de alertas despachadas y suprimidas por ventana anti-spam.
- **AI Service (`http://localhost:8001`):**
  - `GET /health`, `GET /api/v1/model/metrics` y `POST /api/v1/predict` (`RandomForestClassifier` sobre 18 características de dominio electromecánico y vibracional: factor de cresta, curtosis, deslizamiento RPM, elevación térmica por amperio y proxy de carga).
- **Simulator (`http://localhost:8002`):**
  - `GET /health`, `GET /status` y `POST /control/{mode,wifi,power,inject-corrupt,simulate-offline-burst,thresholds}`.

---

## 7. Arquitectura de Hardware y Seguridad Eléctrica en el Nodo `ESP32`

El detalle constructivo completo se encuentra en [`firmware/PINOUT_AND_SAFETY.md`](../firmware/PINOUT_AND_SAFETY.md):
- **Asignación libre de conflictos (`R01`):** Se excluyen todos los pines de *boot-strapping* (`GPIO 0, 2, 5, 12, 15`), la flash SPI interna (`GPIO 6–11`) y el periférico `ADC2` (bloqueado por el driver Wi-Fi). El sensor de corriente `ACS712-20A` (`5 V`) ingresa exclusivamente a `ADC1_CH6` (`GPIO 34`) mediante un divisor resistivo de precisión `1 %` (`R1 = 10 kΩ`, `R2 = 20 kΩ`, ganancia `2/3`) con capacitor antialiasing `C_f = 100 nF` ($f_c \approx 238,7\text{ Hz}$).
- **Aislamiento de potencia (`R13`):** El relé de corte rápido utiliza optoacoplador `PC817` en `GPIO 16` (libre de pulsos espurios durante el bootloader ROM) y el buzzer de `5 V` conmuta mediante transistor NPN `2N2222` en `GPIO 32`.
