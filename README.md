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
├── README.md                                                  # Portada ejecutiva e índice maestro del proyecto
└── DOCUMENTOS_GESTION_PROYECTOS/
    ├── 01_Acta_de_Constitucion.md                             # Project Charter oficial
    ├── 02_EDT_y_Alcance.md                                    # Stakeholders, Poder/Interés, Backlog, EDT, Diccionario y RACI
    ├── 03_Estimacion_y_Costos.md                              # Story Points, PERT, Recursos, BOM y Presupuesto BAC
    ├── 04_Cronograma.md                                       # Sprints, Dependencias PDM, Ruta Crítica, Gantt y Curva PV
    ├── 05_Plan_Gestion_de_Riesgos.md                          # 16 Riesgos, Matriz P×I, VME y Reserva de Contingencia
    ├── 06_Plan_de_Calidad.md                                  # KPIs metrológicos/ISO 25010, QA/QC, Pruebas y CoQ
    └── 07_Seguimiento_Semanal_EVM.md                          # Control semanal S01–S11, Curvas S y Pronósticos EVM
```
