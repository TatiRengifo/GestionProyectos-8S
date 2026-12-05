# 02. Gestión de Interesados, Alcance y Estructura de Desglose del Trabajo (EDT)

> **Navegación:** [Inicio (README)](../README.md) · [01. Acta](./01_Acta_de_Constitucion.md) · **02. EDT y Alcance** · [03. Estimación y Costos](./03_Estimacion_y_Costos.md) · [04. Cronograma](./04_Cronograma.md) · [05. Gestión de Riesgos](./05_Plan_Gestion_de_Riesgos.md) · [06. Plan de Calidad](./06_Plan_de_Calidad.md) · [07. Seguimiento EVM](./07_Seguimiento_Semanal_EVM.md)

---

## 1. Registro de Interesados (Stakeholders)

| # | Interesado y Rol | Tipo | ¿Qué espera del proyecto? | ¿Qué aporta? | Canal de comunicación |
| :---: | :--- | :---: | :--- | :--- | :--- |
| **S01** | **Docente de Proyecto Integrador II** (Patrocinador técnico) | Interno / Evaluador | Prototipo funcional, seguro y técnicamente sólido en hardware, IoT e IA. | Criterio arquitectónico, revisión de prototipos y aval técnico. | Correo institucional y revisiones de hito. |
| **S02** | **Docente de Gestión de Proyectos** (Patrocinador metodológico) | Interno / Evaluador | Cumplimiento riguroso de alcance, cronograma, costos, calidad, riesgos y EVM. | Lineamientos PMI/Scrum, retroalimentación metodológica y auditoría. | Correo institucional, entregas y sustentación. |
| **S03** | **Yulieth Tatiana Rengifo** (Project Manager & Hardware) | Equipo | Cumplir hitos sin desviaciones críticas de cronograma ni presupuesto. | Planificación, gestión de riesgos, seguimiento EVM y diseño de hardware. | Reuniones semanales, GitHub y canal interno. |
| **S04** | **Carlos Manuel Arango** (Product Owner & Analista UI/QA) | Equipo | Que el producto genere valor claro para mantenimiento y cumpla criterios de aceptación. | Priorización del backlog, elicitación con usuarios, validación UI y pruebas de aceptación. | Ceremonias Scrum, GitHub y sesiones con usuario. |
| **S05** | **Juan José Valencia Jiménez** (Scrum Master & Líder IoT/Web) | Equipo | Integración fluida y baja latencia entre sensores, broker MQTT, backend y dashboard. | Facilitación ágil, firmware ESP32, arquitectura backend/BD y desarrollo frontend. | Daily/reuniones técnicas y repositorio Git. |
| **S06** | **Pedro José López Quiroz** (Líder IA, Datos y Pruebas) | Equipo | Datos limpios y modelo predictivo reproducible con accuracy >= 88 %. | Preprocesamiento de señales, entrenamiento de IA, API de inferencia y plan de pruebas. | Reuniones técnicas, notebooks y repositorio Git. |
| **S07** | **Jefes de mantenimiento** (Cliente / Usuario principal) | Externo | Visibilidad remota del estado del motor, alertas tempranas confiables e historial claro. | Conocimiento del dominio, modos de falla frecuentes y validación de usabilidad. | Entrevistas semiestructuradas y pruebas de validación. |
| **S08** | **Operarios y técnicos de planta** (Usuarios finales) | Externo | Alarmas locales inmediatas e interfaz comprensible sin jerga compleja de IA. | Retroalimentación operativa en piso y casos borde de desconexión o ruido. | Demostraciones guiadas y entrevistas breves. |
| **S09** | **Monitores y laboratoristas de electrónica** | Interno | Uso seguro del banco de pruebas, respeto de horarios y cuidado de instrumentos. | Préstamo de osciloscopio/multímetro/tacómetro y supervisión de seguridad eléctrica. | Solicitud previa de reserva de laboratorio. |
| **S10** | **Proveedores de componentes electrónicos** | Externo | Especificación clara de referencias y pago oportuno. | Suministro de ESP32, sensores, motor de prueba, fuente y elementos de protección. | Cotización directa en tiendas locales y en línea. |

---

## 2. Matriz de Poder e Interés y Estrategia de Gestión

### 2.1 Clasificación por Cuadrantes

| Cuadrante | Nivel de Poder | Nivel de Interés | Interesados ubicados | Estrategia de gestión |
| :--- | :---: | :---: | :--- | :--- |
| **I. Gestionar de cerca** | **Alto** | **Alto** | • Docente Proyecto Integrador II (`S01`)<br>• Docente Gestión de Proyectos (`S02`)<br>• Gerente del Proyecto (`S03`)<br>• Product Owner y Equipo núcleo (`S04`–`S06`) | Comunicación activa semanal, revisiones de avance por sprint, validación temprana de entregables y consulta obligatoria ante cambios de línea base. |
| **II. Mantener satisfechos** | **Alto** | **Bajo / Medio** | • Monitores y laboratoristas de electrónica (`S09`) | Reservar espacios y equipos con anticipación, cumplir estrictamente los protocolos de seguridad eléctrica/mecánica y entregar puestos de trabajo en orden. |
| **III. Mantener informados** | **Bajo / Medio** | **Alto** | • Jefes de mantenimiento (`S07`)<br>• Operarios y técnicos de campo (`S08`) | Involucrar en entrevistas de elicitación y pruebas de usabilidad del dashboard/alertas; presentar prototipos incrementales en lenguaje claro de mantenimiento. |
| **IV. Monitorear** | **Bajo** | **Bajo** | • Proveedores de componentes electrónicos (`S10`) | Verificar stock y hojas de datos antes de comprar (`R01`, `R11`) e identificar proveedores alternativos para componentes críticos. |

### 2.2 Expectativas Críticas Acordadas
- **Evaluación técnica (`S01`):** *"El proyecto es exitoso si mide de forma confiable las cuatro variables físicas del motor, las transmite en tiempo real y demuestra clasificación automática de anomalías con IA"*.
- **Evaluación de gestión (`S02`):** *"El proyecto es exitoso si existe trazabilidad completa entre Acta, EDT, Estimación, Cronograma, Riesgos, Calidad y control semanal por Valor Ganado (EVM)"*.
- **Usuario de mantenimiento (`S07`):** *"El sistema aporta valor real si permite vigilar temperatura, vibración, corriente y RPM sin estar junto al motor, alerta a tiempo sin falsos positivos constantes y conserva el historial"*.

---

## 3. Roles y Responsabilidades del Equipo (Marco Híbrido PMI + Scrum)

| Rol | Integrante asignado | Responsabilidades principales |
| :--- | :--- | :--- |
| **Project Manager (PM)** | Yulieth Tatiana Rengifo | Liderar la planificación PMI, controlar cronograma, presupuesto (BAC) y EVM semanal, coordinar el registro de riesgos y co-ejecutar el entregable de hardware y calibración. |
| **Product Owner (PO)** | Carlos Manuel Arango | Representar la voz del jefe de mantenimiento/operario, gestionar y priorizar el Product Backlog, liderar la elicitación, validar criterios de aceptación y apoyar el diseño/validación de UI. |
| **Scrum Master (SM)** | Juan José Valencia Jiménez | Facilitar ceremonias ágiles, remover impedimentos técnicos de integración y liderar la implementación de telemetría IoT (ESP32/MQTT), backend, base de datos y dashboard web. |
| **Líder de IA, Datos y QA** | Pedro José López Quiroz | Diseñar el pipeline de datos de sensores, entrenar y validar el modelo predictivo (>= 88 %), exponer la API de inferencia y liderar la ejecución del Plan de Calidad y pruebas integrales. |

---

## 4. Elicitación de Requisitos

### 4.1 Guía de Entrevista Aplicada al Dominio
1. **Proceso actual:** ¿Cómo supervisan hoy los motores eléctricos, qué variables revisan y cada cuánto intervienen el equipo?
2. **Puntos de dolor:** ¿Cuáles fallas ocurren con mayor frecuencia (rodamientos, temperatura, sobrecarga, desbalance) y qué impacto operativo tienen las paradas imprevistas?
3. **Visión futura:** ¿Qué indicadores necesita ver en pantalla y qué datos debe traer una alerta remota para tomar una decisión rápida?
4. **Casos borde:** ¿Cómo debe responder el prototipo si cae el Wi-Fi de la planta o si un sensor se desconecta o entrega lecturas atípicas?

### 4.2 Acta Consolidada de Elicitación
- **Perfil validado:** Responsable / técnico de mantenimiento en talleres de maquinado y laboratorios electromecánicos universitarios.
- **Modalidad y duración:** Sesión semiestructurada de levantamiento y validación de prototipo de baja fidelidad (25 minutos).
- **Puntos de dolor confirmados:**
  - Predominio de mantenimiento reactivo o inspecciones subjetivas por tacto/ruido cuando el daño mecánico o térmico ya es severo.
  - Ausencia de registro histórico objetivo para comparar el deterioro gradual de vibración o consumo de corriente.
  - Desconexiones intermitentes de red inalámbrica en zonas con maquinaria eléctrica.
- **Requisitos latentes incorporados al alcance:**
  - Las alertas remotas deben incluir identificación del motor, variable fuera de rango, valor medido, severidad y hora exacta, con ventana anti-repetición (`HU-03`).
  - Los umbrales operativos deben poder ajustarse desde la web sin reprogramar el microcontrolador (`HU-05`).
  - El nodo IoT debe contar con alerta local autónoma (`HU-02`) y búfer local de al menos 30 minutos ante caídas de red (`HU-08`).
  - El diagnóstico de IA debe traducirse en una clase comprensible y un porcentaje de salud del motor (`HU-04`, `HU-07`).

---

## 5. Especificación de Historias de Usuario y Product Backlog

### 5.1 Historias de Usuario con Criterios Gherkin

#### HU-01: Monitoreo multivariable en tiempo real
- **Como** jefe de mantenimiento, **quiero** visualizar en un dashboard la temperatura, vibración, corriente y velocidad (RPM) del motor, **para** conocer su estado de operación oportunamente.
- **Criterios de aceptación:**
  1. **Dado** que el nodo IoT está energizado y conectado al broker, **cuando** publica una nueva trama de telemetría, **entonces** el dashboard actualiza las 4 variables con latencia extremo a extremo < 2 s.
  2. **Dado** que existen lecturas válidas, **cuando** el usuario abre la vista principal, **entonces** cada variable muestra su valor numérico, unidad física (`°C`, `g` o `mm/s`, `A`, `RPM`) y gráfica de tendencia reciente.
  3. **Dado** que un sensor o el nodo deja de reportar datos por más de 5 s, **cuando** expira el tiempo de vida de la lectura, **entonces** la interfaz marca el estado como *Desconectado / Dato no disponible* en lugar de mostrar el último valor como vigente.

#### HU-02: Alertas locales autónomas (sonoras y visuales)
- **Como** operario de planta, **quiero** recibir una alerta sonora y luminosa en el equipo cuando una variable supere su umbral crítico, **para** reaccionar de inmediato sin mirar una pantalla.
- **Criterios de aceptación:**
  1. **Dado** que el motor está en operación, **cuando** cualquier variable supera el umbral crítico, **entonces** el buzzer y el LED rojo se activan en < 2 s.
  2. **Dado** que se configuran niveles de advertencia y crítico, **cuando** la lectura entra en zona preventiva vs. crítica, **entonces** los indicadores LED diferencian claramente ambos estados (amarillo vs. rojo + buzzer).
  3. **Dado** que se interrumpe la red Wi-Fi, **cuando** ocurre un exceso de umbral crítico, **entonces** la alarma física local se dispara normalmente desde el firmware sin depender de Internet.

#### HU-03: Notificaciones remotas de anomalías
- **Como** jefe de mantenimiento, **quiero** recibir notificaciones remotas ante una anomalía crítica o predictiva, **para** enterarme de fallas incipientes estando fuera del taller.
- **Criterios de aceptación:**
  1. **Dado** que el backend detecta una condición de alerta y hay salida a red, **cuando** se registra el evento, **entonces** despacha la notificación en < 10 s.
  2. **Dado** que se envía la notificación, **cuando** llega al destinatario, **entonces** detalla identificador del motor, variable o falla clasificada, valor registrado y estampa de tiempo.
  3. **Dado** que la misma anomalía persiste de forma continua, **cuando** ocurren lecturas sucesivas dentro de la ventana de enfriamiento configurada (p. ej. 5 min), **entonces** el sistema suprime notificaciones duplicadas y conserva la trazabilidad en base de datos.

#### HU-04: Clasificación automática de fallas mediante IA
- **Como** ingeniero de mantenimiento, **quiero** que el sistema clasifique automáticamente el tipo de falla del motor, **para** orientar la inspección técnica específica.
- **Criterios de aceptación:**
  1. **Dado** el conjunto de prueba etiquetado e independiente del entrenamiento, **cuando** se evalúa el modelo predictivo, **entonces** obtiene un *accuracy* global >= 88 % diferenciando operación normal, desbalance, sobrecalentamiento, sobrecarga y desgaste de rodamiento.
  2. **Dado** un vector multivariable válido recibido en producción, **cuando** el servicio de inferencia responde, **entonces** el dashboard presenta la categoría predicha junto con su probabilidad/confianza (`%`).
  3. **Dado** un vector incompleto o corrupto, **cuando** se solicita inferencia, **entonces** la API rechaza la predicción con código controlado e informa *Diagnóstico no disponible*.

#### HU-05: Configuración dinámica de umbrales operativos
- **Como** jefe de mantenimiento, **quiero** ajustar desde el dashboard los umbrales de advertencia y críticos de temperatura, vibración, corriente y RPM, **para** adaptarlos a las características nominales del motor.
- **Criterios de aceptación:**
  1. **Dado** que el usuario edita los umbrales con valores válidos, **cuando** guarda los cambios, **entonces** estos persisten en base de datos y se sincronizan hacia el nodo IoT en < 5 s sin reiniciar el dispositivo.
  2. **Dado** que el usuario ingresa valores fuera de rango físico o con umbral crítico menor al de advertencia, **cuando** intenta guardar, **entonces** la interfaz bloquea el envío y explica la regla incumplida.

#### HU-06: Consulta y exportación de historial (CSV)
- **Como** analista de mantenimiento, **quiero** filtrar el historial de telemetría y alertas por fechas y variables y exportarlo a CSV, **para** analizar tendencias y documentar intervenciones.
- **Criterios de aceptación:**
  1. **Dado** que existen registros históricos en la base de datos, **cuando** el usuario filtra por rango de fechas, variable o tipo de evento, **entonces** la vista retorna únicamente los registros coincidentes ordenados cronológicamente.
  2. **Dado** un resultado filtrado activo, **cuando** el usuario pulsa *Exportar CSV*, **entonces** se descarga un archivo bien formado con encabezados, unidades y marcas temporales ISO.
  3. **Dado** un rango sin registros, **cuando** se ejecuta la búsqueda, **entonces** la interfaz informa explícitamente *Sin registros para los criterios seleccionados*.

#### HU-07: Indicador de salud del motor y tendencia (RUL aproximado)
- **Como** jefe de mantenimiento, **quiero** observar un índice porcentual de salud del motor y su evolución reciente, **para** anticipar el mantenimiento preventivo.
- **Criterios de aceptación:**
  1. **Dado** el resultado continuo de inferencia y desviación respecto a la línea base nominal, **cuando** se procesa una ventana temporal, **entonces** el sistema calcula un índice de salud (0–100 %) categorizado en verde (80–100 %), amarillo (50–79 %) o rojo (< 50 %).
  2. **Dado** el registro histórico acumulado, **cuando** el usuario consulta el panel de salud, **entonces** visualiza la curva de degradación/salud de los últimos 7 días.

#### HU-08: Almacenamiento temporal offline y resincronización
- **Como** técnico de campo, **quiero** que el nodo IoT guarde lecturas localmente durante cortes de Wi-Fi y las sincronice al reconectarse, **para** evitar vacíos de información crítica.
- **Criterios de aceptación:**
  1. **Dado** que se pierde la conexión con el broker/servidor, **cuando** el ESP32 continúa muestreando sensores, **entonces** almacena en memoria local no volátil al menos 30 minutos continuos de telemetría y eventos críticos.
  2. **Dado** que se restablece la conectividad Wi-Fi, **cuando** el nodo reconecta con el backend, **entonces** transmite el lote pendiente respetando su marca temporal original sin duplicar registros.

### 5.2 Product Backlog Priorizado (MoSCoW y Puntos de Historia)

| Orden | ID | Historia resumida | Prioridad MoSCoW | Story Points (Fibonacci) | Paquetes EDT asociados |
| :---: | :---: | :--- | :---: | :---: | :---: |
| 1 | **HU-01** | Monitoreo multivariable en tiempo real (< 2 s) | *Must have* | 8 SP | `1.1`, `1.2`, `1.3`, `2.1`, `2.2`, `4.1` |
| 2 | **HU-02** | Alertas locales autónomas por buzzer y LED | *Must have* | 5 SP | `1.4` |
| 3 | **HU-04** | Clasificación inteligente de fallas con IA (>= 88 %) | *Must have* | 13 SP | `3.1`, `3.2`, `3.3` |
| 4 | **HU-08** | Búfer local offline (>= 30 min) y resincronización | *Should have* | 8 SP | `2.1`, `2.2` |
| 5 | **HU-03** | Notificaciones remotas con control anti-spam | *Should have* | 5 SP | `4.3` |
| 6 | **HU-05** | Configuración dinámica de umbrales desde web | *Should have* | 5 SP | `4.3` |
| 7 | **HU-06** | Consulta filtrada de historial y exportación CSV | *Should have* | 5 SP | `2.3`, `4.2` |
| 8 | **HU-07** | Indicador porcentual de salud del motor y tendencia 7d | *Should have* | 5 SP | `3.3`, `4.4` |
| — | **Total** | **8 Historias de Usuario comprometidas** | — | **54 SP** | **Cobertura funcional completa** |

> **Won't have (Excluido en esta iteración académica):** Integración con PLC/SCADA industriales, control lazo cerrado con variadores VFD, motores trifásicos de media/alta tensión y certificaciones RETIE/UL.

---

## 6. Estructura de Desglose del Trabajo (EDT / WBS)

### 6.1 Nivel 1 — Cuentas de Control / Entregables Principales (Regla del 100 %)

| Código | Entregable de Nivel 1 | % Esfuerzo | Horas Base (de 240 h) | Presupuesto BAC Asignado |
| :---: | :--- | :---: | :---: | :---: |
| **1** | Prototipo de hardware y adquisición de datos | 25 % | 60 h | \$1.780.000 COP |
| **2** | Sistema de comunicación IoT y almacenamiento | 15 % | 36 h | \$720.000 COP |
| **3** | Modelo de inteligencia artificial para detectar anomalías | 20 % | 48 h | \$1.180.000 COP |
| **4** | Dashboard web y sistema de alertas | 20 % | 48 h | \$960.000 COP |
| **5** | Integración, pruebas y validación del prototipo | 10 % | 24 h | \$480.000 COP |
| **6** | Gestión del proyecto y documentación final | 10 % | 24 h | \$480.000 COP |
| — | **Total Proyecto** | **100 %** | **240 h** *(+ 21 h prev. riesgos)* | **\$5.600.000 COP** |

### 6.2 Diagrama Jerárquico de la EDT (Mermaid)

```mermaid
flowchart TD
    ROOT["Monitoreo Inteligente de Motores Eléctricos (100% | 240h base | BAC $5.600.000)"]

    E1["1. Hardware y Adquisición (25% | 60h)"]
    E2["2. Comunicación IoT y BD (15% | 36h)"]
    E3["3. Modelo de IA (20% | 48h)"]
    E4["4. Dashboard y Alertas (20% | 48h)"]
    E5["5. Integración y Validación (10% | 24h)"]
    E6["6. Gestión y Documentación (10% | 24h)"]

    ROOT --> E1 & E2 & E3 & E4 & E5 & E6

    E1 --> P11["1.1 Diseño y selección (5% | 12h)"]
    E1 --> P12["1.2 Montaje circuito y sensores (8% | 19h)"]
    E1 --> P13["1.3 Lectura y calibración 4 vars (8% | 19h)"]
    E1 --> P14["1.4 Alertas locales y seguridad (4% | 10h)"]

    E2 --> P21["2.1 Transmisión MQTT/HTTP + Offline (6% | 14h)"]
    E2 --> P22["2.2 Backend receptor telemetría (4% | 10h)"]
    E2 --> P23["2.3 Base de datos e historial (5% | 12h)"]

    E3 --> P31["3.1 Preparación y etiquetado datos (6% | 14h)"]
    E3 --> P32["3.2 Entrenamiento modelo IA (8% | 20h)"]
    E3 --> P33["3.3 Evaluación y API inferencia (6% | 14h)"]

    E4 --> P41["4.1 Interfaz principal y estados (5% | 12h)"]
    E4 --> P42["4.2 Gráficas, filtros y CSV (6% | 14h)"]
    E4 --> P43["4.3 Umbrales y notif. remotas (6% | 15h)"]
    E4 --> P44["4.4 Indicador salud motor RUL (3% | 7h)"]

    E5 --> P51["5.1 Integración extremo a extremo (4% | 10h)"]
    E5 --> P52["5.2 Pruebas funcionales y rendim. (4% | 9h)"]
    E5 --> P53["5.3 Corrección errores y valid. (2% | 5h)"]

    E6 --> P61["6.1 Planificación, EVM y riesgos (3% | 7h)"]
    E6 --> P62["6.2 Documentación y manuales (4% | 10h)"]
    E6 --> P63["6.3 Repositorio, sustentación y cierre (3% | 7h)"]
```

<details>
<summary>Ver especificación equivalente en código PlantUML (<code>@startwbs</code>)</summary>

```plantuml
@startwbs
* Monitoreo inteligente de motores (100 %)
** 1. Hardware y adquisición de datos (25 %)
*** 1.1 Diseño y selección de componentes (5 %)
*** 1.2 Montaje del circuito y sensores (8 %)
*** 1.3 Lectura y calibración de cuatro variables (8 %)
*** 1.4 Alertas locales y prueba de seguridad (4 %)
** 2. Comunicación IoT y almacenamiento (15 %)
*** 2.1 Transmisión MQTT/HTTP y búfer offline (6 %)
*** 2.2 Backend y recepción de telemetría (4 %)
*** 2.3 Base de datos e historial (5 %)
** 3. Modelo de inteligencia artificial (20 %)
*** 3.1 Preparación y etiquetado de datos (6 %)
*** 3.2 Entrenamiento del modelo (8 %)
*** 3.3 Evaluación y servicio de inferencia (6 %)
** 4. Dashboard y alertas remotas (20 %)
*** 4.1 Diseño de interfaz y estado del motor (5 %)
*** 4.2 Gráficas, historial y filtros (6 %)
*** 4.3 Configuración de umbrales y notificaciones (6 %)
*** 4.4 Indicador de salud del motor (3 %)
** 5. Integración, pruebas y validación (10 %)
*** 5.1 Integración de componentes (4 %)
*** 5.2 Pruebas funcionales y de rendimiento (4 %)
*** 5.3 Corrección de errores y validación final (2 %)
** 6. Gestión y documentación (10 %)
*** 6.1 Planificación, seguimiento y riesgos (3 %)
*** 6.2 Documentación técnica y manuales (4 %)
*** 6.3 Repositorio, sustentación y cierre (3 %)
@endwbs
```

</details>

---

## 7. Diccionario Completo de la EDT (20 Paquetes de Trabajo)

### 7.1 Entregable 1 — Hardware y adquisición de datos (25 % · 60 h base · BAC \$1.780.000)

| Código | Paquete de trabajo | Descripción y entregable verificable | Horas (Base + Mit.) | Responsable (A) / Ejecutores (R) | Criterios de aceptación |
| :---: | :--- | :--- | :---: | :--- | :--- |
| **1.1** | Diseño y selección de componentes | Definir arquitectura electrónica, matriz de compatibilidad eléctrica (`R01`), esquema de conexiones y lista de materiales (BOM). | 12 h + 6 h (`R01`) | **A:** Yulieth Rengifo<br>**R:** Yulieth Rengifo, Juan Valencia | Esquema eléctrico revisado sin conflictos de tensión (3.3V/5V/12V); BOM costeada y validada antes de compra. |
| **1.2** | Montaje del circuito y sensores | Adquirir componentes (\$380.000 BOM) y ensamblar ESP32, sensores de vibración, temperatura, corriente, RPM y protecciones físicas. | 19 h | **A:** Yulieth Rengifo<br>**R:** Yulieth Rengifo, Juan Valencia | Circuito montado conforme al plano, energización estable sin caídas de tensión ni sobrecalentamiento y resguardo mecánico instalado. |
| **1.3** | Lectura y calibración de cuatro variables | Programar muestreo de las 4 variables en el microcontrolador, aplicar filtrado básico y contrastar contra instrumentos patrón (`R02`). | 19 h + 4 h (`R02`) | **A:** Yulieth Rengifo<br>**R:** Yulieth Rengifo, Juan Valencia | Las 4 variables se leen simultáneamente con unidades físicas correctas y error relativo dentro de las tolerancias del Plan de Calidad. |
| **1.4** | Alertas locales y prueba de seguridad | Integrar buzzer y LEDs de estado (normal, advertencia, crítico) con lógica autónoma en firmware y ejecutar protocolo de seguridad. | 10 h | **A:** Yulieth Rengifo<br>**R:** Yulieth Rengifo, Carlos Arango | Activación local < 2 s al cruzar umbral, operación comprobada con Wi-Fi apagado (`HU-02`) y checklist de seguridad aprobado. |

### 7.2 Entregable 2 — Comunicación IoT y almacenamiento (15 % · 36 h base · BAC \$720.000)

| Código | Paquete de trabajo | Descripción y entregable verificable | Horas (Base + Mit.) | Responsable (A) / Ejecutores (R) | Criterios de aceptación |
| :---: | :--- | :--- | :---: | :--- | :--- |
| **2.1** | Transmisión MQTT/HTTP y búfer offline | Implementar cliente MQTT/HTTP en ESP32 con contrato JSON estandarizado y cola circular en flash local (>= 30 min) para desconexiones. | 14 h | **A:** Juan Valencia<br>**R:** Juan Valencia | Latencia de publicación < 2 s (`HU-01`) y reenvío cronológico íntegro tras simular caída de red de 30 minutos (`HU-08`). |
| **2.2** | Backend y recepción de telemetría | Construir servicio backend suscriptor/API que valide esquemas de tramas entrantes, gestione umbrales y enrute datos hacia BD e IA. | 10 h | **A:** Juan Valencia<br>**R:** Juan Valencia, Pedro López | Recepción continua sin bloqueos; tramas corruptas o incompletas se rechazan con log de error sin detener el servicio (`R05`). |
| **2.3** | Base de datos e historial | Diseñar e implementar el modelo relacional/series de tiempo para lecturas crudas, predicciones, alertas y configuración de umbrales. | 12 h | **A:** Juan Valencia<br>**R:** Juan Valencia, Pedro López | Escrituras sin pérdida ni duplicidad de registros (`R07`); consultas por rango de fechas y tipo de evento responden en < 1,5 s. |

### 7.3 Entregable 3 — Modelo de inteligencia artificial (20 % · 48 h base · BAC \$1.180.000)

| Código | Paquete de trabajo | Descripción y entregable verificable | Horas (Base + Mit.) | Responsable (A) / Ejecutores (R) | Criterios de aceptación |
| :---: | :--- | :--- | :---: | :--- | :--- |
| **3.1** | Preparación y etiquetado de datos | Recolectar señales de banco y datasets de referencia (`R03`), limpiar valores atípicos, extraer características y particionar train/val/test sin fuga de datos. | 14 h + 6 h (`R03`) | **A:** Pedro López<br>**R:** Pedro López | Dataset versionado y balanceado que cubre estado normal y las 4 clases de falla previstas, con partición reproducible documentada. |
| **3.2** | Entrenamiento del modelo de IA | Entrenar línea base y clasificadores candidatos (`R04`), optimizar hiperparámetros y seleccionar el mejor modelo serializado. | 20 h + 5 h (`R04`) | **A:** Pedro López<br>**R:** Pedro López | Modelo reproducible con métricas documentadas (matriz de confusión, F1 por clase y **accuracy global >= 88 %** en test, `HU-04`). |
| **3.3** | Evaluación y servicio de inferencia | Empaquetar el modelo en una API REST ligera que retorne clase detectada, nivel de confianza e índice porcentual de salud del motor. | 14 h | **A:** Pedro López<br>**R:** Pedro López, Juan Valencia | Endpoint responde en < 300 ms por ventana de inferencia, entrega clase + confianza + % salud y maneja entradas inválidas de forma segura. |

### 7.4 Entregable 4 — Dashboard y alertas remotas (20 % · 48 h base · BAC \$960.000)

| Código | Paquete de trabajo | Descripción y entregable verificable | Horas (Base + Mit.) | Responsable (A) / Ejecutores (R) | Criterios de aceptación |
| :---: | :--- | :--- | :---: | :--- | :--- |
| **4.1** | Diseño de interfaz y estado del motor | Desarrollar vista principal responsiva con tarjetas de las 4 variables, unidades, estado encendido/apagado/desconectado y diagnóstico IA. | 12 h | **A:** Juan Valencia<br>**R:** Juan Valencia, Carlos Arango | Visualización en tiempo real (< 2 s) validada por PO y comprensible sin jerga técnica excesiva (`HU-01`, `HU-04`). |
| **4.2** | Gráficas, historial, filtros y exportación | Implementar gráficas de series de tiempo, tabla de eventos con filtros combinados (fecha, variable, anomalía) y descarga en CSV. | 14 h | **A:** Carlos Arango<br>**R:** Juan Valencia, Carlos Arango | Filtros exactos, exportación CSV íntegra y mensajes claros cuando una consulta no arroja datos (`HU-06`). |
| **4.3** | Configuración de umbrales y notificaciones | Construir formulario validado de umbrales con propagación al firmware e integrar despacho de notificaciones remotas con ventana anti-spam. | 15 h | **A:** Juan Valencia<br>**R:** Juan Valencia, Carlos Arango | Umbrales aplicados en < 5 s sin reinicio (`HU-05`) y notificación remota entregada en < 10 s sin duplicados en ventana activa (`HU-03`). |
| **4.4** | Indicador de salud del motor (RUL) | Desarrollar componente visual tipo velocímetro/semáforo (0–100 %) y gráfica de evolución de salud de los últimos 7 días. | 7 h | **A:** Pedro López<br>**R:** Pedro López, Carlos Arango | Semáforo verde/amarillo/rojo sincronizado con cada inferencia y curva histórica de 7 días renderizada correctamente (`HU-07`). |

### 7.5 Entregable 5 — Integración, pruebas y validación (10 % · 24 h base · BAC \$480.000)

| Código | Paquete de trabajo | Descripción y entregable verificable | Horas (Base + Mit.) | Responsable (A) / Ejecutores (R) | Criterios de aceptación |
| :---: | :--- | :--- | :---: | :--- | :--- |
| **5.1** | Integración de componentes | Conectar en flujo continuo el motor sensorizado, ESP32, broker/backend, BD, microservicio de IA y dashboard web. | 10 h | **A:** Juan Valencia<br>**R:** Juan Valencia, Pedro López, Yulieth Rengifo | Flujo extremo a extremo operativo en banco de laboratorio sin intervención manual entre capas. |
| **5.2** | Pruebas funcionales y de rendimiento | Ejecutar matriz de pruebas del Plan de Calidad: precisión de sensores, latencias, desconexión Wi-Fi, carga de mensajes y métricas de IA. | 9 h | **A:** Pedro López<br>**R:** Pedro López, Carlos Arango | Informe de pruebas firmado con el 100 % de los criterios de aceptación de `HU-01` a `HU-08` evaluados y evidenciados. |
| **5.3** | Corrección de errores y validación final | Resolver defectos detectados en pruebas integrales y realizar sesión de validación de usabilidad con perfil de mantenimiento. | 5 h | **A:** Carlos Arango<br>**R:** Juan Valencia, Pedro López, Carlos Arango | Cero defectos críticos/bloqueantes abiertos y acta de conformidad de validación funcional con usuario/PO. |

### 7.6 Entregable 6 — Gestión y documentación (10 % · 24 h base · BAC \$480.000)

| Código | Paquete de trabajo | Descripción y entregable verificable | Horas (Base + Mit.) | Responsable (A) / Ejecutores (R) | Criterios de aceptación |
| :---: | :--- | :--- | :---: :---: | :--- | :--- |
| **6.1** | Planificación, seguimiento y riesgos | Elaborar y mantener Acta, EDT, Estimación, Cronograma, Plan de Calidad, Registro de Riesgos y cortes semanales de Valor Ganado (EVM). | 7 h | **A:** Yulieth Rengifo<br>**R:** Yulieth Rengifo, Carlos Arango | Suite documental coherente al 100 %, indicadores EVM calculados semanalmente y riesgos monitoreados. |
| **6.2** | Documentación técnica y manuales | Redactar manual de arquitectura, guía de montaje/instalación reproducible y manual de operación del dashboard para el usuario final. | 10 h | **A:** Yulieth Rengifo<br>**R:** Todos los integrantes | Un tercero técnico puede desplegar y probar el sistema siguiendo únicamente los manuales y diagramas entregados. |
| **6.3** | Repositorio, sustentación y cierre | Organizar e indexar repositorios en GitHub, preparar demostración en vivo, diapositivas de sustentación y lecciones aprendidas de cierre. | 7 h | **A:** Yulieth Rengifo<br>**R:** Todos los integrantes | Repositorio limpio e indexado, sustentación ejecutada dentro del tiempo asignado y cierre administrativo completado. |

---

## 8. Estructura Organizacional (OBS) y Matriz RACI

### 8.1 Estructura de Desglose de la Organización (OBS)

```mermaid
flowchart TD
    SP["Patrocinio Académico<br/>Docentes Gestión de Proyectos & Proyecto Integrador II"]
    PM["Gerencia del Proyecto (PM)<br/>Yulieth Tatiana Rengifo"]
    SP --> PM

    C_HW["Célula Hardware y Seguridad<br/>Líder: Yulieth Tatiana Rengifo<br/>Apoyo: Juan José Valencia"]
    C_IOT["Célula IoT, Backend y Web (SM)<br/>Líder: Juan José Valencia<br/>Apoyo: Carlos Manuel Arango"]
    C_IA["Célula Datos, IA y QA<br/>Líder: Pedro José López<br/>Apoyo: Carlos Manuel Arango"]
    C_PROD["Producto, Requisitos y Validación (PO)<br/>Líder: Carlos Manuel Arango<br/>Apoyo: Yulieth Tatiana Rengifo"]

    PM --> C_HW & C_IOT & C_IA & C_PROD
```

### 8.2 Matriz de Asignación de Responsabilidades (RACI — 4 Integrantes)

> **Regla de verificación aplicada:** Cada paquete de trabajo tiene **exactamente un responsable final (`A`)** y al menos un ejecutor (`R`).
> - **R (*Responsible*):** Ejecuta el paquete de trabajo.
> - **A (*Accountable*):** Aprueba y responde finalmente por el entregable.
> - **C (*Consulted*):** Aporta criterio técnico o de negocio bidireccional.
> - **I (*Informed*):** Recibe notificación del resultado o avance.

| EDT | Paquete de trabajo | Yulieth Tatiana Rengifo (PM / HW) | Carlos Manuel Arango (PO / UI-QA) | Juan José Valencia (SM / IoT-Web) | Pedro José López (IA / QA) |
| :---: | :--- | :---: | :---: | :---: | :---: |
| **1.1** | Diseño y selección de componentes | **A/R** | C | **R** | C |
| **1.2** | Montaje del circuito y sensores | **A/R** | I | **R** | C |
| **1.3** | Lectura y calibración de cuatro variables | **A/R** | I | **R** | C |
| **1.4** | Alertas locales y prueba de seguridad | **A/R** | **R** | C | I |
| **2.1** | Transmisión MQTT/HTTP y búfer offline | I | C | **A/R** | C |
| **2.2** | Backend y recepción de telemetría | I | I | **A/R** | **R** |
| **2.3** | Base de datos e historial | I | C | **A/R** | **R** |
| **3.1** | Preparación y etiquetado de datos | I | C | C | **A/R** |
| **3.2** | Entrenamiento del modelo de IA | I | I | C | **A/R** |
| **3.3** | Evaluación y servicio de inferencia | I | C | **R** | **A/R** |
| **4.1** | Diseño de interfaz y estado del motor | I | **R** | **A/R** | C |
| **4.2** | Gráficas, historial, filtros y exportación | I | **A/R** | **R** | C |
| **4.3** | Configuración de umbrales y notificaciones | I | **R** | **A/R** | C |
| **4.4** | Indicador de salud del motor (RUL) | I | **R** | C | **A/R** |
| **5.1** | Integración de componentes | **R** | C | **A/R** | **R** |
| **5.2** | Pruebas funcionales y de rendimiento | I | **R** | C | **A/R** |
| **5.3** | Corrección de errores y validación final | C | **A/R** | **R** | **R** |
| **6.1** | Planificación, seguimiento y riesgos | **A/R** | **R** | I | I |
| **6.2** | Documentación técnica y manuales | **A/R** | **R** | **R** | **R** |
| **6.3** | Repositorio, sustentación y cierre | **A/R** | **R** | **R** | **R** |
