# 06. Plan de Gestión de la Calidad (QA / QC)

> **Navegación:** [Inicio (README)](../README.md) · [01. Acta](./01_Acta_de_Constitucion.md) · [02. EDT y Alcance](./02_EDT_y_Alcance.md) · [03. Estimación y Costos](./03_Estimacion_y_Costos.md) · [04. Cronograma](./04_Cronograma.md) · [05. Gestión de Riesgos](./05_Plan_Gestion_de_Riesgos.md) · **06. Plan de Calidad** · [07. Seguimiento EVM](./07_Seguimiento_Semanal_EVM.md)

---

## 1. Propósito, Alcance y Estándares de Referencia

El **Plan de Gestión de la Calidad** establece las políticas, métricas cuantitativas, actividades de prevención (*Quality Assurance — QA*) y procedimientos de verificación (*Quality Control — QC*) requeridos para garantizar que tanto el prototipo ciberfísico (Hardware + IoT + IA + Web) como los entregables de gestión satisfagan los criterios de aceptación pactados con los interesados.

### Marcos de referencia adoptados
- **PMBOK (PMI):** Principio de *prevención sobre inspección*, Costo de la Calidad (*CoQ*) y mejora continua por iteración.
- **ISO/IEC 25010 (Calidad de Producto de Software y Sistemas):** Adecuación funcional, eficiencia de desempeño (latencia), fiabilidad (operación offline), usabilidad, seguridad y mantenibilidad.
- **Buenas prácticas MLOps académicas:** Partición estricta sin fuga de datos (*data leakage*), semillas fijas de reproducibilidad y evaluación multiclase independiente.

---

## 2. Roles y Gobernanza de Calidad

| Rol de Calidad | Integrante Responsable | Funciones Específicas |
| :--- | :--- | :--- |
| **Líder de QA/QC y Validación IA** | Pedro José López Quiroz | Diseñar y ejecutar el plan de pruebas integrales (`5.2`), auditar métricas del clasificador de IA y firmar los reportes de verificación técnica. |
| **Aprobador Funcional (PO)** | Carlos Manuel Arango | Verificar el cumplimiento de los criterios Gherkin de `HU-01` a `HU-08`, liderar pruebas de usabilidad y otorgar aceptación funcional de incrementos. |
| **Responsable de Calidad de Código e Integración** | Juan José Valencia Jiménez | Vigilar estándares en repositorios Git, validar contratos de API/MQTT (`R05`), medir latencias extremo a extremo y resiliencia offline. |
| **Auditora de Proceso y Seguridad Física (PM)** | Yulieth Tatiana Rengifo | Auditar el cumplimiento de *DoR/DoD*, verificar la trazabilidad documental PMI/EVM y supervisar la lista de chequeo de seguridad en laboratorio (`R13`). |

> **Seguimiento periódico:** La Gerente del Proyecto (**Yulieth Tatiana Rengifo**) revisa el estado de los atributos y métricas de calidad en la reunión semanal y antes de cada hito. Cualquier incumplimiento o desviación se registra formalmente en [05_Plan_Gestion_de_Riesgos.md](./05_Plan_Gestion_de_Riesgos.md).

---

## 3. Métricas e Indicadores Objetivos de Calidad

### 3.1 Calidad Metrológica de Hardware y Adquisición (`Entregable 1`)

| Variable Física | Sensor Principal | Instrumento Patrón de Contraste | Rango de Prueba | Tolerancia Máxima Aceptable |
| :--- | :--- | :--- | :---: | :---: |
| **Temperatura** | `DS18B20` / `MAX6675` | Termómetro digital / termopar de laboratorio | `20 °C – 85 °C` | Error absoluto **<= ±1,0 °C** |
| **Vibración** | `MPU6050` / `ADXL345` | Línea base estática (1g) y masa patrón de desbalance | `0 – ±4 g` | Desviación RMS **<= ±8 %** sin saturación |
| **Corriente** | `ACS712` / `SCT-013` | Multímetro True-RMS / pinza amperimétrica | `0,2 A – 10 A` | Error relativo **<= ±5 %** |
| **Velocidad (RPM)** | Sensor óptico `FC-03` | Tacómetro óptico digital sin contacto | `300 – 3.600 RPM` | Error relativo **<= ±2 %** (o ±25 RPM) |

### 3.2 Calidad de Comunicaciones IoT, IA, Web y Gestión (`Entregables 2 a 6`)

| Código | Atributo (ISO 25010 / PMI) | Métrica cuantitativa | Meta / Umbral de aprobación | Método de medición |
| :---: | :--- | :--- | :---: | :--- |
| **MQ-01** | Eficiencia de desempeño | Latencia telemetría extremo a extremo (sensor → UI) | **< 2,0 s** (P95) | Diferencia de timestamps en 100 tramas consecutivas (`HU-01`). |
| **MQ-02** | Fiabilidad / Seguridad | Tiempo de respuesta de alarma local (buzzer + LED) | **< 2,0 s** (sin Wi-Fi) | Cronometraje en prueba con router apagado (`HU-02`). |
| **MQ-03** | Fiabilidad / Tolerancia a fallos | Autonomía de búfer offline y pérdida de datos | **>= 30 min** · **0 % pérdida** | Corte controlado de red por 30 min y conteo de secuencias sincronizadas (`HU-08`). |
| **MQ-04** | Adecuación funcional (IA) | *Accuracy* global sobre conjunto de prueba independiente | **>= 88,0 %** | Evaluación sobre *test set* bloqueado (`HU-04`). |
| **MQ-05** | Adecuación funcional (IA) | *F1-Score* macro entre clases normales y anómalas | **>= 0,85** | Matriz de confusión multiclase en `3.3`. |
| **MQ-06** | Eficiencia de desempeño (IA) | Latencia de respuesta del microservicio de inferencia | **< 300 ms** | Prueba de carga HTTP local/cloud sobre endpoint REST. |
| **MQ-07** | Eficiencia / Operabilidad | Propagación de nuevos umbrales web → firmware | **< 5,0 s** | Cambio en UI y verificación en monitor serial del ESP32 (`HU-05`). |
| **MQ-08** | Eficiencia / Funcionalidad | Envío de notificación remota y supresión de duplicados | **< 10,0 s** · **0 spam** | Inyección de anomalía sostenida por 5 minutos (`HU-03`). |
| **MQ-09** | Usabilidad / Funcionalidad | Cumplimiento de criterios Gherkin y defectos críticos | **100 % Must** · **0 S1/S2** | Ejecución completa de la Matriz de Pruebas (`5.2`, `5.3`). |
| **MQ-10** | Calidad de Gestión (PMI) | Índices de desempeño de cronograma y costo (EVM) | **SPI >= 0,95** · **CPI >= 0,95** | Corte semanal en [07_Seguimiento_Semanal_EVM.md](./07_Seguimiento_Semanal_EVM.md). |

---

## 4. Aseguramiento de la Calidad (QA — Prevención)

### 4.1 Definición de Preparado (*Definition of Ready — DoR*)
Ningún paquete o historia ingresa a un Sprint sin cumplir:
1. Historia redactada en formato *Como / Quiero / Para* con al menos 2 criterios Gherkin verificables y estimación en Story Points.
2. Dependencias previas resueltas (p. ej., contrato JSON acordado antes de integrar `2.1` con `2.2`).
3. Componentes físicos o fuentes de datos disponibles y verificados.

### 4.2 Definición de Terminado (*Definition of Done — DoD*)
Un paquete o historia solo se contabiliza al 100 % en el Valor Ganado (**EV**) cuando cumple:
1. Código o esquema versionado en Git sin errores de compilación/ejecución ni credenciales expuestas, con **revisión entre pares mediante Pull Request (PR)** aprobada por otro integrante antes de mezclar.
2. Criterios de aceptación y métricas de calidad aplicables verificados con evidencia.
3. Sin defectos abiertos de severidad Crítica (`S1`) o Mayor (`S2`).
4. Documentación técnica, diccionario/manual correspondiente y registro de seguimiento actualizados (`R16`).

### 4.3 Protocolo y Lista de Chequeo de Seguridad en Laboratorio (`R13`)
Antes de energizar el motor o el circuito en cada sesión de banco, el responsable de hardware verifica obligatoriamente:
- [x] Aislamiento completo de empalmes, borneras firmes y ausencia de conductores pelados.
- [x] Verificación con multímetro de continuidad y polaridad de las líneas de `12 V`, `5 V` y `3,3 V` antes de insertar el ESP32.
- [x] Guarda física / protector instalado sobre el eje rotativo y la masa de simulación de desbalance.
- [x] Módulo relé / interruptor de corte rápido accesible a menos de 50 cm del operador.
- [x] Presencia de al menos dos integrantes o acompañamiento del laboratorista durante pruebas con carga.

> **Regla transversal de seguridad:** Ninguna prueba con partes giratorias se realiza sin guarda de protección ni acompañamiento/supervisión del laboratorista. Si esta condición no se cumple, la sesión de prueba se suspende ese mismo día.

---

## 5. Control de la Calidad (QC) — Matriz Maestra de Pruebas

| ID Prueba | Paquete EDT | HU / Riesgo | Descripción del Caso de Prueba | Resultado Esperado | Estado al `01/12/2026` |
| :---: | :---: | :---: | :--- | :--- | :---: |
| **CP-01** | `1.1`, `1.2` | `R01`, `R13` | Inspección eléctrica de niveles lógicos 3.3V/5V y prueba de encendido en vacío. | Tensiones estables dentro de ±5 % y reconocimiento de los 4 sensores sin calentamiento. | ✅ Aprobado (S03) |
| **CP-02** | `1.3` | `HU-01`, `R02` | Contraste metrológico de temperatura, vibración, corriente y RPM frente a instrumentos patrón. | Errores dentro de las tolerancias de la Tabla 3.1 en 3 regímenes de operación. | ✅ Aprobado (S05) |
| **CP-03** | `1.4` | `HU-02` | Disparo de alerta local en advertencia y crítico con conexión Wi-Fi deshabilitada. | LED amarillo en advertencia; LED rojo + buzzer en < 2,0 s en estado crítico sin Internet. | ✅ Aprobado (S06) |
| **CP-04** | `2.1`, `2.2` | `HU-01`, `R05` | Envío continuo de 500 tramas MQTT/HTTP válidas e inyección de 10 tramas corruptas. | 100 % de tramas válidas procesadas (< 2 s) y rechazo limpio de corruptas sin caída del backend. | ✅ Aprobado (S07) |
| **CP-05** | `2.1`, `2.3` | `HU-08`, `R06` | Desconexión física del router Wi-Fi durante 32 minutos con motor activo y posterior reconexión. | Retención íntegra en memoria local y volcado cronológico sin duplicados ni huecos. | ✅ Aprobado (S07) |
| **CP-06** | `3.1`–`3.3` | `HU-04`, `R03`, `R04` | Evaluación ciega del modelo entrenado sobre conjunto de prueba independiente y medición de API. | Accuracy >= 88 %, F1 macro >= 0,85 y tiempo de inferencia REST < 300 ms. | ✅ Aprobado (S09 — 90,4 % acc.) |
| **CP-07** | `4.1` | `HU-01`, `HU-04` | Visualización en vivo de las 4 variables, unidades, clase IA, confianza y desconexión de nodo. | Refresco < 2 s y cambio automático de estado a *No disponible* tras 5 s sin datos. | ✅ Aprobado (S10) |
| **CP-08** | `4.2` | `HU-06`, `R07` | Filtrado combinado por fechas/variable/evento y descarga de archivo CSV con validación de formato. | Coincidencia exacta con registros de BD y apertura limpia del CSV con cabeceras ISO. | ✅ Aprobado (S10) |
| **CP-09** | `4.3` | `HU-05` | Actualización de umbrales desde web (valores válidos e inválidos) y medición en firmware. | Rechazo de rangos inválidos en UI; aplicación efectiva en ESP32 en < 5 s sin reinicio. | ✅ Aprobado (S11) |
| **CP-10** | `4.3` | `HU-03`, `R14` | Disparo de anomalía sostenida para validar notificación remota y ventana anti-repetición. | Recepción de alerta completa en < 10 s y no duplicación dentro de la ventana activa. | 🔄 En ajuste final (S11–S12) |
| **CP-11** | `4.4` | `HU-07` | Verificación del cálculo porcentual de salud del motor (0–100 %), semáforo y curva de 7 días. | Transición coherente verde/amarillo/rojo ante degradación simulada y gráfica 7d correcta. | 🔄 En cierre (S11–S12) |
| **CP-12** | `5.1`–`5.3` | Todas (`HU-01`–`08`) | Prueba integral extremo a extremo en banco con simulación controlada de fallas y validación de usuario. | Flujo continuo estable durante 60 min, 0 defectos S1/S2 y conformidad del PO/usuario. | ⏳ En ejecución (S12) |

---

## 6. Gestión de No Conformidades y Severidad de Defectos

| Severidad | Definición | Tiempo máximo de resolución (SLA interno) |
| :---: | :--- | :--- |
| **S1 — Crítico / Bloqueante** | Riesgo eléctrico/mecánico, caída total del firmware/backend, pérdida de datos o accuracy < 80 %. | Inmediato (**< 24 h**); detiene pruebas en banco hasta corregirse. |
| **S2 — Mayor** | Incumplimiento de criterio *Must/Should* (latencia > 2 s, accuracy entre 80 %–87,9 %, fallo de alerta). | Dentro del mismo Sprint (**< 72 h**) antes de declarar el paquete terminado. |
| **S3 — Menor** | Defecto funcional secundario con alternativa operativa (filtro secundario, formato menor de CSV). | Antes del cierre de `5.3` (Semana 12). |
| **S4 — Cosmético / Usabilidad** | Alineación visual, redacción de etiquetas o mejoras estéticas del dashboard (`R15`). | Revisión final de UI en Semana 12–13 según capacidad. |

### 6.1 Protocolo de Respuesta y Escalamiento ante Fallos por Atributo

| Atributo afectado | Acción correctiva y criterio de escalamiento |
| :--- | :--- |
| **Exactitud de mediciones (`1.3`)** | No se avanza a integración MQTT con la variable afectada. Se recalibra frente al instrumento patrón; si tras **dos intentos** persiste la desviación, se sustituye el sensor usando el stock de respaldo (`R01`). |
| **Precisión del modelo de IA (`3.2`–`3.3`)** | Se amplía el dataset (datos públicos y *data augmentation*) y se reentrena (máximo **dos iteraciones**). Si el *accuracy* continúa por debajo de `88 %`, se actualiza `R04` y se evalúa ajuste de alcance junto con los docentes. |
| **Tiempo de respuesta / latencia (`2.1`, `5.2`)** | Se registra como riesgo activo y se optimiza (frecuencia de envío, tamaño de carga útil y nivel QoS). No se declara cerrado el hito hasta repetir la medición y cumplir al menos en el `95 %` de los eventos (`P95`). |
| **Corrección funcional y revisión entre pares (`HU-01`–`HU-08`)** | Ningún cambio se mezcla sin aprobación de Pull Request. Todo criterio de aceptación incumplido pasa al paquete `5.3` (corrección de errores) y se repite la prueba extremo a extremo antes del cierre del hito. |

---

## 7. Costo de la Calidad (CoQ — *Cost of Quality*)

El proyecto prioriza explícitamente la inversión en **Costos de Conformidad** para evitar **Costos de No Conformidad** mayores:

| Categoría CoQ | Subcategoría | Actividades incluidas en el presupuesto BAC | Inversión en BAC | Impacto financiero |
| :--- | :--- | :--- | :---: | :--- |
| **Costos de Conformidad** | **Prevención** | Mitigación temprana `R01`–`R04` (21 h = \$420.000) + planificación de calidad/riesgos en `6.1` (~3 h = \$60.000). | \$480.000 COP | Evita compras erróneas de hardware, ruido severo y reentrenamientos tardíos. |
| **Costos de Conformidad** | **Evaluación** | Ejecución formal de pruebas funcionales y de rendimiento `5.2` (9 h = \$180.000) + validación en `1.4` y `3.3` (~6 h = \$120.000). | \$300.000 COP | Detecta defectos antes de la demostración final ante jurados/docentes. |
| **Costos de No Conformidad** | **Fallas internas previstas** | Paquete dedicado a corrección de defectos y ajustes `5.3` (5 h = \$100.000). | \$100.000 COP | Absorbe ajustes normales de integración sin erosionar el cronograma. |
| **Ahorro Neto Cuantificado** | **Retrabajo evitado** | Reducción del VME de fallas críticas en `R01`–`R04` (\$2.070.000 sin mitigar vs. \$1.410.000 con mitigación). | — | **\$660.000 COP ahorrados** en valor esperado. |
