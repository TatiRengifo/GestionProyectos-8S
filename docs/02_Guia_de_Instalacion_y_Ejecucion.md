# 02. Guía de Instalación, Despliegue y Ejecución Reproducible (`PI2-GP-2026-8S`)

> **Navegación:** [Índice `docs/`](./README.md) · [01. Arquitectura](./01_Manual_de_Arquitectura.md) · **02. Instalación y Ejecución** · [03. Manual de Usuario](./03_Manual_de_Usuario.md) · [Esquema Eléctrico y Pines (`../firmware/PINOUT_AND_SAFETY.md`)](../firmware/PINOUT_AND_SAFETY.md)

---

## 1. Requisitos Previos del Entorno

El sistema ofrece **dos modalidades equivalentes de despliegue** (con contenedores Docker o ejecución nativa directa en estación de trabajo) utilizando únicamente herramientas gratuitas y de código abierto (restricción `M09`):

| Componente | Opción A: Con Docker Compose | Opción B: Ejecución Nativa (Windows / Linux / macOS) |
| :--- | :--- | :--- |
| **Motor de Contenedores** | Docker Engine `>= 24.0` + Docker Compose `v2` | *No requerido* |
| **Python** | Incluido en imágenes `python:3.12-slim` | Python `3.11` – `3.14` con `venv` y `pip` |
| **Node.js (Frontend)** | Incluido en imagen `node:20-alpine` | Node.js `>= 20 LTS` *(en Windows `start_dev.ps1` descarga automáticamente Node 20 portable en `.tools/` si no está en `PATH`, sin tocar el sistema)* |
| **Broker MQTT** | `eclipse-mosquitto:2` incluido en `docker-compose.yml` | Opcional (`mosquitto` local en `:1883`); si no está activo, el sistema opera íntegramente por `HTTP + WebSockets` sin error |
| **Firmware `ESP32` (Opcional banco físico)** | PlatformIO Core (`pio`) o extensión VS Code PlatformIO IDE | PlatformIO Core (`pio`) + cable USB-UART (`CP2102` / `CH340`) |

---

## 2. Arranque Rápido Nativo (Sin Docker)

### 2.1 En Windows PowerShell (`5.1+`)

Desde la raíz del repositorio (`GestionProyectos-8S`):

```powershell
# 1. Crear venvs, instalar paquetes, verificar modelo IA, sembrar 7 días en BD y levantar los 4 servicios
powershell -ExecutionPolicy Bypass -File .\start_dev.ps1

# 2. Consultar el estado de salud HTTP de los 4 servicios
powershell -ExecutionPolicy Bypass -File .\start_dev.ps1 status

# 3. Detener todos los procesos y liberar los puertos 8001, 8000, 8002 y 5173
powershell -ExecutionPolicy Bypass -File .\start_dev.ps1 -Stop
```

> [!TIP]
> Si desea mantener la consola acoplada en primer plano (útil en terminales dedicadas o integraciones continuas), ejecute `.\start_dev.ps1 -Foreground` y presione `Ctrl + C` para detener todo el bloque.

### 2.2 En Linux / macOS (`bash`)

```bash
chmod +x ./start_dev.sh

# Iniciar todos los servicios en segundo plano
./start_dev.sh

# Verificar salud de servicios
./start_dev.sh status

# Detener todos los servicios
./start_dev.sh stop
```

### 2.3 URLs Disponibles Tras el Arranque

| Servicio | URL Local | Descripción |
| :--- | :--- | :--- |
| **Dashboard Industrial (UI)** | `http://localhost:5173` | Interfaz principal React + Consola del Gemelo Digital `ESP32`. |
| **Backend Core + Swagger** | `http://localhost:8000/docs` | Documentación OpenAPI interactiva y salud (`http://localhost:8000/health`). |
| **Canal WebSocket Tiempo Real** | `ws://localhost:8000/ws/telemetry` | Flujo en vivo `< 2 s` de telemetría, desconexiones, umbrales y alertas. |
| **AI Service + Swagger** | `http://localhost:8001/docs` | Inferencia ML (`POST /api/v1/predict`) y métricas (`GET /api/v1/model/metrics`). |
| **Simulator Digital Twin** | `http://localhost:8002/docs` | Control de modos de falla, corte Wi-Fi, apagado de nodo y ráfagas offline. |

---

## 3. Despliegue Orquestado con Docker Compose

La configuración completa (incluyendo el broker **Eclipse Mosquitto** en el puerto `1883`) se encuentra en [`docker-compose.yml`](../docker-compose.yml) y [`mosquitto/mosquitto.conf`](../mosquitto/mosquitto.conf).

```bash
# Validar sintaxis del archivo de orquestación
docker compose config

# Construir imágenes y levantar los 5 contenedores en segundo plano
docker compose up --build -d

# Verificar estado saludable (healthy) de mosquitto, ai-service, backend, simulator y frontend
docker compose ps

# Seguir bitácoras en tiempo real
docker compose logs -f backend ai-service simulator

# Detener contenedores (agregue -v si desea limpiar volúmenes de BD y búfer)
docker compose down
```

---

## 4. Referencia Completa de Variables de Entorno

| Servicio | Variable | Valor por Defecto | Descripción |
| :--- | :--- | :--- | :--- |
| **Backend** | `BACKEND_HOST` / `BACKEND_PORT` | `0.0.0.0` / `8000` | Interfaz y puerto TCP del servidor FastAPI. |
| **Backend** | `DATABASE_URL` | `sqlite:///./data/iot_motors.db` | Cadena SQLAlchemy (soporta `postgresql://usuario:clave@host:5432/bd`). |
| **Backend** | `AI_SERVICE_URL` | `http://localhost:8001` | Endpoint base del microservicio de inferencia IA. |
| **Backend** | `SIMULATOR_URL` | `http://localhost:8002` | Endpoint del Gemelo Digital para propagación HTTP de umbrales y proxy UI. |
| **Backend** | `MQTT_ENABLED` | `true` | Activa cliente suscriptor/publicador MQTT (degrada limpio si no hay broker). |
| **Backend** | `MQTT_HOST` / `MQTT_PORT` | `localhost` / `1883` | Dirección del broker Eclipse Mosquitto. |
| **Backend** | `NODE_TIMEOUT_SECONDS` | `5.0` | Segundos máximos sin tramas antes de declarar `Desconectado / Dato no disponible` (`CP-07`). |
| **Backend** | `AUTO_SEED_ON_STARTUP` | `true` | Si la BD está vacía al iniciar, inserta automáticamente los 7 días históricos. |
| **Backend** | `SMTP_HOST` / `SMTP_PORT` | `""` / `587` | Servidor SMTP opcional para despacho de correos reales (`TLS`). |
| **Backend** | `SMTP_USER` / `SMTP_PASSWORD` | `""` / `""` | Credenciales de autenticación SMTP (nunca versionar secretos en Git). |
| **Backend** | `ALERT_DEFAULT_RECIPIENT` | `mantenimiento@planta.local` | Destinatario inicial de alertas remotas (`HU-03`). |
| **Backend** | `ALERT_COOLDOWN_SECONDS` | `300` | Ventana anti-spam por defecto en segundos (`5 min`, `CP-10`). |
| **AI Service** | `AI_HOST` / `AI_PORT` | `0.0.0.0` / `8001` | Interfaz y puerto del servicio predictivo. |
| **AI Service** | `MODEL_PATH` | `./artifacts/motor_fault_model.joblib` | Ruta al pipeline `StandardScaler + RandomForestClassifier` serializado. |
| **Simulator** | `SIMULATOR_HOST` / `SIMULATOR_PORT` | `0.0.0.0` / `8002` | Interfaz y puerto de la API de control del Gemelo Digital. |
| **Simulator** | `BACKEND_URL` | `http://localhost:8000` | URL de destino para el transporte HTTP de telemetría y lotes offline. |
| **Simulator** | `MOTOR_ID` / `PUBLISH_INTERVAL_SEC` | `motor-01` / `1.0` | Identificador del motor monitoreado y periodo de emisión (`1 Hz`). |
| **Frontend** | `VITE_API_URL` | `http://localhost:8000` | URL base REST del Backend Core consumida por el navegador. |
| **Frontend** | `VITE_WS_URL` | `ws://localhost:8000/ws/telemetry` | URL WebSocket para actualización en tiempo real. |
| **Frontend** | `VITE_SIMULATOR_URL` | `http://localhost:8002` | URL directa del simulador (con respaldo automático vía proxy en `:8000`). |

---

## 5. Entrenamiento del Modelo IA, Semilla de Datos y Pruebas Automatizadas

### 5.1 Re-entrenar el Clasificador Multiclase (`SEED = 42`)

```powershell
Push-Location ai-service
.\.venv\Scripts\python.exe train.py
Pop-Location
```

Genera determinísticamente:
- `ai-service/artifacts/motor_fault_model.joblib` (`RandomForestClassifier` seleccionado frente a `GradientBoostingClassifier` y `StaticThresholdBaseline`, sin fuga de datos).
- `ai-service/artifacts/evaluation_report.json` y `evaluation_report.md` (**Accuracy = `94,49 %` >= `88 %`**, **F1-Macro = `0,9447` >= `0,85`**).

### 5.2 Poblar / Reiniciar Semilla Histórica de 7 Días (`backend/seed.py`)

```powershell
Push-Location backend
# Si desea regenerar desde cero, elimine primero backend/data/iot_motors.db*
.\.venv\Scripts\python.exe seed.py
Pop-Location
```

Inserta de forma idempotente 7 días de operación histórica de `motor-01`, cubriendo las 5 clases operativas, `184,5 h` de servicio acumulado, curva de degradación verde/amarillo/rojo y bitácora inicial de notificaciones.

### 5.3 Ejecución de Todas las Suites de Pruebas (`pytest` + Build Frontend)

```powershell
# 1. Pruebas unitarias y de validación del microservicio de IA (40 tests)
Push-Location ai-service; python -m pytest -v; Pop-Location

# 2. Pruebas unitarias e integración del Backend Core (8 tests)
Push-Location backend; python -m pytest -v; Pop-Location

# 3. Pruebas del Gemelo Digital ESP32 y búfer LittleFS (9 tests)
Push-Location simulator; python -m pytest -v; Pop-Location

# 4. Suite integral E2E mapeada a CP-01..CP-12 y MQ-01..MQ-09 (levanta su propio stack aislado)
python -m pytest tests/ -v

# 5. Verificación de tipos TypeScript y empaquetado de producción del Dashboard
Push-Location frontend; npm run build; Pop-Location
```

Los resultados consolidados y la evidencia visual se documentan en [`tests/REPORT.md`](../tests/REPORT.md).

---

## 6. Compilación y Flasheo del Firmware Físico (`ESP32` con PlatformIO)

Antes de energizar el circuito en laboratorio, verifique obligatoriamente los 5 puntos de seguridad eléctrica y mecánica de [`firmware/PINOUT_AND_SAFETY.md`](../firmware/PINOUT_AND_SAFETY.md) (`R01`, `R13`).

1. **Ajustar red del laboratorio:** Edite `DEFAULT_WIFI_SSID`, `DEFAULT_WIFI_PASSWORD`, `DEFAULT_MQTT_HOST` y `DEFAULT_BACKEND_URL` en [`firmware/include/config.h`](../firmware/include/config.h) con la IP local de la estación donde corre el Backend (`ipconfig` / `hostname -I`).
2. **Compilar firmware, formatear partición `LittleFS` y cargar en `ESP32 DOIT DevKit V1`:**
   ```bash
   cd firmware

   # Compilar binarios y verificar ausencia de advertencias críticas
   pio run

   # Crear y subir imagen del sistema de archivos flash LittleFS (búfer offline >= 30 min)
   pio run --target uploadfs

   # Flashear el microcontrolador por USB
   pio run --target upload

   # Abrir monitor serial (115200 baudios) con decodificador de excepciones
   pio device monitor -b 115200
   ```

---

## 7. Guía de Resolución de Problemas (*Troubleshooting*)

| Síntoma Observado | Causa Probable | Solución Recomendada |
| :--- | :--- | :--- |
| **Puerto `8000`, `8001`, `8002` o `5173` ocupado al iniciar** | Instancia previa de desarrollo aún activa en segundo plano. | Ejecute `.\start_dev.ps1 -Stop` (Windows) o `./start_dev.sh stop` (Linux/macOS) para liberar automáticamente los 4 puertos antes de volver a arrancar. |
| **Aviso de conexión MQTT rechazada en ejecución nativa** | Mosquitto no está instalado localmente en `127.0.0.1:1883`. | Comportamiento normal esperado: tanto `backend` como `simulator` degradan limpiamente a transporte `HTTP REST + WebSocket` manteniendo el 100 % de la funcionalidad. Para probar MQTT puro, levante `docker compose up -d mosquitto`. |
| **El Dashboard muestra `Desconectado / Dato no disponible`** | El nodo `ESP32` o el `simulator` lleva `> 5,0 s` apagado o detenido (`CP-07`). | Abra la **Consola de Banco de Pruebas** (botón azul `Simulador ESP32`) y pulse **Encender Nodo ESP32**, o verifique `http://localhost:8002/health`. |
| **`node` o `npm` no se reconoce en terminal Windows** | Node.js no está instalado globalmente en el sistema operativo. | Use `.\start_dev.ps1`: el script detecta o descarga automáticamente **Node.js v20 portable** dentro de `.tools/` sin requerir permisos de administrador. |
| **Lecturas inestables de corriente o fallo al conectar Wi-Fi en `ESP32` físico** | Uso accidental de un pin `ADC2` o ausencia de divisor resistivo `5 V → 3,3 V`. | Conecte la salida de `ACS712` exclusivamente a **`GPIO 34` (`ADC1_CH6`)** a través del divisor `R1 = 10 kΩ` / `R2 = 20 kΩ` + `100 nF` según [`firmware/PINOUT_AND_SAFETY.md`](../firmware/PINOUT_AND_SAFETY.md). |
