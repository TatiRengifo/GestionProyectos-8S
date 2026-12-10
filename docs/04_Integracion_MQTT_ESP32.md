# 04. Integración Real MQTT con ESP32 (`WeMos D1 R32`) y Pruebas Pre-Hardware (`Fase 3`)

> **Navegación:** [Índice `docs/`](./README.md) · [01. Arquitectura](./01_Manual_de_Arquitectura.md) · [02. Instalación y Ejecución](./02_Guia_de_Instalacion_y_Ejecucion.md) · [03. Manual de Usuario](./03_Manual_de_Usuario.md) · **04. Integración MQTT ESP32** · [Contratos (`../contracts/schemas.md`)](../contracts/schemas.md)

---

## 1. Arquitectura y Principio de Separación de Responsabilidades

En la arquitectura SCADA de **Fase 3**, la plataforma opera directamente sobre mediciones reales transmitidas vía **MQTT (`:1883`)** desde una placa **WeMos D1 R32 (`Based ESP32 V1.0.0`)** instrumentada con **3 sensores físicos reales** (`DS18B20`, `ADXL345` y `HALL`):

> [!IMPORTANT]
> **Regla Arquitectónica Fundamental:** *«La ESP32 se encarga exclusivamente de adquirir y publicar las mediciones crudas de los sensores hacia el broker Mosquitto. La aplicación (Backend + Servicio IA + Dashboard) es la única responsable de recibirlas, validarlas, compensar la gravedad estática, procesarlas, almacenarlas, evaluar anomalías/umbrales y visualizarlas en tiempo real.»*

```mermaid
flowchart LR
    subgraph ESP["WeMos D1 R32 (ESP32 V1.0.0)"]
        T["DS18B20 (GPIO 4 / A1)<br/>Temperatura (°C)"]
        V["ADXL345 (SDA=21, SCL=22)<br/>Aceleración X, Y, Z (g)"]
        H["HALL SS49E/A3144 (GPIO 27 / D6)<br/>Velocidad RPM y Pulsos"]
    end

    BROKER["Broker MQTT (:1883)<br/>Eclipse Mosquitto /<br/>local_mqtt_broker.py"]
    BE["Backend SCADA (:8000)<br/>Validación · Deduplicación<br/>Remoción Gravedad 1g + FFT<br/>Eventos y Watchdog 5 s"]
    DB[("SQLite WAL / PostgreSQL<br/>sensor_measurements<br/>telemetry_records<br/>motor_events")]
    AI["AI Service 3-Sensores (:8001)<br/>IsolationForest + RandomForest<br/>Acc = 97,16 % · F1 = 0,9718<br/>Cero Probabilidades Inventadas"]
    UI["Dashboard React (:5173)<br/>Actualización Viva WebSocket<br/>Motor Detenido vs Sin Red"]

    T -- "motores/motor_01/temperatura" --> BROKER
    V -- "motores/motor_01/vibracion (+ /bloque)" --> BROKER
    H -- "motores/motor_01/rpm" --> BROKER
    BROKER <--> BE
    BE <--> DB
    BE <--> AI
    BE -- "ws://localhost:8000/ws/telemetry" --> UI
```

### Reglas Operativas Garantizadas
1. **Cero Datos Simulados Automáticos:** Por defecto `AUTO_SEED_ON_STARTUP=false` y `SIMULATOR_AUTO_PUBLISH=false`. Cuando llegan mensajes reales en `motores/<id>/#`, el backend activa `real_data_active = true`, mantiene `current_a = null` (*"No instrumentado en nodo actual"*) e ignora cualquier trama del simulador legacy.
2. **Eliminación de Gravedad Estática `1 g` en Vibración:** Una lectura en reposo como `x=0.015, y=-0.020, z=0.998 g` conserva sus ejes crudos para auditoría (`vib_x_g`, `vib_y_g`, `vib_z_g`), pero `VibrationWindowProcessor` sustrae la componente DC por eje en ventana deslizante (`128` muestras), obteniendo **`0,000 g` dinámicos** y evitando falsas alarmas por la gravedad terrestre.
3. **Distinción Estricta `0 RPM` vs. Pérdida de Comunicación:**
   - **ESP32 en línea + `rpm = 0`:** Estado **`detenido`** (*"Motor Detenido (0 RPM · ESP32 en línea)"*) y registro automático del evento `parada_motor` en `/api/v1/events`.
   - **Silencio `> 5,0 s` sin mensajes MQTT:** Estado **`sin_comunicacion`** (*"Pérdida de comunicación con ESP32 (estado del motor desconocido)"*). **Jamás** se asume ni muestra *"Motor Apagado"* ante caída de red.
4. **Honestidad Estricta del Diagnóstico IA:** Si aún no han reportado las **3 modalidades** (`temperatura`, `vibracion`, `rpm`) o si no existe un artefacto entrenado y validado (`validated: true` con `AI_AUTO_TRAIN=false`), tanto `ai-service` como `backend` y `frontend` retornan `predicted_class: null` y `probabilities: null`, prohibiendo cualquier probabilidad sintética `0 % / 100 %`.

---

## 2. Catálogo Oficial de Tópicos y Payloads JSON MQTT

### 2.1 Temperatura (`motores/motor_01/temperatura`)
```json
{
  "sensor": "DS18B20",
  "temperatura": 28.5,
  "unidad": "C"
}
```
- **Validación Backend:** `temperatura` numérica finita en `[-40.0, 150.0]`, `unidad` `"C"` o `"°C"`. Calcula además tasa térmica `temperature_rate_c_per_min` (`Δ°C/min`) y alerta ante subidas rápidas (`> 4,0 °C/min`).

### 2.2 Vibración Triaxial Puntual (`motores/motor_01/vibracion`)
```json
{
  "sensor": "ADXL345",
  "x": 0.015,
  "y": -0.020,
  "z": 0.998,
  "unidad": "g"
}
```
- **Validación Backend:** `x, y, z` finitos en `[-16.0, 16.0] g`, `unidad` `"g"`.

### 2.3 Bloque Temporizado de Vibración para FFT (`motores/motor_01/vibracion/bloque`)
```json
{
  "sensor": "ADXL345",
  "unidad": "g",
  "fs_hz": 200.0,
  "muestras": [
    { "t_ms": 0, "x": 0.015, "y": -0.020, "z": 0.998 },
    { "t_ms": 5, "x": 0.042, "y": -0.011, "z": 1.004 }
  ]
}
```
- **Procesamiento Backend (`>= 16` muestras):** Remoción de media DC por eje + ventana de Hann + FFT con interpolación parabólica -> calcula `vibration_g` (RMS 3D dinámico), `vibration_std_g` ($\sigma$), `vibration_mms`, `vibration_peak_g`, `vibration_crest_factor`, `vibration_kurtosis` y `vibration_dominant_freq_hz` (`Hz`).

### 2.4 Velocidad Rotacional (`motores/motor_01/rpm`)
```json
{
  "sensor": "HALL",
  "rpm": 1750,
  "pulsos": 29,
  "unidad": "RPM"
}
```
- **Validación Backend:** `rpm >= 0`, `pulsos >= 0`, `unidad` `"RPM"`. Evalúa paradas (`0 RPM`), desviación frente a banda operativa (`rpm_min_operating = 300 RPM`) y correlaciones `°C / 1000 RPM`, `mm/s / 1000 RPM` y calentamiento en parada.

### 2.5 Configuración Dinámica de Muestreo (`motores/motor_01/config/muestreo`, `retain=true`)
Publicado por el backend al invocar `PUT /api/v1/mqtt/sampling-config`:
```json
{
  "motor_id": "motor_01",
  "fs_hz": 200.0,
  "block_size": 64
}
```

---

## 3. Pruebas con Mensajes MQTT de Ejemplo (Antes de Conectar la ESP32 Física)

El repositorio incluye un broker MQTT 3.1.1 local automático y el publicador bajo demanda [`simulator/mqtt_test_publisher.py`](../simulator/mqtt_test_publisher.py) para validar toda la cadena sin hardware conectado:

### Paso 1: Levantar la Plataforma Limpia (Sin Semilla Simulada)
```powershell
# Windows PowerShell (limpia SQLite previa e inicia MQTT :1883 + AI :8001 + Backend :8000 + UI :5173)
powershell -ExecutionPolicy Bypass -File .\start_dev.ps1 -ResetDb
```
*(En Linux/macOS: `./start_dev.sh --reset-db`, o con Docker: `docker compose up --build -d`).*

Abra `http://localhost:5173` en su navegador y verifique el estado inicial honesto esperando a la ESP32.

### Paso 2: Inyectar Escenarios Reales por TCP MQTT (`:1883`)
```powershell
# 1. Operación nominal (28.5..42.5 °C, ADXL345 con Z≈0.998g compensado, HALL 1750 RPM / 29 pulsos)
python -m simulator.mqtt_test_publisher --scenario normal --host localhost --port 1883

# 2. Bloque temporizado de 128 muestras a 200 Hz para verificar espectro FFT (~29.17 Hz)
python -m simulator.mqtt_test_publisher --scenario bloque_fft --freq-hz 29.17

# 3. Vibración mecánica elevada por desbalance radial sobre gravedad Z≈0.998g
python -m simulator.mqtt_test_publisher --scenario vibracion

# 4. Rampa de sobrecalentamiento térmico (48.5 °C -> 78.9 °C) y disparo de alerta/evento
python -m simulator.mqtt_test_publisher --scenario sobrecalentamiento

# 5. Parada física del motor (0 RPM, 0 pulsos con ESP32 en línea -> "Motor Detenido")
python -m simulator.mqtt_test_publisher --scenario parada

# 6. Prueba de deduplicación QoS-1 y rechazo limpio de tramas JSON corruptas
python -m simulator.mqtt_test_publisher --scenario duplicado
python -m simulator.mqtt_test_publisher --scenario corrupto
```

También puede publicar manualmente con `mosquitto_pub` si tiene las herramientas CLI de Mosquitto:
```bash
mosquitto_pub -h localhost -p 1883 -t "motores/motor_01/temperatura" -m '{"sensor":"DS18B20","temperatura":28.5,"unidad":"C"}'
mosquitto_pub -h localhost -p 1883 -t "motores/motor_01/vibracion"   -m '{"sensor":"ADXL345","x":0.015,"y":-0.020,"z":0.998,"unidad":"g"}'
mosquitto_pub -h localhost -p 1883 -t "motores/motor_01/rpm"         -m '{"sensor":"HALL","rpm":1750,"pulsos":29,"unidad":"RPM"}'
```

---

## 4. Guía Paso a Paso para Conectar la `WeMos D1 R32 (ESP32)` Física

### 4.1 Cableado Eléctrico a `3,3 V` ([`firmware/PINOUT_AND_SAFETY.md`](../firmware/PINOUT_AND_SAFETY.md))

| Sensor Físico | Pines del Sensor | Pin en `WeMos D1 R32` | Notas de Conexión |
| :--- | :--- | :--- | :--- |
| **`DS18B20`** (Temperatura) | `VDD`, `DQ`, `GND` | `3V3`, **`GPIO 4` (`A1`)**, `GND` | Resistencia *pull-up* de **`4,7 kΩ`** entre `DQ` (`GPIO 4`) y `3,3 V`. |
| **`ADXL345`** (Vibración XYZ) | `VCC`, `GND`, `SDA`, `SCL`, `CS`, `SDO` | `3V3`, `GND`, **`GPIO 21` (`SDA`)**, **`GPIO 22` (`SCL`)** | `CS` a `3,3 V` (modo I2C) y `SDO` a `GND` (dirección I2C **`0x53`**). Fijar rígidamente al chasis del motor. |
| **`HALL`** (`SS49E/LM393` o `A3144`) | `VCC`, `GND`, `DO / OUT` | `3V3`, `GND`, **`GPIO 27` (`D6`)** | Interrupción en flanco con *pull-up* y antirrebote de `4 ms` (`1` imán de neodimio en el eje). |

### 4.2 Configurar Red Wi-Fi e IP del Broker Mosquitto
1. En el PC donde corre la plataforma (`start_dev.ps1` o `docker compose`), obtenga la IP LAN Wi-Fi (`ipconfig` en Windows / `hostname -I` en Linux), p. ej. `192.168.1.100`, y asegúrese de que el Firewall permita conexiones entrantes TCP al puerto **`1883`**.
2. Edite en [`firmware/include/config.h`](../firmware/include/config.h):
   ```cpp
   constexpr const char* DEFAULT_WIFI_SSID     = "NOMBRE_DE_SU_WIFI";
   constexpr const char* DEFAULT_WIFI_PASSWORD = "CLAVE_DE_SU_WIFI";
   constexpr const char* DEFAULT_MQTT_HOST     = "192.168.1.100"; // IP LAN del PC con el Broker
   constexpr uint16_t    DEFAULT_MQTT_PORT     = 1883;
   ```
3. Compile y cargue el firmware en la placa `WeMos D1 R32` con PlatformIO:
   ```bash
   cd firmware
   pio run -e wemos_d1_uno32 --target upload
   pio device monitor -b 115200
   ```
4. Verifique en `http://localhost:8000/api/v1/mqtt/status` y en la cabecera de `http://localhost:5173` que los tres indicadores (`DS18B20 · Temp`, `ADXL345 · Vib XYZ`, `HALL · RPM`) pasen automáticamente a **`En línea`** sin recargar el navegador.

---

## 5. Inventario Completo de Archivos Creados y Modificados en la Migración MQTT (`Fase 3`)

| Subsistema | Archivo | Acción | Responsabilidad Técnica Implementada |
| :--- | :--- | :---: | :--- |
| **Firmware ESP32** | `firmware/platformio.ini` | Modificado | Entorno `wemos_d1_uno32` con librerías `Adafruit ADXL345`, `DallasTemperature`, `OneWire`, `PubSubClient` y `ArduinoJson`. |
| **Firmware ESP32** | `firmware/include/pins.h` | Modificado | Pinout oficial `WeMos D1 R32` (`GPIO 4`, `GPIO 21/22`, `GPIO 27`) libre de conflictos *boot-strapping* y `ADC2`. |
| **Firmware ESP32** | `firmware/include/config.h` | Modificado | Tópicos `motores/motor_01/{temperatura,vibracion,vibracion/bloque,rpm,config/muestreo}`, cadencias y parámetros `ADXL345`/`HALL`. |
| **Firmware ESP32** | `firmware/src/sensors.h` / `sensors.cpp` | Modificado | Adquisición cruda no bloqueante `DS18B20`, `ADXL345` (`0x53`, `±4g` `3,9 mg/LSB`, bloques temporizados) e `ISR IRAM_ATTR` Hall. |
| **Firmware ESP32** | `firmware/src/comms.h` / `comms.cpp` | Modificado | Publicador MQTT puro persistente con reconexión exponencial y suscripción a `config/muestreo`. |
| **Firmware ESP32** | `firmware/src/main.cpp` | Modificado | Lazo principal dedicado exclusivamente a adquirir y publicar mediciones crudas por sensor. |
| **Firmware ESP32** | `firmware/PINOUT_AND_SAFETY.md` | Modificado | Esquema de cableado `3,3 V` para `WeMos D1 R32` y protocolo de seguridad `R13`. |
| **Herramientas MQTT** | `simulator/mqtt_test_publisher.py` | **Creado** | Publicador CLI/API bajo demanda de los 7 escenarios MQTT reales (`normal`, `vibracion`, `sobrecalentamiento`, `parada`, `bloque_fft`, `duplicado`, `corrupto`, `all`). |
| **Herramientas MQTT** | `simulator/app.py`, `twin.py`, `Dockerfile` | Modificado | `SIMULATOR_AUTO_PUBLISH=false` por defecto (modo *standby* sin emitir datos falsos salvo solicitud explícita). |
| **Herramientas MQTT** | `simulator/tests/test_mqtt_test_publisher.py` | **Creado** | Pruebas unitarias y contractuales de payloads crudos y escenarios MQTT (`21/21` junto con `test_simulator.py`). |
| **Servicio IA** | `ai-service/dataset.py`, `train.py` | Modificado | Pipeline primario validado de **3 sensores** (`IsolationForest` + `RandomForestClassifier`, `Acc=97,16 %`, `F1=0,9718`) con remoción de gravedad y compatibilidad 4 sensores. |
| **Servicio IA** | `ai-service/artifacts/motor_fault_model_3vars.joblib` | **Creado** | Modelo serializado validado de 3 sensores + reporte `evaluation_report.json` (`validated: true`). |
| **Servicio IA** | `ai-service/app/main.py`, `Dockerfile` | Modificado | `current_a` opcional (`None`), manejo de `rpm == 0` (`motor_detenido`), `AI_AUTO_TRAIN` y regla anti-fabricación (`503 model_not_ready` / `422 insufficient_data`). |
| **Servicio IA** | `ai-service/tests/test_ai_service.py` | Modificado | `32` pruebas cubriendo 3 sensores, anti-fabricación, `rpm == 0`, entradas incompletas y latencia `< 300 ms`. |
| **Backend SCADA** | `backend/app/signal_processing.py` | **Creado** | `VibrationWindowProcessor` (remoción DC gravedad `1g`, RMS, $\sigma$, pico, cresta, curtosis, FFT Hann) y `ThermalRateTracker` (`Δ°C/min`). |
| **Backend SCADA** | `backend/app/mqtt_worker.py` | Modificado | Suscripción persistente a `motores/+/#`, reconexión con *backoff*, conteos por tópico y rechazo de JSON corrupto. |
| **Backend SCADA** | `backend/app/config.py`, `schemas.py`, `models.py`, `database.py` | Modificado | `AUTO_SEED_ON_STARTUP=false`, alias `motor_01 <-> motor-01`, esquemas por sensor, tablas `sensor_measurements` y `motor_events`, migración SQLite `current_a NULL`. |
| **Backend SCADA** | `backend/app/ai_client.py`, `notifications.py`, `service.py`, `main.py` | Modificado | Eliminado fallback heurístico falso de IA; nuevos endpoints `/api/v1/mqtt/status`, `/api/v1/mqtt/sampling-config`, `/api/v1/events`; distinción `detenido` vs `sin_comunicacion`. |
| **Backend SCADA** | `backend/tests/test_backend.py` | Modificado | Pruebas integrales de los 4 tópicos `motores/motor_01/*`, remoción de gravedad `(0.015,-0.020,0.998)`, deduplicación, `0 RPM` vs sin red e IA honesta. |
| **Frontend SCADA** | `frontend/src/components/MotorEventsPanel.tsx` | **Creado** | Panel en vivo de eventos del motor (`parada_motor`, rampa térmica, vibración, IA y desconexiones ESP32). |
| **Frontend SCADA** | `frontend/src/components/{MotorStatusHeader,SensorVariableCard,LiveTrendsPanel,AiDiagnosticCard,SimulatorTestbenchDrawer}.tsx` | Modificado | Cabecera Broker MQTT + badges por sensor, distinción `Motor Detenido` vs `Pérdida de comunicación`, ejes `X/Y/Z (g)` + RMS/$\sigma$/FFT, `pulsos` Hall, `current_a` nullable e IA honesta. |
| **Frontend SCADA** | `frontend/src/views/{RealtimeOverviewView,HistoryView,HealthScoreView}.tsx`, `App.tsx`, `hooks/useMotorTelemetry.ts`, `services/api.ts`, `types/telemetry.ts`, `constants/domain.ts` | Modificado | Actualización WebSocket sin recarga, gráfica `RPM vs Temp/Vib`, tabla triaxial con `current_a` nullable (`N/I`) y control de muestreo MQTT. |
| **Broker & Orquestación** | `mosquitto/local_mqtt_broker.py` | **Creado** | Broker TCP MQTT `3.1.1` estándar (`0.0.0.0:1883`, QoS 0/1/2, *wildcards* `+`/`#` y *retained*) para ejecución nativa sin exigir Mosquitto global. |
| **Broker & Orquestación** | `docker-compose.yml`, `start_dev.ps1`, `start_dev.sh` | Modificado | Arranque garantizado de MQTT `:1883` y valores por defecto limpios (`AUTO_SEED_ON_STARTUP=false`, `SIMULATOR_AUTO_PUBLISH=false`). |
| **QA & Documentación** | `tests/test_mqtt_real_sensors_e2e.py`, `tests/test_e2e_quality_matrix.py`, `tests/REPORT.md` | **Creado** / Modificado | Suite E2E sobre TCP MQTT real (`6` escenarios) + matriz `CP-01..12` (`12` casos) y reporte consolidado. |
| **QA & Documentación** | `contracts/schemas.md`, `docs/04_Integracion_MQTT_ESP32.md`, `docs/README.md`, `README.md` | **Creado** / Modificado | Contratos actualizados de 3 sensores MQTT, guía pre-hardware/ESP32 e índice general. |
