# Paquete Documental Técnico y Manuales de Operación (`EDT 6.2`)

> **Proyecto:** Sistema IoT Inteligente para el Monitoreo y Mantenimiento Predictivo de Motores Eléctricos (`PI2-GP-2026-8S`)  
> **Universidad del Valle** · Escuela de Ingeniería de Sistemas y Computación · Equipo **`merge-conflicts`**  
> **Navegación Rápida:** [Inicio del Repositorio (`../README.md`)](../README.md) · [Contratos Maestros (`../contracts/schemas.md`)](../contracts/schemas.md) · [Suite PMI (`../DOCUMENTOS_GESTION_PROYECTOS/`)](../DOCUMENTOS_GESTION_PROYECTOS/01_Acta_de_Constitucion.md) · [Reporte de Pruebas E2E (`../tests/REPORT.md`)](../tests/REPORT.md)

---

## Propósito del Paquete `6.2`

De acuerdo con el Diccionario de la EDT ([`02_EDT_y_Alcance.md`](../DOCUMENTOS_GESTION_PROYECTOS/02_EDT_y_Alcance.md) §7.6) y la mitigación del riesgo documental `R16`, esta carpeta reúne los manuales técnicos y operativos para que cualquier tercero técnico, evaluador académico o jefe de mantenimiento pueda **comprender la arquitectura, desplegar la plataforma desde cero (con o sin Docker), flashear el nodo `ESP32`, ejecutar la matriz de pruebas de calidad y operar el Dashboard Web**.

---

## Índice de Manuales (`docs/`)

| Código | Manual | Audiencia Principal | Contenido Clave |
| :---: | :--- | :--- | :--- |
| **01** | [**Manual de Arquitectura del Sistema**](./01_Manual_de_Arquitectura.md) | Arquitectos de software, desarrolladores IoT/IA y jurado técnico (`S01`) | Diagramas de componentes y secuencia en Mermaid, flujo extremo a extremo, contratos JSON, modelo entidad-relación (SQLite WAL / PostgreSQL), catálogo de tópicos MQTT, mapa de puertos y diseño eléctrico `ESP32`. |
| **02** | [**Guía de Instalación, Despliegue y Ejecución**](./02_Guia_de_Instalacion_y_Ejecucion.md) | Ingenieros de integración, QA y laboratoristas (`S05`, `S06`, `S09`) | Despliegue reproducible con Docker Compose y ejecución nativa en Windows PowerShell (`start_dev.ps1`) / Linux-macOS (`start_dev.sh`), variables de entorno, entrenamiento reproducible del modelo IA (`SEED=42`), semilla de 7 días, compilación/flasheo del firmware con PlatformIO, ejecución de `pytest` y guía de resolución de problemas (*troubleshooting*). |
| **03** | [**Manual de Usuario y Guion de Sustentación**](./03_Manual_de_Usuario.md) | Jefes de mantenimiento (`S07`), operarios de planta (`S08`), PO y docentes (`S01`, `S02`) | Recorrido detallado por las 4 vistas del Dashboard y la Consola del Gemelo Digital `ESP32`, interpretación de clases de falla y semáforo de salud/RUL, gestión de umbrales y alertas anti-spam, exportación CSV, guion paso a paso para la demostración en vivo (**Hito 5**) y lista obligatoria de seguridad eléctrica/mecánica (`R13`). |
| **04** | [**Integración Real MQTT con ESP32 (`WeMos D1 R32`)**](./04_Integracion_MQTT_ESP32.md) | Ingenieros IoT/SCADA, integradores de hardware y evaluadores técnicos (`S01`, `S05`, `S06`) | Arquitectura de adquisición pura en `ESP32` (`DS18B20` + `ADXL345` + `HALL`), tópicos y payloads JSON exactos (`motores/motor_01/*`), remoción de gravedad `1g` + FFT, honestidad de IA de 3 sensores, pruebas pre-hardware con `mqtt_test_publisher.py`, cableado/flasheo de `WeMos D1 R32` e inventario completo de archivos modificados/creados. |

---

## Mapa de Trazabilidad con Entregables y Calidad

```mermaid
flowchart LR
    C["contracts/schemas.md<br/>(Fuente de Verdad R05)"] --> M1["01. Manual de Arquitectura<br/>(Componentes, BD, MQTT, API)"]
    P["firmware/PINOUT_AND_SAFETY.md<br/>(Pines GPIO y Seguridad R01/R13)"] --> M2["02. Guía de Instalación y Ejecución<br/>(Docker, Nativo, PlatformIO, Tests)"]
    Q["06_Plan_de_Calidad.md<br/>(CP-01..12 · MQ-01..09)"] --> R["tests/REPORT.md<br/>(Evidencia Automatizada y Visual)"]
    M1 & M2 & R --> M3["03. Manual de Usuario<br/>(Operación Planta + Guion Hito 5)"]
```
