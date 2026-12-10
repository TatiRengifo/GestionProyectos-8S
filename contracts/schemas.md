# Contratos de Arquitectura, Esquemas JSON y Puertos (`PI2-GP-2026-8S`)

> **Propósito (Mitigación `R05`):** Este documento es la **fuente de verdad contractual** para todos los subsistemas del proyecto (`firmware/`, `simulator/`, `ai-service/`, `backend/`, `frontend/` y `tests/`). Ningún módulo puede alterar nombres de campos, unidades, códigos HTTP, tópicos MQTT ni puertos sin actualizar este contrato.

---

## 1. Mapa de Servicios, Puertos y Variables de Entorno

| Servicio | Directorio | Puerto por Defecto | URL Local | Rol Principal |
| :--- | :--- | :---: | :--- | :--- |
| **Mosquitto MQTT** | `mosquitto/` | `1883` | `mqtt://localhost:1883` | Broker MQTT ligero (opcional en ejecución nativa sin Docker; el sistema soporta HTTP directo). |
| **Backend Core** | `backend/` | `8000` | `http://localhost:8000` | Ingesta dual (MQTT + HTTP), BD SQLite/PostgreSQL, cliente IA, WebSockets, umbrales, alertas SMTP/local y CSV. |
| **AI Service** | `ai-service/` | `8001` | `http://localhost:8001` | Pipeline ML (`>= 88 %` acc, `F1 >= 0,85`) y API REST de inferencia (`< 300 ms`) + Health Score / RUL. |
| **Simulator (Digital Twin)** | `simulator/` | `8002` | `http://localhost:8002` | Gemelo digital del nodo `ESP32` con API de control en vivo, 5 modos operativos, búfer offline y tramas corruptas. |
| **Frontend Dashboard** | `frontend/` | `5173` | `http://localhost:5173` | Dashboard industrial React + TypeScript + Tailwind + Recharts + Consola de Banco de Pruebas. |

### Variables de Entorno Estándar
- **Backend (`backend/`):**
  - `BACKEND_HOST=0.0.0.0`, `BACKEND_PORT=8000`
  - `DATABASE_URL=sqlite:///./data/iot_motors.db` (compatible con `postgresql://...`)
  - `AI_SERVICE_URL=http://localhost:8001`
  - `SIMULATOR_URL=http://localhost:8002`
  - `MQTT_ENABLED=true` (degrada limpiamente sin error si el broker `1883` no está activo), `MQTT_HOST=localhost`, `MQTT_PORT=1883`
  - `NODE_TIMEOUT_SECONDS=5.0`
  - `SMTP_HOST=""`, `SMTP_PORT=587`, `SMTP_USER=""`, `SMTP_PASSWORD=""`, `SMTP_FROM="alertas@iot-motores.local"`, `ALERT_DEFAULT_RECIPIENT="mantenimiento@planta.local"`
- **AI Service (`ai-service/`):**
  - `AI_HOST=0.0.0.0`, `AI_PORT=8001`
  - `MODEL_PATH=./artifacts/motor_fault_model.joblib`
- **Simulator (`simulator/`):**
  - `SIMULATOR_HOST=0.0.0.0`, `SIMULATOR_PORT=8002`
  - `BACKEND_URL=http://localhost:8000`
  - `MQTT_HOST=localhost`, `MQTT_PORT=1883`
  - `MOTOR_ID=motor-01`, `PUBLISH_INTERVAL_SEC=1.0`
- **Frontend (`frontend/`):**
  - `VITE_API_URL=http://localhost:8000`
  - `VITE_WS_URL=ws://localhost:8000/ws/telemetry`
  - `VITE_SIMULATOR_URL=http://localhost:8002`

---

## 2. Estructura de Directorios del Repositorio

```text
GestionProyectos-8S/
├── DOCUMENTOS_GESTION_PROYECTOS/   # Suite metodológica PMI 01..07 (INMUTABLE - NO MODIFICAR)
├── contracts/
│   └── schemas.md                  # Este contrato maestro de integración
├── firmware/                       # Código C++ PlatformIO para ESP32 DevKit V1 + esquema de pines
├── simulator/                      # Gemelo Digital interactivo en Python + API de control (puerto 8002)
├── ai-service/                     # Dataset determinista, entrenamiento ML, artefactos y FastAPI (puerto 8001)
├── backend/                        # FastAPI IoT, SQLite/PostgreSQL, MQTT, WebSockets, alertas y CSV (puerto 8000)
├── frontend/                       # Dashboard React + TS + Vite + Tailwind + Recharts (puerto 5173)
├── mosquitto/                      # Configuración de Eclipse Mosquitto para Docker
├── tests/                          # Suite integral E2E mapeada a CP-01..CP-12 y MQ-01..MQ-09
├── docs/                           # Paquete 6.2: Manual de Arquitectura, Instalación y Usuario
├── docker-compose.yml              # Orquestación completa de contenedores
├── start_dev.ps1                   # Arranque nativo rápido en Windows PowerShell (sin exigir Docker)
├── start_dev.sh                    # Arranque nativo rápido en Linux/macOS
└── README.md                       # Portada ejecutiva PMI + guía rápida de la plataforma
```

---

## 3. Catálogo de Clases de Operación / Falla y Rangos Físicos

### 3.1 Las 5 Clases Oficiales (`HU-04`)

| `class_id` | `label` (UI en español claro) | `severity` | Perfil Físico Característico (`motor-01` nominal ~`1750 RPM`, `45 °C`, `2,8 A`, `1,4 mm/s`) | Acción Técnica Sugerida (`recommendation`) |
| :--- | :--- | :---: | :--- | :--- |
| `normal` | `Operación Normal` | `normal` | Temp `38–52 °C`, Vib RMS `0,8–2,2 mm/s` (`0,08–0,25 g`), Factor cresta `1,4–1,8`, Curtosis `2,7–3,3`, Corriente `2,0–3,8 A`, `1720–1780 RPM`. | `Mantener rutina estándar de inspección preventiva; parámetros dentro de banda nominal.` |
| `desbalance` | `Desbalance Mecánico` | `warning` / `critical` | Vib RMS elevada `4,8–9,5 mm/s` (`0,55–1,25 g`) predominante en ejes radiales X/Y (1× RPM), Factor cresta moderado `1,5–2,2`, Curtosis `2,5–3,4`, Temp `44–58 °C`, Corriente `3,0–4,6 A`, `1680–1750 RPM`. | `Verificar fijación de base, balanceo dinámico del rotor, estado del acople y alineación de eje.` |
| `sobrecalentamiento` | `Sobrecalentamiento Térmico` | `critical` | Temp elevada `68–84 °C`, Vib RMS `1,5–3,6 mm/s` (`0,15–0,40 g`), Corriente moderada `3,2–5,2 A`, `1660–1745 RPM`. | `Inspeccionar ventilación forzada, limpieza de aletas disipadoras, temperatura ambiente y aislamiento de devanados.` |
| `sobrecarga` | `Sobrecarga Eléctrica / Mecánica` | `critical` | Corriente alta `6,2–9,6 A` + caída de velocidad por deslizamiento `1380–1610 RPM`, Temp en ascenso `56–72 °C`, Vib RMS `2,8–5,2 mm/s` (`0,30–0,60 g`). | `Reducir carga mecánica acoplada, revisar atascos en transmisión y verificar consumo frente a corriente nominal.` |
| `desgaste_rodamiento` | `Desgaste de Rodamiento` | `warning` / `critical` | Impactos impulsivos de alta frecuencia: Vib RMS `3,8–8,2 mm/s` (`0,45–1,15 g`), Pico alto `1,8–3,6 g`, **Factor de cresta alto `2,8–4,8`**, **Curtosis alta `4,5–9,0`**, eje Z/axial elevado, Temp `52–67 °C`, Corriente `3,1–4,8 A`, `1670–1740 RPM`. | `Programar lubricación o reemplazo de rodamientos e inspeccionar holgura radial/axial y sellos.` |

### 3.2 Rangos Metrológicos y Umbrales por Defecto (`06_Plan_de_Calidad.md` / `HU-05`)

Regla obligatoria para toda actualización de umbrales (`CP-09`):
1. `min_allowed <= warning < critical <= max_allowed`
2. Ningún valor puede ser `NaN`, nulo o fuera del rango físico permitido.

| Variable | Clave JSON | Unidad | Rango Físico Permitido (`min` .. `max`) | Tolerancia Sensor | `warning` por defecto | `critical` por defecto |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| Temperatura | `temperature_c` | `°C` | `20.0` .. `85.0` | `±1,0 °C` | `60.0` | `72.0` |
| Vibración RMS | `vibration_mms` | `mm/s` | `0.1` .. `25.0` | `±8 %` (`0–±4 g`) | `4.5` | `7.1` |
| Corriente RMS | `current_a` | `A` | `0.2` .. `10.0` | `±5 %` | `5.5` | `7.5` |
| Velocidad | `rpm` | `RPM` | `300.0` .. `3600.0` | `±2 %` | `1950.0` | `2200.0` |

> **Nota sobre RPM baja por sobrecarga:** Adicionalmente, el firmware/simulador puede evaluar caída severa de RPM bajo carga (`< 1450 RPM` cuando el motor está energizado `current_a > 1.0 A`), pero el objeto de configuración de umbrales expone de manera uniforme `{ "warning": float, "critical": float }` con la regla estricta `warning < critical` para las 4 variables (`temperature_c`, `vibration_mms`, `current_a`, `rpm`).

---

## 4. Tópicos MQTT (`mosquitto:1883` / `local_mqtt_broker.py`)

### 4.1 Tópicos Oficiales por Sensor Físico Real (`Fase 3 — WeMos D1 R32 ESP32`)

> **Regla de Separación (`Sección 1`):** El nodo `ESP32` (`WeMos D1 R32`) adquiere y publica exclusivamente las mediciones crudas por sensor. El `backend` suscrito a `motores/+/#` valida esquemas, filtra duplicados, remueve la gravedad estática `1g`, ejecuta FFT sobre bloques, almacena en BD, consulta al `ai-service` de 3 sensores y difunde por WebSocket.

| Tópico | Dirección | QoS / Retained | Payload Crudo Oficial |
| :--- | :--- | :---: | :--- |
| `motores/{motor_id}/temperatura` | `ESP32 -> Backend` | QoS 1, `retain=false` | `{"sensor": "DS18B20", "temperatura": 28.5, "unidad": "C"}` |
| `motores/{motor_id}/vibracion` | `ESP32 -> Backend` | QoS 1, `retain=false` | `{"sensor": "ADXL345", "x": 0.015, "y": -0.020, "z": 0.998, "unidad": "g"}` |
| `motores/{motor_id}/vibracion/bloque` | `ESP32 -> Backend` | QoS 1, `retain=false` | `{"sensor": "ADXL345", "unidad": "g", "fs_hz": 200.0, "muestras": [{"t_ms": 0, "x": ..., "y": ..., "z": ...}]}` |
| `motores/{motor_id}/rpm` | `ESP32 -> Backend` | QoS 1, `retain=false` | `{"sensor": "HALL", "rpm": 1750, "pulsos": 29, "unidad": "RPM"}` |
| `motores/{motor_id}/config/muestreo` | `Backend -> ESP32` | QoS 1, **`retain=true`** | `{"motor_id": "motor_01", "fs_hz": 200.0, "block_size": 64}` |

- **Resolución transparente de ID:** El backend normaliza `motor_01` y `motor-01` al mismo activo primario.
- **Prioridad de datos reales:** Por defecto `AUTO_SEED_ON_STARTUP=false` y `SIMULATOR_AUTO_PUBLISH=false`. Cuando ingresan mensajes en `motores/{motor_id}/#`, `real_data_active = true`, `current_a = null` (*no se inventa corriente*) y se ignoran tramas simuladas.
- **Remoción de gravedad estática (`1g`) y FFT:** En `ADXL345`, lecturas estáticas como `(0.015, -0.020, 0.998) g` preservan `vib_x_g`, `vib_y_g`, `vib_z_g` crudos mientras la ventana deslizante (`128` muestras) resta la media DC por eje produciendo `vibration_g = 0.0 g` dinámicos (sin falsas alarmas); en bloques `>= 16` muestras calcula `vibration_std_g` ($\sigma$) y `vibration_dominant_freq_hz` vía FFT con ventana de Hann.

### 4.2 Tópicos Consolidados Compatibles (`Fase 2 / Gemelo Digital`)

| Tópico | Dirección | QoS / Retained | Descripción |
| :--- | :--- | :---: | :--- |
| `motors/{motor_id}/telemetry` | `ESP32 / Simulator -> Backend` | QoS 1, `retain=false` | Flujo consolidado compatible (`<= 1 s`). |
| `motors/{motor_id}/telemetry/batch` | `ESP32 / Simulator -> Backend` | QoS 1, `retain=false` | Lote cronológico de resincronización offline (`HU-08`). |
| `motors/{motor_id}/config/thresholds` | `Backend -> ESP32 / Simulator` | QoS 1, **`retain=true`** | Configuración vigente de umbrales para aplicación en `< 5 s` (`HU-05`). |
| `motors/{motor_id}/status` | `ESP32 / Simulator -> Backend` | QoS 1, `retain=true` | Heartbeat / Last Will (`online` / `offline`). |

---

## 5. Contratos JSON por Servicio

### 5.1 Trama de Telemetría (`ESP32` / `Simulator` -> `Backend`)
- **MQTT:** tópico `motors/{motor_id}/telemetry`
- **HTTP POST:** `POST http://localhost:8000/api/v1/telemetry`
- **HTTP POST Lote Offline:** `POST http://localhost:8000/api/v1/telemetry/batch` con cuerpo `{ "motor_id": "motor-01", "frames": [ ... ] }`

```json
{
  "schema_version": "1.0",
  "sequence_id": 1042,
  "motor_id": "motor-01",
  "timestamp": "2026-12-05T13:15:02.120Z",
  "is_buffered": false,
  "operating_mode": "normal",
  "sensors": {
    "temperature_c": 45.2,
    "vibration_mms": 1.45,
    "vibration_g": 0.16,
    "vibration_peak_g": 0.26,
    "vibration_crest_factor": 1.62,
    "vibration_kurtosis": 2.98,
    "vib_x_g": 0.10,
    "vib_y_g": 0.11,
    "vib_z_g": 0.06,
    "current_a": 2.84,
    "rpm": 1752.0
  },
  "local_status": {
    "alert_level": "normal",
    "led_color": "verde",
    "buzzer_active": false,
    "relay_cutoff": false,
    "wifi_rssi_dbm": -58,
    "thresholds_version": 1
  }
}
```
- **Campos mínimos obligatorios para validación (`CP-04`, `R05`):** `motor_id` (str no vacío), `timestamp` (ISO 8601 válido), `sensors.temperature_c`, `sensors.vibration_mms`, `sensors.current_a`, `sensors.rpm` (todos numéricos finitos, sin `NaN`/`Infinity`, dentro de límites físicos amplios razonables: temp `-20..150`, vib `0..100`, corriente `0..50`, rpm `0..10000`). Si `vibration_g`, `vibration_peak_g`, `vibration_crest_factor`, `vibration_kurtosis`, `vib_x_g`, `vib_y_g`, `vib_z_g` se omiten en un cliente mínimo, se derivan limpiamente; si una trama es corrupta o inválida, `backend` responde `HTTP 422` (o descarta en MQTT registrando en contador/log `rejected_corrupt_frames`) **sin caer nunca**.
- **Idempotencia (`R07`, `CP-05`):** Restricción única `UNIQUE(motor_id, timestamp)`. Si llega un `(motor_id, timestamp)` ya almacenado durante un reenvío offline, el backend lo ignora de forma idempotente (`duplicate_ignored: true`) sin error `500` ni duplicación en BD.

---

### 5.2 Servicio de Inferencia IA (`ai-service` — Puerto `8001`)

#### `GET /health`
```json
{
  "status": "ok",
  "model_loaded": true,
  "model_name": "RandomForestClassifier",
  "test_accuracy": 0.935,
  "test_f1_macro": 0.934
}
```

#### `GET /api/v1/model/metrics`
Retorna el reporte completo de evaluación guardado durante el entrenamiento (`accuracy`, `f1_macro`, comparación `RandomForest` vs `GradientBoosting` vs `StaticThresholdBaseline`, tasa de falsas alarmas, matriz de confusión y métricas por las 5 clases).

#### `POST /api/v1/predict` (Latencia objetivo: `< 300 ms`, `MQ-06`)
**Request:**
```json
{
  "motor_id": "motor-01",
  "timestamp": "2026-12-05T13:15:02.120Z",
  "sensors": {
    "temperature_c": 45.2,
    "vibration_mms": 1.45,
    "vibration_g": 0.16,
    "vibration_peak_g": 0.26,
    "vibration_crest_factor": 1.62,
    "vibration_kurtosis": 2.98,
    "vib_x_g": 0.10,
    "vib_y_g": 0.11,
    "vib_z_g": 0.06,
    "current_a": 2.84,
    "rpm": 1752.0
  },
  "window": []
}
```
*(Nota: `window` es opcional — lista de lecturas recientes si se envía ventana temporal; el endpoint debe funcionar tanto con una lectura enriquecida como con ventana de lecturas).*

**Response `200 OK`:**
```json
{
  "motor_id": "motor-01",
  "timestamp": "2026-12-05T13:15:02.120Z",
  "status": "ok",
  "predicted_class": "normal",
  "predicted_label": "Operación Normal",
  "confidence": 96.4,
  "probabilities": {
    "normal": 96.4,
    "desbalance": 1.8,
    "sobrecalentamiento": 0.5,
    "sobrecarga": 0.6,
    "desgaste_rodamiento": 0.7
  },
  "health_score": 94.2,
  "health_Band": "verde",
  "health_status": "verde",
  "rul_hours_estimate": 720,
  "trend": "estable",
  "recommendation": "Mantener rutina estándar de inspección preventiva; parámetros dentro de banda nominal.",
  "inference_latency_ms": 8.4
}
```
*(Nota: incluir `health_status`: `"verde" | "amarillo" | "rojo"` según `80–100 %` -> `"verde"`, `50–79,99 %` -> `"amarillo"`, `< 50 %` -> `"rojo"`).*

**Response `422 Unprocessable Entity` (cuando falta cualquiera de las 3 modalidades requeridas `temperature_c`, vibración dinámica o `rpm`, o hay `NaN`/`null` — `HU-04`):**
```json
{
  "status": "insufficient_data",
  "diagnostic_status": "Datos insuficientes para diagnóstico",
  "detail": "Datos insuficientes para diagnóstico: ...",
  "is_anomaly": null,
  "predicted_class": null,
  "confidence": null,
  "probabilities": null,
  "health_score": null
}
```

**Regla Estricta de No Fabricación (`503 Service Unavailable` cuando `AI_AUTO_TRAIN=false` y no existe artefacto validado):**
- `current_a` es **opcional (`float | null = null`)**: cuando es `null`, ejecuta el pipeline primario validado de **3 sensores** (`model_mode: "3_sensors_mqtt"`, `IsolationForest` + `RandomForestClassifier`, `Accuracy = 97,16 %`, `F1-Macro = 0,9718`); cuando `rpm == 0` en reposo normal reporta `condition: "motor_detenido"` sin falsas fallas mecánicas.
- Si el modelo no está entrenado/validado, `GET /health` reporta `"model_loaded": false, "model_validated": false` y `POST /api/v1/predict` retorna `status: "model_not_ready"` con `predicted_class: null` y `probabilities: null` (cero probabilidades inventadas).

---

### 5.3 API REST y WebSockets del Backend (`backend` — Puerto `8000`)

1. **`GET /health`** -> `{ "status": "ok", "mqtt_connected": bool, "ai_service_reachable": bool, "ai_model_validated": bool, "real_data_active": bool, "db_status": "ok", "rejected_corrupt_frames": int, "mqtt_duplicates_ignored": int }`
1b. **`GET /api/v1/mqtt/status`** -> Estado del enlace Mosquitto (`host`, `port`, `connected`, `subscribed_topics`, `last_message_timestamp`, conteos por tópico `motores/motor_01/*`, `duplicates_ignored`, `invalid_json_count`, `real_data_active`).
1c. **`GET /api/v1/mqtt/sampling-config`** y **`PUT /api/v1/mqtt/sampling-config`** -> Consulta o publica configuración retenida `{"motor_id": "motor_01", "fs_hz": 200.0, "block_size": 64}` en `motores/{motor_id}/config/muestreo` para análisis espectral FFT.
1d. **`GET /api/v1/events?motor_id=motor_01&limit=100`** -> Bitácora persistida en `motor_events` de paradas (`parada_motor` `0 RPM`), arranques, rampas térmicas rápidas (`> 4 °C/min`), excesos de umbral, anomalías IA y desconexiones/reconexiones de la ESP32.
2. **`POST /api/v1/telemetry`** -> Recibe una trama `5.1`, valida esquema, guarda idempotentemente en BD, invoca `ai-service` (si `is_buffered=false` o para clasificar evento), evalúa umbrales + alertas remotas con anti-spam, actualiza estado en memoria y difunde por WebSocket `/ws/telemetry`. Retorna `{ "status": "accepted", "duplicate_ignored": bool, "telemetry_id": int | null, "prediction": { ... }, "alerts_triggered": [ ... ] }`.
3. **`POST /api/v1/telemetry/batch`** -> Recibe `{ "motor_id": "motor-01", "frames": [ ... ] }`, ordena cronológicamente por `timestamp`, inserta de forma idempotente sin duplicar `(motor_id, timestamp)` y retorna `{ "status": "ok", "received": int, "inserted": int, "duplicates_ignored": int }`.
4. **`GET /api/v1/motors/{motor_id}/live`** (y default `motor-01` en `GET /api/v1/live`) -> Retorna el snapshot actual del motor incluyendo cálculo automático de desconexión si han pasado `> 5.0 s` desde la última trama recibida (`CP-07`):
   ```json
   {
     "motor_id": "motor-01",
     "connection_status": "online",
     "motor_state": "encendido",
     "data_available": true,
     "seconds_since_last_frame": 0.8,
     "status_message": "En línea — Operación monitoreada",
     "latest_telemetry": { ... },
     "latest_prediction": { ... },
     "active_thresholds": { ... },
     "operating_hours_total": 184.5
   }
   ```
   - **Distinción Crítica `0 RPM` vs. Pérdida de Comunicación (`Sección 6`):**
     - Si `seconds_since_last_frame > 5.0` (o nunca hubo mensajes): `connection_status: "disconnected"`, `motor_state: "sin_comunicacion"`, `data_available: false`, `status_message: "Pérdida de comunicación con ESP32 (estado del motor desconocido)"` (**nunca** se reporta como `"apagado"`).
     - Si `connection_status == "online"` y `rpm == 0`: `motor_state: "detenido"`, `is_stopped: true`, `status_message: "Motor detenido (0 RPM · ESP32 en línea)"`.
     - Si `connection_status == "online"` y `rpm > 0`: `motor_state: "encendido"`, `is_stopped: false`, `status_message: "Motor en operación (ESP32 en línea)"`.
   - Si faltan lecturas de alguno de los 3 sensores (`DS18B20`, `ADXL345`, `HALL`) o el modelo IA no está validado: `latest_prediction` retorna `status: "unavailable"`, `predicted_class: null`, `probabilities: null` (sin inventar probabilidades).
5. **`WS /ws/telemetry`** -> Difunde mensajes JSON en tiempo real (`< 2 s`, `MQ-01`):
   - `type: "telemetry_update"` con el mismo objeto de snapshot en vivo (`motor_id`, `connection_status`, `motor_state`, `data_available`, `latest_telemetry`, `latest_prediction`, `active_thresholds`, `recent_alert`).
   - `type: "node_status"` emitido automáticamente por un background task cada `1 s` cuando un motor cruza el umbral de `5 s` sin reportar (`connection_status: "disconnected"`, `status_message: "Desconectado / Dato no disponible"`).
   - `type: "thresholds_updated"` cuando cambian los umbrales.
   - `type: "alert_created"` cuando se genera una alerta o notificación remota.
6. **`GET /api/v1/thresholds?motor_id=motor-01`** y **`PUT /api/v1/thresholds`** (`HU-05`, `CP-09`, `MQ-07`):
   - **Body / Response:**
     ```json
     {
       "motor_id": "motor-01",
       "version": 2,
       "updated_at": "2026-12-05T13:20:00Z",
       "thresholds": {
         "temperature_c": { "warning": 60.0, "critical": 72.0 },
         "vibration_mms": { "warning": 4.5, "critical": 7.1 },
         "current_a": { "warning": 5.5, "critical": 7.5 },
         "rpm": { "warning": 1950.0, "critical": 2200.0 }
       },
       "notification_config": {
         "recipient_email": "mantenimiento@planta.local",
         "cooldown_seconds": 300,
         "smtp_enabled": true
       }
     }
     ```
   - Valida rangos físicos (`3.2`) y `critical > warning`; si falla, responde `HTTP 422` con mensaje explicativo claro en español. Si es válido, persiste en BD, incrementa `version`, publica en MQTT `motors/{motor_id}/config/thresholds` (`retain=true`) y notifica por HTTP `POST {SIMULATOR_URL}/control/thresholds` para propagación `< 1 s` (`< 5 s` requerido).
7. **`GET /api/v1/history`** (`HU-06`, `CP-08`):
   - Query params combinables: `motor_id=motor-01`, `start_date` (ISO), `end_date` (ISO), `variable` (`all | temperature_c | vibration_mms | current_a | rpm`), `event_type` (`all | normal | warning | critical | desbalance | sobrecalentamiento | sobrecarga | desgaste_rodamiento`), `page=1`, `page_size=50`.
   - Response: `{ "items": [...], "total": int, "page": int, "page_size": int, "empty_message": "Sin registros para los criterios seleccionados" | null }`.
8. **`GET /api/v1/history/export.csv`** (`HU-06`, `CP-08`):
   - Acepta exactamente los mismos filtros (`motor_id`, `start_date`, `end_date`, `variable`, `event_type`) y retorna `text/csv; charset=utf-8` con `Content-Disposition: attachment; filename="historial_motor-01.csv"` y cabeceras explícitas con unidades e ISO 8601:
     `timestamp_iso,motor_id,temperature_c,vibration_mms,vibration_g,current_a,rpm,alert_level,predicted_class,confidence_pct,health_score_pct,is_buffered`
9. **`GET /api/v1/health-score/history?motor_id=motor-01&days=7`** (`HU-07`, `CP-11`):
   - Retorna el estado actual de salud + serie de los últimos 7 días (puntos horarios/diarios poblados desde el primer arranque con el seed de 7 días + lecturas nuevas):
     ```json
     {
       "motor_id": "motor-01",
       "current_health_score": 92.5,
       "current_band": "verde",
       "operating_hours_total": 184.5,
       "rul_hours_estimate": 720,
       "recommendation": "...",
       "series_7d": [
         {
           "timestamp": "2026-11-29T00:00:00Z",
           "date_label": "29 Nov",
           "avg_health_score": 95.4,
           "min_health_score": 91.0,
           "band": "verde",
           "avg_temperature_c": 44.8,
           "avg_vibration_mms": 1.42,
           "avg_current_a": 2.79,
           "anomaly_count": 0
         }
       ]
     }
     ```
10. **`GET /api/v1/notifications?motor_id=motor-01&limit=50`** (`HU-03`, `CP-10`, `R14`):
    - Retorna la bitácora de notificaciones remotas tanto **enviadas** (`status: "sent_smtp" | "logged_local_outbox"`) como **suprimidas por ventana anti-spam** (`status: "suppressed_cooldown"`), con `motor_id`, `trigger_source`, `variable_or_fault`, `measured_value`, `severity`, `recipient`, `cooldown_seconds`, `created_at` y `dispatch_latency_ms`.
11. **Proxy opcional al Simulador (`/api/v1/simulator/status` y `POST /api/v1/simulator/control`)**:
    - Reenvía hacia `SIMULATOR_URL` (`http://localhost:8002`) para facilitar el uso desde el Dashboard desde un único origen si se desea.

---

### 5.4 API de Control del Simulador / Gemelo Digital (`simulator` — Puerto `8002`)

1. **`GET /status`**:
   ```json
   {
     "motor_id": "motor-01",
     "running": true,
     "node_powered": true,
     "wifi_connected": true,
     "operating_mode": "normal",
     "publish_interval_sec": 1.0,
     "sequence_id": 1042,
     "buffered_frames_count": 0,
     "buffer_capacity_frames": 3600,
     "batches_flushed": 0,
     "last_telemetry": { ... },
     "local_status": {
       "alert_level": "normal",
       "led_color": "verde",
       "buzzer_active": false,
       "relay_cutoff": false,
       "thresholds_version": 1
     },
     "active_thresholds": { ... }
   }
   ```
2. **`POST /control/mode`** -> `{ "mode": "normal" | "desbalance" | "sobrecalentamiento" | "sobrecarga" | "desgaste_rodamiento" }`
3. **`POST /control/wifi`** -> `{ "connected": false | true }` (al pasar de `false -> true`, dispara resincronización automática en orden cronológico estricto hacia el backend).
4. **`POST /control/power`** -> `{ "powered": false | true }` (cuando `powered=false`, detiene emisión para probar el timeout de `5 s` `CP-07`).
5. **`POST /control/inject-corrupt`** -> `{ "count": 10 }` (envía `count` tramas corruptas/incompletas/NaN hacia el backend para validar `CP-04`).
6. **`POST /control/simulate-offline-burst`** -> `{ "duration_minutes": 32, "sample_every_sec": 1, "mode": "sobrecalentamiento" }` (genera determinísticamente `>= 30 min` de lecturas con marcas temporales cronológicas en el búfer local `LittleFS` emulado y, al reconectar o indicar `auto_flush: true`, las sincroniza al backend para verificar `CP-05` sin esperar 32 minutos de reloj real en CI, además de soportar el modo offline en tiempo real).
7. **`POST /control/thresholds`** -> Recibe el objeto de umbrales desde el backend y lo aplica en memoria de inmediato (`< 1 s`), actualizando `thresholds_version`.
