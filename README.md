# Sistema IoT Inteligente para el Monitoreo y Mantenimiento Predictivo de Motores Eléctricos

**Universidad del Valle** · Escuela de Ingeniería de Sistemas y Computación · **8.º Semestre (`2026-II`)**  
Asignaturas articuladas: **Gestión de Proyectos** & **Proyecto Integrador II** · Equipo **`merge-conflicts`**

---

## 1. Descripción Ejecutiva

Este repositorio centraliza la **suite completa de Gestión de Proyectos** (bajo estándares **PMI / PMBOK** y marco ágil **Scrum**) para el desarrollo de un prototipo ciberfísico de bajo costo orientado al mantenimiento predictivo de motores eléctricos en talleres, pequeñas industrias y laboratorios.

El sistema integra adquisición en tiempo real de **4 variables físicas** (vibración triaxial, temperatura, corriente y velocidad RPM) sobre un microcontrolador `ESP32`, telemetría inalámbrica vía `MQTT/HTTP` con búfer local autónomo ante desconexiones (`>= 30 min`), un **modelo de Inteligencia Artificial** con precisión validada `>= 88 %` para clasificación de anomalías, alertas sonoras/visuales locales y un **Dashboard Web responsivo** con notificaciones remotas, umbrales configurables e historial exportable.

---

## 2. Índice Maestro de Documentación

Toda la documentación oficial se encuentra estandarizada, numerada y enlazada dentro de [`DOCUMENTOS_GESTION_PROYECTOS/`](./DOCUMENTOS_GESTION_PROYECTOS/):

| # | Documento | Área de Conocimiento PMI / Scrum | Contenido Clave |
| :---: | :--- | :--- | :--- |
| **01** | [**Acta de Constitución**](./DOCUMENTOS_GESTION_PROYECTOS/01_Acta_de_Constitucion.md) | Integración · Inicio | Caso de negocio, 4 objetivos medibles, alcance/exclusiones, suposiciones, restricciones, 5 hitos, 8 historias de usuario y firmas de aprobación. |
| **02** | [**EDT, Interesados y Alcance**](./DOCUMENTOS_GESTION_PROYECTOS/02_EDT_y_Alcance.md) | Interesados · Alcance · Recursos | Registro de 10 stakeholders, Matriz Poder/Interés, elicitación, Backlog Gherkin (`54 SP`), EDT (6 entregables / 20 paquetes), Diccionario completo, OBS y Matriz RACI. |
| **03** | [**Estimación y Presupuesto (Costos)**](./DOCUMENTOS_GESTION_PROYECTOS/03_Estimacion_y_Costos.md) | Recursos · Costos | Estimación ágil (*Planning Poker*) + Tres Valores (**PERT**), carga por integrante (`240 h` base + `21 h` preventivas), BOM (`$380.000`) y Línea Base **BAC (`$5.600.000 COP`)**. |
| **04** | [**Cronograma Maestro**](./DOCUMENTOS_GESTION_PROYECTOS/04_Cronograma.md) | Cronograma | Plan de 13 semanas (`15/09/2026` – `15/12/2026`) en 6 Sprints + cierre, red de precedencias PDM, **Ruta Crítica (CPM)**, mapa Gantt y Curva S de Valor Planificado (`PV`). |
| **05** | [**Plan de Gestión de Riesgos**](./DOCUMENTOS_GESTION_PROYECTOS/05_Plan_Gestion_de_Riesgos.md) | Riesgos | 16 riesgos (`R01`–`R16`), matriz cualitativa $P \times I$, cuantificación VME de riesgos rojos (`$660.000` de ahorro esperado), disparadores y Reserva de Contingencia (`$1.380.000`). |
| **06** | [**Plan de Gestión de la Calidad**](./DOCUMENTOS_GESTION_PROYECTOS/06_Plan_de_Calidad.md) | Calidad (QA / QC) | Tolerancias metrológicas de los 4 sensores, KPIs ISO 25010, *DoR/DoD*, protocolo de seguridad eléctrica, Matriz de Pruebas (`CP-01`–`CP-12`) y Costo de la Calidad (*CoQ*). |
| **07** | [**Seguimiento Semanal (EVM)**](./DOCUMENTOS_GESTION_PROYECTOS/07_Seguimiento_Semanal_EVM.md) | Monitoreo y Control (Valor Ganado) | Serie semanal `S01`–`S11` (corte `01/12/2026`), estado de los 20 paquetes, Curvas S (`PV`, `EV`, `AC`), índices `SPI`/`CPI` y pronósticos `EAC`, `ETC`, `VAC` y `TCPI`. |

---

## 3. Arquitectura y Trazabilidad Documental

```mermaid
flowchart LR
    D01["01. Acta de Constitución<br/>(Objetivos, Hitos, HUs)"] --> D02["02. EDT y Alcance<br/>(20 Paquetes, RACI, 54 SP)"]
    D02 --> D03["03. Estimación y Costos<br/>(PERT 240h, BOM, BAC $5.6M)"]
    D02 & D03 --> D04["04. Cronograma<br/>(13 Semanas, CPM, Curva PV)"]
    D02 & D03 --> D05["05. Gestión de Riesgos<br/>(16 Riesgos, VME, Contingencia)"]
    D02 & D05 --> D06["06. Plan de Calidad<br/>(Tolerancias, QA/QC, CP-01..12)"]
    D03 & D04 & D05 & D06 --> D07["07. Seguimiento Semanal EVM<br/>(PV, EV, AC, SPI, CPI, EAC)"]
```

---

## 4. Tablero Resumen de Indicadores del Proyecto

| Dimensión | Indicador | Valor |
| :--- | :--- | :--- |
| **Horizonte temporal** | Inicio · Cierre programado · Duración | `15/09/2026` · `15/12/2026` · **13 semanas** (6 Sprints + cierre) |
| **Alcance estructurado** | Cuentas de control · Paquetes EDT · Historias | **6 entregables** · **20 paquetes** · **8 HUs (`54 SP`)** |
| **Esfuerzo total** | Horas base PERT + Horas mitigación preventiva | `240 h` + `21 h` = **261 horas-equipo** (`$20.000 COP/h`) |
| **Presupuesto base** | Línea Base de Costos (**BAC**) · Materiales BOM | **`$5.600.000 COP`** (incluye `$380.000 COP` en hardware) |
| **Reservas de riesgo** | Contingencia (`R05`–`R16`) · Gestión (5 %) | **`$1.380.000 COP`** · `$349.000 COP` (Total: `$7.329.000 COP`) |
| **Estado EVM (`01/12/2026`)** | Avance físico (`EV`) vs. Plan (`PV`) · Costo (`AC`) | **`88,96 %`** (`$4.982.000`) vs. `90,79 %` (`$5.084.000`) · `AC: $5.100.000` |
| **Desempeño actual (S11)** | `SPI` · `CPI` · Pronóstico `EAC` típico | **`SPI = 0,980`** · **`CPI = 0,977`** · **`EAC = $5.732.637 COP`** |

---

## 5. Equipo del Proyecto (`merge-conflicts`)

| Integrante | Rol PMI / Scrum | Especialidad Técnica Principal |
| :--- | :--- | :--- |
| **Yulieth Tatiana Rengifo** | Gerente del Proyecto (*Project Manager*) | Planificación, EVM, Riesgos, Diseño Electrónico y Calibración de Hardware |
| **Carlos Manuel Arango** | *Product Owner (PO)* | Gestión de Requisitos, Experiencia de Usuario (UI/UX) y Validación Funcional |
| **Juan José Valencia Jiménez** | *Scrum Master (SM)* | Firmware IoT (`ESP32`/`MQTT`), Arquitectura Backend, Base de Datos y Dashboard Web |
| **Pedro José López Quiroz** | Líder de IA, Datos y Calidad (QA/QC) | Preprocesamiento de Señales, Modelo Predictivo de IA (`>= 88 %`) y Pruebas Integrales |

---

## 6. Estructura del Repositorio

```text
GestionProyectos-8S/
├── README.md                                                  # Portada ejecutiva PMI + guía rápida de la plataforma
├── DOCUMENTOS_GESTION_PROYECTOS/                              # Suite metodológica oficial PMI / Scrum (01..07)
│   ├── 01_Acta_de_Constitucion.md                             # Project Charter oficial
│   ├── 02_EDT_y_Alcance.md                                    # Stakeholders, Poder/Interés, Backlog, EDT, Diccionario y RACI
│   ├── 03_Estimacion_y_Costos.md                              # Story Points, PERT, Recursos, BOM y Presupuesto BAC
│   ├── 04_Cronograma.md                                       # Sprints, Dependencias PDM, Ruta Crítica, Gantt y Curva PV
│   ├── 05_Plan_Gestion_de_Riesgos.md                          # 16 Riesgos, Matriz P×I, VME y Reserva de Contingencia
│   ├── 06_Plan_de_Calidad.md                                  # KPIs metrológicos/ISO 25010, QA/QC, Pruebas y CoQ
│   └── 07_Seguimiento_Semanal_EVM.md                          # Control semanal S01–S11, Curvas S y Pronósticos EVM
├── contracts/
│   └── schemas.md                                             # Contrato maestro de esquemas JSON, tópicos MQTT y puertos (R05)
├── firmware/                                                  # Firmware C++ PlatformIO (ESP32 DevKit V1) + pines y seguridad (R01/R13)
├── simulator/                                                 # Gemelo Digital interactivo ESP32 + búfer LittleFS (puerto 8002)
├── ai-service/                                                # Dataset reproducible, entrenamiento ML (Acc 94,49%) y API (puerto 8001)
├── backend/                                                   # FastAPI IoT, SQLite WAL/PostgreSQL, MQTT, WS, alertas y CSV (puerto 8000)
├── frontend/                                                  # Dashboard industrial React 18 + TS + Tailwind + Recharts (puerto 5173)
├── mosquitto/                                                 # Configuración del broker Eclipse Mosquitto 2.x (puerto 1883)
├── tests/                                                     # Suite integral E2E (CP-01..CP-12 · MQ-01..MQ-09) y REPORT.md
├── docs/                                                      # Paquete EDT 6.2: Manuales de Arquitectura, Instalación y Usuario
├── docker-compose.yml                                         # Orquestación completa de contenedores (100% software libre, M09)
├── start_dev.ps1                                              # Arranque y parada nativa en Windows PowerShell
└── start_dev.sh                                               # Arranque y parada nativa en Linux / macOS
```

---

## 7. Plataforma Ciberfísica: Arquitectura, Arranque Rápido y Manuales (`EDT 1–6`)

### 7.1 Resumen de Arquitectura Técnica (SCADA MQTT 3-Sensores Reales + Gemelo Digital)

```mermaid
flowchart LR
    EDGE["WeMos D1 R32 (ESP32)<br/>(firmware/ · mqtt_test_publisher.py)<br/>DS18B20 · ADXL345 XYZ · HALL RPM"] -- "MQTT :1883 (motores/motor_01/#)" --> BROKER["Broker MQTT<br/>(mosquitto/ :1883)<br/>Mosquitto / Local 3.1.1"]
    BROKER <--> BE["Backend Core SCADA<br/>(backend/ :8000)<br/>Remoción 1g + FFT · Eventos · CSV"]
    BE <--> AI["Servicio IA 3-Sensores<br/>(ai-service/ :8001)<br/>RandomForest · Acc 97,16% · < 36ms"]
    BE -- "WebSocket < 2s" --> UI["Dashboard Industrial Web<br/>(frontend/ :5173)<br/>Triaxial · 0 RPM vs Sin Red · Salud"]
```

| Servicio | Puerto | URL Local | Descripción |
| :--- | :---: | :--- | :--- |
| **Broker MQTT** | `1883` | `mqtt://0.0.0.0:1883` | Eclipse Mosquitto en Docker o `mosquitto/local_mqtt_broker.py` en ejecución nativa (`motores/motor_01/#`). |
| **Frontend Dashboard** | `5173` | `http://localhost:5173` | Monitoreo MQTT en vivo (`DS18B20`, `ADXL345` triaxial + FFT, `HALL` pulsos), distinción `0 RPM` vs. sin red, eventos y CSV. |
| **Backend Core SCADA** | `8000` | `http://localhost:8000/docs` | Suscripción `motores/+/#`, eliminación de gravedad `1g`, FFT, bitácora `/api/v1/events`, alertas anti-spam y WebSockets. |
| **AI Service (3-Sensores)** | `8001` | `http://localhost:8001/docs` | `IsolationForest` + `RandomForestClassifier` validado sin `current_a` (`97,16 %` accuracy, `F1 = 0,9718`) y regla anti-fabricación. |
| **Simulator / Test Tools** | `8002` | `http://localhost:8002/docs` | En *standby* por defecto (`SIMULATOR_AUTO_PUBLISH=false`) + publicador CLI `python -m simulator.mqtt_test_publisher`. |

### 7.2 Arranque Rápido (*Quick Start*)

**Opción A — Ejecución Nativa en Windows PowerShell (sin requerir Docker ni Mosquitto global):**
```powershell
# Levanta Broker MQTT (:1883), AI (:8001), Backend limpio sin seed (:8000), Simulator standby (:8002) y UI (:5173)
powershell -ExecutionPolicy Bypass -File .\start_dev.ps1 -ResetDb

# Publicar escenarios reales de prueba MQTT antes de conectar la ESP32 física
python -m simulator.mqtt_test_publisher --scenario normal --host localhost --port 1883
python -m simulator.mqtt_test_publisher --scenario bloque_fft --freq-hz 29.17

# Verificar estado / Detener toda la plataforma
powershell -ExecutionPolicy Bypass -File .\start_dev.ps1 status
powershell -ExecutionPolicy Bypass -File .\start_dev.ps1 -Stop
```

**Opción B — Ejecución Nativa en Linux / macOS:**
```bash
chmod +x ./start_dev.sh && ./start_dev.sh --reset-db
# Para detener: ./start_dev.sh stop
```

**Opción C — Contenedores con Docker Compose:**
```bash
docker compose up --build -d
# Para detener: docker compose down
```

**Ejecución de Suites E2E (Sensores Reales MQTT + Matriz `CP-01..CP-12` y `MQ-01..MQ-09`):**
```powershell
python -m pytest tests/ -v
```

### 7.3 Documentación Técnica, Contratos y Reporte de Calidad (`Paquete 6.2 + Fase 3`)

- 📘 [**Índice de Manuales Técnicos (`docs/README.md`)**](./docs/README.md)
- 🏗️ [**01. Manual de Arquitectura del Sistema**](./docs/01_Manual_de_Arquitectura.md) — Diagramas de componentes y secuencia, modelo de BD, tópicos MQTT y contratos REST.
- ⚙️ [**02. Guía de Instalación, Despliegue y Ejecución**](./docs/02_Guia_de_Instalacion_y_Ejecucion.md) — Paso a paso Docker/nativo, variables de entorno, entrenamiento IA, PlatformIO y *troubleshooting*.
- 🖥️ [**03. Manual de Operación del Usuario y Guion Hito 5**](./docs/03_Manual_de_Usuario.md) — Uso de las 4 vistas del Dashboard, consola de pruebas, protocolo de seguridad `R13` y guion de sustentación.
- 📡 [**04. Integración Real MQTT con ESP32 (`WeMos D1 R32`)**](./docs/04_Integracion_MQTT_ESP32.md) — Payloads `DS18B20`/`ADXL345`/`HALL`, remoción de gravedad `1g`, pruebas con `mqtt_test_publisher.py`, conexión física e inventario de archivos.
- 📜 [**Contratos de Esquemas y Puertos (`contracts/schemas.md`)**](./contracts/schemas.md) — Especificación maestra de payloads JSON, tópicos MQTT, unidades y códigos HTTP (`R05`).
- 🔌 [**Esquema de Pines GPIO y Seguridad Eléctrica (`firmware/PINOUT_AND_SAFETY.md`)**](./firmware/PINOUT_AND_SAFETY.md) — Cableado `WeMos D1 R32` a `3,3 V` y protecciones físicas (`R01`/`R13`).
- ✅ [**Reporte de Verificación Integral QA/QC (`tests/REPORT.md`)**](./tests/REPORT.md) — Resultados empíricos E2E (`77/77` tests: `CP-01..12`, `MQ-01..09` y pipeline MQTT real) con evidencia visual en navegador.
