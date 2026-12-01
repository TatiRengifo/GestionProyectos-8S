# 04. Cronograma Maestro, Ruta Crítica y Línea Base de Tiempo

> **Navegación:** [Inicio (README)](../README.md) · [01. Acta](./01_Acta_de_Constitucion.md) · [02. EDT y Alcance](./02_EDT_y_Alcance.md) · [03. Estimación y Costos](./03_Estimacion_y_Costos.md) · **04. Cronograma** · [05. Gestión de Riesgos](./05_Plan_Gestion_de_Riesgos.md) · [06. Plan de Calidad](./06_Plan_de_Calidad.md) · [07. Seguimiento EVM](./07_Seguimiento_Semanal_EVM.md)

---

## 1. Parámetros de Programación

- **Horizonte temporal:** Martes `15/09/2026` a martes `15/12/2026` (**91 días calendario = 13 semanas exactas**).
- **Cadencia iterativa:** **6 Sprints de 2 semanas** (`S01`–`S12`) más **1 semana final** (`S13`) dedicada a cierre documental, estabilización y sustentación académica.
- **Método de secuenciación:** Diagramación por Precedencia (**PDM**) combinada con el Método de la Ruta Crítica (**CPM**), ejecutando en paralelo las ramas independientes (p. ej., preparación de datos de IA mientras se ensambla y calibra el prototipo electrónico).

---

## 2. Calendario de Sprints e Hitos de Control

| Iteración | Semanas | Rango de Fechas | Objetivo del Sprint (*Sprint Goal*) | Historias / Entregables Clave | Hito Asociado |
| :--- | :---: | :---: | :--- | :--- | :--- |
| **Sprint 1** | `S01 – S02` | `15/09 – 28/09/2026` | Formalizar alcance, arquitectura electrónica y selección compatible de BOM (`R01`). | Planificación inicial (`6.1`), diseño y BOM (`1.1`). | **Hito 1** (`28/09`) |
| **Sprint 2** | `S03 – S04` | `29/09 – 12/10/2026` | Ensamblar el banco físico de motor + sensores e iniciar calibración e inventario de datos. | Montaje (`1.2`), inicio calibración (`1.3`) y curación inicial de datos (`3.1`). | — |
| **Sprint 3** | `S05 – S06` | `13/10 – 26/10/2026` | Completar telemetría IoT con búfer offline, alertas locales y recepción en backend/BD. | `HU-02`, `HU-08` · Paquetes `1.3`, `1.4`, `2.1`, inicio `2.2` y `2.3`. | **Hito 2** (`26/10`) |
| **Sprint 4** | `S07 – S08` | `27/10 – 09/11/2026` | Cerrar persistencia histórica y entrenar el clasificador predictivo de IA (>= 88 %). | `HU-04` · Cierre `2.2`, `2.3`, `3.1`, entrenamiento `3.2` e inicio API `3.3` y UI `4.1`. | — |
| **Sprint 5** | `S09 – S10` | `10/11 – 23/11/2026` | Desplegar microservicio de IA y construir el dashboard web con historial, filtros y alertas. | `HU-01`, `HU-06`, avance `HU-03`/`HU-05`/`HU-07` · Cierre `3.3`, `4.1`, `4.2`, avance `4.3`, `4.4`. | **Hito 3** (`16/11`) |
| **Sprint 6** | `S11 – S12` | `24/11 – 07/12/2026` | Integrar plataforma extremo a extremo, ejecutar pruebas QA/QC y corregir defectos. | Cierre `4.3`, `4.4`, integración `5.1`, pruebas `5.2` y ajustes `5.3`. | **Hito 4** (`07/12`) |
| **Cierre** | `S13` | `08/12 – 15/12/2026` | Consolidar manuales reproducibles, repositorio final y realizar demostración en vivo. | Cierre `5.3`, `6.1`, `6.2` y `6.3`. | **Hito 5** (`15/12`) |

---

## 3. Tabla de Secuenciación, Dependencias y Ruta Crítica (PDM / CPM)

| EDT | Paquete de trabajo | Predecesoras (Tipo) | Semanas Ejecución | Duración | Holgura | ¿Ruta Crítica? | Responsable (`A`) |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **1.1** | Diseño y selección de componentes | — | `S01 – S02` | 2 sem | 0 sem | **Sí (🔴)** | Yulieth Rengifo |
| **1.2** | Montaje del circuito y sensores | `1.1` (FS) | `S03 – S04` | 2 sem | 0 sem | **Sí (🔴)** | Yulieth Rengifo |
| **1.3** | Lectura y calibración de cuatro variables | `1.2` (SS+1s) | `S04 – S05` | 2 sem | 0 sem | **Sí (🔴)** | Yulieth Rengifo |
| **1.4** | Alertas locales y prueba de seguridad | `1.3` (SS+1s) | `S05 – S06` | 2 sem | 2 sem | No | Yulieth Rengifo |
| **2.1** | Transmisión MQTT/HTTP y búfer offline | `1.3` (SS+1s) | `S05 – S06` | 2 sem | 0 sem | **Sí (🔴)** | Juan Valencia |
| **2.2** | Backend y recepción de telemetría | `2.1` (SS+1s) | `S06 – S07` | 2 sem | 0 sem | **Sí (🔴)** | Juan Valencia |
| **2.3** | Base de datos e historial | `2.2` (SS) | `S06 – S07` | 2 sem | 1 sem | No | Juan Valencia |
| **3.1** | Preparación y etiquetado de datos | `1.2` (SS+1s), `2.2` (FS parcial) | `S04 – S05, S07` | 3 sem | 0 sem | **Sí (🔴)** | Pedro López |
| **3.2** | Entrenamiento del modelo de IA | `3.1` (SS final) | `S07 – S08` | 2 sem | 0 sem | **Sí (🔴)** | Pedro López |
| **3.3** | Evaluación y servicio de inferencia | `3.2` (SS+1s) | `S08 – S09` | 2 sem | 0 sem | **Sí (🔴)** | Pedro López |
| **4.1** | Diseño de interfaz y estado del motor | `2.2` (FS) | `S08 – S09` | 2 sem | 1 sem | No | Juan Valencia |
| **4.2** | Gráficas, historial, filtros y exportación | `2.3` (FS), `4.1` (SS+1s) | `S09 – S10` | 2 sem | 0 sem | **Sí (🔴)** | Carlos Arango |
| **4.3** | Configuración de umbrales y notificaciones | `4.1` (FS) | `S10 – S11` | 2 sem | 0 sem | **Sí (🔴)** | Juan Valencia |
| **4.4** | Indicador de salud del motor (RUL) | `3.3` (FS) | `S10 – S11` | 2 sem | 0 sem | **Sí (🔴)** | Pedro López |
| **5.1** | Integración de componentes | `1.4, 3.3, 4.2` (FS); `4.3, 4.4` (SS+1s) | `S11 – S12` | 2 sem | 0 sem | **Sí (🔴)** | Juan Valencia |
| **5.2** | Pruebas funcionales y de rendimiento | `5.1` (SS) | `S11 – S12` | 2 sem | 0 sem | **Sí (🔴)** | Pedro López |
| **5.3** | Corrección de errores y validación final | `5.2` (SS+1s) | `S12 – S13` | 2 sem | 0 sem | **Sí (🔴)** | Carlos Arango |
| **6.1** | Planificación, seguimiento y riesgos | Transversal (`S01`–`S13`) | `S01 – S13` | Continua | — | Apoyo transversal | Yulieth Rengifo |
| **6.2** | Documentación técnica y manuales | `1.1, 2.3, 3.3` (SS progresivo) | `S02, S07, S11–S13` | Progresiva | 0 sem | **Sí (al cierre)** | Yulieth Rengifo |
| **6.3** | Repositorio, sustentación y cierre | `5.3, 6.2` (SS final) | `S01, S12 – S13` | Cierre | 0 sem | **Sí (🔴)** | Yulieth Rengifo |

### Diagrama de Red Simplificado y Cadena Crítica

```mermaid
flowchart LR
    P11["1.1 Diseño & BOM<br/>(S01-S02) 🔴"] --> P12["1.2 Montaje HW<br/>(S03-S04) 🔴"]
    P12 --> P13["1.3 Calibración 4 vars<br/>(S04-S05) 🔴"]
    P13 --> P14["1.4 Alertas Locales<br/>(S05-S06)"]
    P13 --> P21["2.1 MQTT + Offline<br/>(S05-S06) 🔴"]
    P21 --> P22["2.2 Backend Telemetría<br/>(S06-S07) 🔴"]
    P22 --> P23["2.3 Base de Datos<br/>(S06-S07)"]

    P12 & P22 --> P31["3.1 Datos IA<br/>(S04-S05, S07) 🔴"]
    P31 --> P32["3.2 Entrenamiento IA<br/>(S07-S08) 🔴"]
    P32 --> P33["3.3 API Inferencia<br/>(S08-S09) 🔴"]

    P22 --> P41["4.1 Dashboard Base<br/>(S08-S09)"]
    P23 & P41 --> P42["4.2 Historial y CSV<br/>(S09-S10) 🔴"]
    P41 --> P43["4.3 Umbrales & Notif.<br/>(S10-S11) 🔴"]
    P33 --> P44["4.4 Salud Motor RUL<br/>(S10-S11) 🔴"]

    P14 & P33 & P42 & P43 & P44 --> P51["5.1 Integración Total<br/>(S11-S12) 🔴"]
    P51 --> P52["5.2 Pruebas QA/QC<br/>(S11-S12) 🔴"]
    P52 --> P53["5.3 Ajustes y Validación<br/>(S12-S13) 🔴"]
    P53 --> P63["6.3 Sustentación y Cierre<br/>(S13 - 15/12) 🔴"]
```

---

## 4. Mapa Visual de Gantt (13 Semanas: `15/09/2026` – `15/12/2026`)

> **Convenciones:** `██` Actividad de ruta crítica · `▓▓` Actividad con holgura / transversal · `◆` Hito principal de control.

| EDT | Paquete / Hito | S01<br>15/09 | S02<br>22/09 | S03<br>29/09 | S04<br>06/10 | S05<br>13/10 | S06<br>20/10 | S07<br>27/10 | S08<br>03/11 | S09<br>10/11 | S10<br>17/11 | S11<br>24/11 | S12<br>01/12 | S13<br>08/12 |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1.1** | Diseño y selección BOM | `██` | `██◆` | · | · | · | · | · | · | · | · | · | · | · |
| **1.2** | Montaje circuito y sensores | · | · | `██` | `██` | · | · | · | · | · | · | · | · | · |
| **1.3** | Lectura y calibración 4 vars | · | · | · | `██` | `██` | · | · | · | · | · | · | · | · |
| **1.4** | Alertas locales y seguridad | · | · | · | · | `▓▓` | `▓▓` | · | · | · | · | · | · | · |
| **2.1** | Transmisión MQTT + Offline | · | · | · | · | `██` | `██◆` | · | · | · | · | · | · | · |
| **2.2** | Backend recepción telemetría | · | · | · | · | · | `██` | `██` | · | · | · | · | · | · |
| **2.3** | Base de datos e historial | · | · | · | · | · | `▓▓` | `▓▓` | · | · | · | · | · | · |
| **3.1** | Preparación datos IA | · | · | · | `██` | `██` | · | `██` | · | · | · | · | · | · |
| **3.2** | Entrenamiento modelo IA | · | · | · | · | · | · | `██` | `██` | · | · | · | · | · |
| **3.3** | Evaluación y API inferencia | · | · | · | · | · | · | · | `██` | `██◆` | · | · | · | · |
| **4.1** | Diseño interfaz y estados | · | · | · | · | · | · | · | `▓▓` | `▓▓` | · | · | · | · |
| **4.2** | Gráficas, filtros y CSV | · | · | · | · | · | · | · | · | `██` | `██` | · | · | · |
| **4.3** | Umbrales y notif. remotas | · | · | · | · | · | · | · | · | · | `██` | `██` | · | · |
| **4.4** | Indicador salud motor RUL | · | · | · | · | · | · | · | · | · | `██` | `██` | · | · |
| **5.1** | Integración extremo a extremo | · | · | · | · | · | · | · | · | · | · | `██` | `██` | · |
| **5.2** | Pruebas QA/QC y rendimiento | · | · | · | · | · | · | · | · | · | · | `██` | `██◆` | · |
| **5.3** | Correcciones y validación | · | · | · | · | · | · | · | · | · | · | · | `██` | `██` |
| **6.1** | Planificación, EVM y riesgos | `▓▓` | `▓▓` | · | · | · | `▓▓` | · | · | `▓▓` | · | `▓▓` | · | `▓▓` |
| **6.2** | Documentación y manuales | · | `▓▓` | · | · | · | · | `▓▓` | · | · | · | `██` | `██` | `██` |
| **6.3** | Repositorio, sustentación y cierre | `▓▓` | · | · | · | · | · | · | · | · | · | · | `██` | `██◆` |

---

## 5. Distribución Temporal del Presupuesto — Valor Planificado Semanal (PV / Curva S)

La siguiente tabla prorratea el **BAC (\$5.600.000 COP)** a lo largo de las 13 semanas conforme al peso programado de cada paquete de trabajo, constituyendo la **Línea Base de Medición del Desempeño (PMB)** utilizada en [07_Seguimiento_Semanal_EVM.md](./07_Seguimiento_Semanal_EVM.md):

| Semana | Fechas | Sprint | Paquetes Activos Principales | PV Semanal (COP) | PV Acumulado (COP) | % Avance Planificado |
| :---: | :---: | :---: | :--- | :---: | :---: | :---: |
| **S01** | `15/09 – 21/09` | Sprint 1 | `1.1` (50 %), `6.1` (30 %), `6.3` (10 %) | \$236.000 | \$236.000 | 4,21 % |
| **S02** | `22/09 – 28/09` | Sprint 1 | `1.1` (50 %), `6.1` (20 %), `6.2` (15 %) — **Hito 1** | \$238.000 | \$474.000 | 8,46 % |
| **S03** | `29/09 – 05/10` | Sprint 2 | `1.2` (60 % incl. compra BOM principal) | \$456.000 | \$930.000 | 16,61 % |
| **S04** | `06/10 – 12/10` | Sprint 2 | `1.2` (40 %), `1.3` (50 %), `3.1` (25 %) | \$634.000 | \$1.564.000 | 27,93 % |
| **S05** | `13/10 – 19/10` | Sprint 3 | `1.3` (50 %), `1.4` (50 %), `2.1` (50 %), `3.1` (25 %) | \$570.000 | \$2.134.000 | 38,11 % |
| **S06** | `20/10 – 26/10` | Sprint 3 | `1.4` (50 %), `2.1` (50 %), `2.2` (60 %), `2.3` (40 %), `6.1` (15 %) — **Hito 2** | \$477.000 | \$2.611.000 | 46,63 % |
| **S07** | `27/10 – 02/11` | Sprint 4 | `2.2` (40 %), `2.3` (60 %), `3.1` (50 %), `3.2` (40 %), `6.2` (15 %) | \$654.000 | \$3.265.000 | 58,30 % |
| **S08** | `03/11 – 09/11` | Sprint 4 | `3.2` (60 %), `3.3` (40 %), `4.1` (50 %) | \$532.000 | \$3.797.000 | 67,80 % |
| **S09** | `10/11 – 16/11` | Sprint 5 | `3.3` (60 %), `4.1` (50 %), `4.2` (50 %), `6.1` (15 %) — **Hito 3** | \$449.000 | \$4.246.000 | 75,82 % |
| **S10** | `17/11 – 23/11` | Sprint 5 | `4.2` (50 %), `4.3` (60 %), `4.4` (50 %) | \$390.000 | \$4.636.000 | 82,79 % |
| **S11** | `24/11 – 30/11` | Sprint 6 | `4.3` (40 %), `4.4` (50 %), `5.1` (70 %), `5.2` (30 %), `6.1` (10 %), `6.2` (25 %) | \$448.000 | \$5.084.000 | 90,79 % |
| **S12** | `01/12 – 07/12` | Sprint 6 | `5.1` (30 %), `5.2` (70 %), `5.3` (60 %), `6.2` (25 %), `6.3` (20 %) — **Hito 4** | \$324.000 | \$5.408.000 | 96,57 % |
| **S13** | `08/12 – 15/12` | Cierre | `5.3` (40 %), `6.1` (10 %), `6.2` (20 %), `6.3` (70 %) — **Hito 5** | \$192.000 | **\$5.600.000** | **100,00 %** |

### Curva S Planificada (Valor Planificado Acumulado en Miles de COP)

```mermaid
xychart-beta
    title "Curva S Base - Valor Planificado Acumulado PV (Miles de COP)"
    x-axis ["S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09", "S10", "S11", "S12", "S13"]
    y-axis "Miles de COP" 0 --> 6000
    line [236, 474, 930, 1564, 2134, 2611, 3265, 3797, 4246, 4636, 5084, 5408, 5600]
```
