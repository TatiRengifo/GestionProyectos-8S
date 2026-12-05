# 05. Plan de Gestión de Riesgos

> **Navegación:** [Inicio (README)](../README.md) · [01. Acta](./01_Acta_de_Constitucion.md) · [02. EDT y Alcance](./02_EDT_y_Alcance.md) · [03. Estimación y Costos](./03_Estimacion_y_Costos.md) · [04. Cronograma](./04_Cronograma.md) · **05. Gestión de Riesgos** · [06. Plan de Calidad](./06_Plan_de_Calidad.md) · [07. Seguimiento EVM](./07_Seguimiento_Semanal_EVM.md)

---

## 1. Propósito y Alcance

Este documento identifica, analiza cualitativa y cuantitativamente, planifica respuestas y establece mecanismos de monitoreo para los riesgos que pueden afectar el desarrollo del **Sistema IoT inteligente para el monitoreo y mantenimiento predictivo de motores eléctricos**.

El levantamiento se realizó recorriendo sistemáticamente las **seis cuentas de control y los 20 paquetes de trabajo de la EDT** ([02_EDT_y_Alcance.md](./02_EDT_y_Alcance.md)) y transformando en riesgos los supuestos y restricciones del Acta de Constitución ([01_Acta_de_Constitucion.md](./01_Acta_de_Constitucion.md)):

1. Hardware y adquisición de datos (`1.1`–`1.4`)
2. Comunicación IoT y almacenamiento (`2.1`–`2.3`)
3. Modelo de inteligencia artificial (`3.1`–`3.3`)
4. Dashboard web y alertas remotas (`4.1`–`4.4`)
5. Integración, pruebas y validación (`5.1`–`5.3`)
6. Gestión del proyecto y documentación (`6.1`–`6.3`)

---

## 2. Criterios Metodológicos de Análisis

### 2.1 Escala de Probabilidad

| Valor | Nivel | Probabilidad de referencia | Criterio orientativo |
| :---: | :--- | :---: | :--- |
| **1** | Muy baja | 10 % | Poco probable durante el ciclo del proyecto. |
| **2** | Baja | 30 % | Podría ocurrir ocasionalmente, pero no es lo habitual. |
| **3** | Media | 50 % | Posibilidad real e intermedia de ocurrencia. |
| **4** | Alta | 70 % | Es probable que ocurra si no se actúa preventivamente. |
| **5** | Muy alta | 90 % | Se espera que ocurra o existen señales tempranas claras. |

### 2.2 Escala de Impacto

El impacto se califica de 1 a 5 según el retrabajo estimado en horas-equipo, el efecto sobre criterios esenciales de aceptación (como latencia < 2 s o accuracy >= 88 %), la seguridad física en laboratorio o el cumplimiento de la fecha límite (`15/12/2026`).

| Valor | Nivel | Retrabajo / Consecuencia estimada |
| :---: | :--- | :--- |
| **1** | Muy bajo | Hasta 2 horas de ajuste menor sin afectar entregables. |
| **2** | Bajo | De 3 a 6 horas de retrabajo absorbible dentro del sprint. |
| **3** | Moderado | De 7 a 12 horas de retrabajo o degradación parcial no bloqueante. |
| **4** | Alto | De 13 a 24 horas de retrabajo o afectación de ruta crítica. |
| **5** | Muy alto | Más de 24 horas de retrabajo, riesgo de seguridad física o incumplimiento de un criterio obligatorio (*Must have*). |

### 2.3 Severidad y Zonas de Tratamiento

La severidad se calcula como $\text{Severidad} = \text{Probabilidad} \times \text{Impacto}$:

| Rango ($P \times I$) | Zona | Directriz de tratamiento |
| :---: | :---: | :--- |
| **15 – 25** | 🔴 **Roja (Crítica)** | Respuesta preventiva prioritaria obligatoria, cuantificación económica VME e inclusión de la acción preventiva en la Línea Base de Costos (BAC). |
| **8 – 14** | 🟠 **Ámbar (Moderada)** | Seguimiento semanal activo con dueño asignado, disparador observable definido y provisión en la Reserva de Contingencia. |
| **1 – 7** | 🟢 **Verde (Baja)** | Aceptación controlada con revisión periódica y cobertura en la Reserva de Contingencia. |

### 2.4 Parámetros Económicos de Cuantificación (VME / EMV)

En plena concordancia con [03_Estimacion_y_Costos.md](./03_Estimacion_y_Costos.md), se utiliza una tarifa académica estandarizada de **\$20.000 COP / hora-equipo**, adicionando costos directos de reposición de hardware cuando aplica:

- **Costo del evento ($C_e$):** $\text{Horas de retrabajo} \times \$20.000\text{ COP} + \text{Costos directos estimados}$.
- **Valor Monetario Esperado sin mitigación ($\text{VME}_0$):** $P_{\text{inicial}} \times C_e$.
- **Costo total esperado con mitigación ($\text{VME}_m$):** $\text{Costo de mitigación preventiva} + (P_{\text{residual}} \times C_e)$.

---

## 3. Identificación de Riesgos

### 3.1 Registro de Riesgos (Estructura Causa – Evento – Efecto)

| ID | EDT asociada | Categoría | Enunciado de tres partes (*Debido a… podría ocurrir… lo que provocaría…*) |
| :---: | :---: | :---: | :--- |
| **R01** | `1.1`, `1.2` | Técnico | **Debido a** que los sensores, el ESP32 y la etapa de potencia operan con distintos niveles lógicos y eléctricos (3.3V/5V/12V), **podría ocurrir** que un módulo seleccionado sea incompatible con el circuito, **lo que provocaría** compras adicionales, rediseño del montaje y retrasos en adquisición de datos. |
| **R02** | `1.3` | Técnico | **Debido a** que las cuatro variables requieren calibración frente a instrumentos de referencia y operan cerca de campos electromagnéticos del motor, **podría ocurrir** que las lecturas presenten ruido, deriva o inestabilidad, **lo que provocaría** mediciones poco confiables y retrabajo en filtrado electrónico/digital. |
| **R03** | `3.1` | Técnico | **Debido a** que el modelo supervisado requiere muestras suficientes, representativas y etiquetadas de operación normal y de cada falla, **podría ocurrir** que los datos disponibles sean insuficientes o estén desbalanceados, **lo que provocaría** sobreajuste y dificultades severas para entrenar y validar la IA. |
| **R04** | `3.2`, `3.3` | Técnico | **Debido a** que el proyecto exige una precisión global igual o superior al 88 % sobre datos de prueba independientes, **podría ocurrir** que el clasificador inicial no alcance dicha meta, **lo que provocaría** incumplimiento de un criterio *Must have* (`HU-04`) e iteraciones adicionales de ingeniería de características. |
| **R05** | `2.1`, `2.2`, `5.1` | Técnico | **Debido a** que el firmware del ESP32, el backend receptor y la API de inferencia intercambian tramas JSON vía MQTT/HTTP, **podría ocurrir** que difieran nombres de campos, unidades o formatos de marca temporal, **lo que provocaría** fallos de parseo y bloqueos durante la integración. |
| **R06** | `2.1`, `2.2`, `2.3` | Externo | **Debido a** que la telemetría en vivo depende de la red Wi-Fi del laboratorio, **podría ocurrir** que se presenten microcortes o latencia superior a 2 segundos durante pruebas, **lo que provocaría** desactualización temporal en el dashboard y activación del modo offline. |
| **R07** | `2.3`, `4.2` | Técnico | **Debido a** que el historial y la exportación CSV requieren un esquema de persistencia e indexación consistentes, **podría ocurrir** que existan errores en escrituras concurrentes o consultas por fechas, **lo que provocaría** registros duplicados, pérdidas o reportes históricos erróneos. |
| **R08** | `4.1`–`4.4` | Requisitos | **Debido a** que la validación visual del dashboard involucra expectativas de usuarios de mantenimiento y del Product Owner, **podría ocurrir** que se soliciten ajustes tardíos en vistas, filtros, umbrales o indicador de salud tras codificar la UI, **lo que provocaría** retrabajo en el frontend. |
| **R09** | `4.1`, `4.2`, `5.3` | Personas | **Debido a** que las pruebas de utilidad requieren disponibilidad de un jefe o técnico de mantenimiento externo, **podría ocurrir** que el usuario principal cancele o aplace las sesiones previstas, **lo que provocaría** demoras en la retroalimentación y validación funcional final. |
| **R10** | Todos (`1`–`5`) | Personas | **Debido a** que los cuatro integrantes cursan simultáneamente múltiples asignaturas de octavo semestre, **podría ocurrir** que coincidan entregas o parciales en semanas de ruta crítica, **lo que provocaría** retrasos en paquetes dependientes y cuellos de botella en integración. |
| **R11** | `1.1`, `1.2` | Externo | **Debido a** que el hardware depende del inventario de tiendas electrónicas locales o envíos nacionales, **podría ocurrir** agotamiento de stock o demora en la entrega de un sensor clave, **lo que provocaría** aplazamiento del ensamblaje y de la calibración en banco. |
| **R12** | `1.4`, `5.1`, `5.2` | Proceso | **Debido a** que las pruebas con motor e instrumentos patrón exigen cupo y supervisión en laboratorio de electrónica, **podría ocurrir** que no se obtenga reserva oportuna del banco o equipos (tacómetro/pinza), **lo que provocaría** reprogramación de sesiones de validación. |
| **R13** | `1.2`, `1.4`, `5.2` | Externo | **Debido a** que el prototipo opera con partes rotativas y alimentación eléctrica, **podría ocurrir** un cortocircuito, sobrecalentamiento o contacto accidental con el eje durante pruebas, **lo que provocaría** quema de módulos, suspensión inmediata de pruebas o incidentes físicos. |
| **R14** | `4.3` | Externo | **Debido a** que las notificaciones remotas emplean un servicio SMTP/mensajería externo, **podría ocurrir** caída temporal, bloqueo de puerto o límite de cuota durante demostraciones, **lo que provocaría** no recepción del mensaje remoto pese a quedar registrado en base de datos. |
| **R15** | `4.1`, `4.4`, `5.3` | Requisitos | **Debido a** que los operarios y jefes de taller no son especialistas en aprendizaje automático, **podría ocurrir** que las etiquetas de probabilidad, unidades o estados resulten confusas, **lo que provocaría** errores de interpretación y ajustes de usabilidad en el dashboard. |
| **R16** | `6.1`, `6.2`, `6.3` | Proceso | **Debido a** que la documentación de gestión, los manuales técnicos y la organización del repositorio evolucionan en paralelo al prototipo, **podría ocurrir** que se acumulen actualizaciones para la última semana, **lo que provocaría** inconsistencias documentales o manuales incompletos al cierre. |

### 3.2 Trazabilidad de Supuestos Convertidos en Riesgos

| Supuesto del Acta de Constitución | Riesgos derivados |
| :--- | :---: |
| Compatibilidad eléctrica y disponibilidad oportuna de ESP32, sensores y motor. | `R01`, `R11` |
| Sensibilidad adecuada y posibilidad de calibrar las 4 variables sin contaminación excesiva de ruido. | `R02` |
| Disponibilidad de datos representativos para entrenar un modelo con accuracy >= 88 %. | `R03`, `R04` |
| Interoperabilidad fluida de tramas MQTT/HTTP y persistencia confiable del historial. | `R05`, `R07` |
| Conectividad Wi-Fi estable en laboratorio y disponibilidad de servicios externos de notificación. | `R06`, `R14` |
| Estabilidad de requisitos de UI, claridad para el usuario y disponibilidad para validación. | `R08`, `R09`, `R15` |
| Dedicación semanal suficiente de los 4 integrantes y acceso seguro al laboratorio. | `R10`, `R12`, `R13` |
| Actualización continua de artefactos PMI, código y manuales durante los sprints. | `R16` |

---

## 4. Análisis Cualitativo y Matriz de Probabilidad e Impacto

### 4.1 Valoración Individual de los 16 Riesgos

| ID | Categoría | Probabilidad (1–5) | Impacto (1–5) | Severidad ($P \times I$) | Esfuerzo de retrabajo est. | Zona |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **R03** | Técnico | 5 (90 %) | 5 | **25** | 40 h | 🔴 Roja |
| **R04** | Técnico | 4 (70 %) | 5 | **20** | 32 h | 🔴 Roja |
| **R01** | Técnico | 4 (70 %) | 4 | **16** | 24 h | 🔴 Roja |
| **R02** | Técnico | 4 (70 %) | 4 | **16** | 20 h | 🔴 Roja |
| **R05** | Técnico | 3 (50 %) | 4 | **12** | 16 h | 🟠 Ámbar |
| **R07** | Técnico | 3 (50 %) | 4 | **12** | 16 h | 🟠 Ámbar |
| **R08** | Requisitos | 3 (50 %) | 4 | **12** | 14 h | 🟠 Ámbar |
| **R09** | Personas | 4 (70 %) | 3 | **12** | 12 h | 🟠 Ámbar |
| **R10** | Personas | 3 (50 %) | 4 | **12** | 16 h | 🟠 Ámbar |
| **R11** | Externo | 3 (50 %) | 4 | **12** | 16 h | 🟠 Ámbar |
| **R13** | Externo | 2 (30 %) | 5 | **10** | 24 h (+ seguridad física) | 🟠 Ámbar |
| **R06** | Externo | 3 (50 %) | 3 | **9** | 10 h | 🟠 Ámbar |
| **R12** | Proceso | 3 (50 %) | 3 | **9** | 8 h | 🟠 Ámbar |
| **R14** | Externo | 2 (30 %) | 3 | **6** | 6 h | 🟢 Verde |
| **R15** | Requisitos | 2 (30 %) | 3 | **6** | 8 h | 🟢 Verde |
| **R16** | Proceso | 2 (30 %) | 2 | **4** | 4 h | 🟢 Verde |

### 4.2 Matriz Visual de Probabilidad × Impacto (16 Riesgos Completos)

| Probabilidad \ Impacto | 1 — Muy bajo | 2 — Bajo | 3 — Moderado | 4 — Alto | 5 — Muy alto |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **5 — Muy alta (90 %)** | — | — | — | — | **R03 (25)** 🔴 |
| **4 — Alta (70 %)** | — | — | **R09 (12)** 🟠 | **R01 (16), R02 (16)** 🔴 | **R04 (20)** 🔴 |
| **3 — Media (50 %)** | — | — | **R06 (9), R12 (9)** 🟠 | **R05 (12), R07 (12), R08 (12), R10 (12), R11 (12)** 🟠 | — |
| **2 — Baja (30 %)** | — | **R16 (4)** 🟢 | **R14 (6), R15 (6)** 🟢 | — | **R13 (10)** 🟠 |
| **1 — Muy baja (10 %)** | — | — | — | — | — |

> **Balance del portafolio de riesgos:** **4 riesgos rojos** (25,0 %), **9 riesgos ámbar** (56,25 %) y **3 riesgos verdes** (18,75 %) = **16 riesgos totales (100 %)**.

---

## 5. Análisis Cuantitativo de Riesgos Críticos (Zona Roja)

### 5.1 Estimación del Costo por Evento ($C_e$)

| ID | Riesgo crítico | Horas retrabajo | Costo esfuerzo (\$20.000/h) | Costo directo reposición | **Costo total del evento ($C_e$)** |
| :---: | :--- | :---: | :---: | :---: | :---: |
| **R01** | Incompatibilidad eléctrica de componentes | 24 h | \$480.000 | \$180.000 | **\$660.000** |
| **R02** | Lecturas inestables o mala calibración | 20 h | \$400.000 | \$100.000 | **\$500.000** |
| **R03** | Datos insuficientes o desbalanceados | 40 h | \$800.000 | \$100.000 | **\$900.000** |
| **R04** | Modelo por debajo del 88 % de precisión | 32 h | \$640.000 | \$0 | **\$640.000** |

### 5.2 Evaluación Beneficio-Costo de las Mitigaciones Preventivas

| ID | $P_0$ | VME sin mitigar ($\text{VME}_0$) | Acción preventiva incorporada al BAC | Costo mitigación | $P_{\text{res}}$ | VME residual | **Total con mitigación** | **Ahorro neto esperado** | Decisión |
| :---: | :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **R01** | 70 % | \$462.000 | Matriz de compatibilidad eléctrica + prueba unitaria previa (6 h en `1.1`) | \$120.000 | 30 % | \$198.000 | **\$318.000** | **\$144.000** | **Mitigar** |
| **R02** | 70 % | \$350.000 | Caracterización individual por sensor contra instrumento patrón y filtrado (4 h en `1.3`) | \$80.000 | 30 % | \$150.000 | **\$230.000** | **\$120.000** | **Mitigar** |
| **R03** | 90 % | \$810.000 | Inventario temprano de datasets públicos + protocolo de captura balanceada (6 h en `3.1`) | \$120.000 | 50 % | \$450.000 | **\$570.000** | **\$240.000** | **Mitigar** |
| **R04** | 70 % | \$448.000 | Línea base temprana, validación cruzada y benchmark multialgoritmo (5 h en `3.2`) | \$100.000 | 30 % | \$192.000 | **\$292.000** | **\$156.000** | **Mitigar** |
| **Total** | — | **\$2.070.000** | **21 horas preventivas integradas a la Línea Base (BAC)** | **\$420.000** | — | **\$990.000** | **\$1.410.000** | **\$660.000** | **Ejecutar las 4** |

---

## 6. Plan de Respuesta a los Riesgos y Disparadores

### 6.1 Zona Roja — Estrategias Preventivas Activas

| ID | Estrategia | Acción preventiva y plan de contingencia | Dueño responsable | Disparador observable (*Trigger*) |
| :---: | :---: | :--- | :--- | :--- |
| **R01** | **Mitigar** | Verificar hojas de datos (tensión lógica 3.3V/5V, consumo, pines I2C/ADC/OneWire) antes de comprar y probar cada módulo en protoboard aislada; mantener 1 ESP32 de respaldo en BOM. | Yulieth Tatiana Rengifo / Juan José Valencia | Datasheet ambiguo, diferencia de niveles lógicos sin divisor/acoplador o fallo de reconocimiento I2C/ADC en prueba inicial. |
| **R02** | **Mitigar** | Calibrar cada sensor por separado frente a instrumento patrón de laboratorio, aplicar cables apantallados/filtro de media móvil-ventana y documentar desviación antes de integrar. | Yulieth Tatiana Rengifo / Juan José Valencia | Error relativo superior a las tolerancias del Plan de Calidad o picos espurios al arrancar el motor. |
| **R03** | **Mitigar** | Consolidar desde Sprint 2 datasets abiertos de fallas en motores/rodamientos combinados con capturas propias etiquetadas en banco, verificando balance por clase antes de entrenar. | Pedro José López Quiroz | Desbalance > 3:1 entre clases o menos de 200 ventanas válidas para alguna condición anómala. |
| **R04** | **Mitigar** | Entrenar modelo base temprano en Sprint 4, separar estrictamente train/test, ingeniería de atributos estadísticos/frecuenciales (RMS, curtosis, pico) y comparar Random Forest vs. Gradient Boosting. | Pedro José López Quiroz | Accuracy en validación < 88 % o F1-Score < 0,80 en cualquiera de las clases de falla en el primer corte de Sprint 4. |

### 6.2 Zona Ámbar — Seguimiento Activo y Planes de Reacción

| ID | Estrategia | Acción de seguimiento y respuesta | Dueño de seguimiento | Disparador observable (*Trigger*) |
| :---: | :---: | :--- | :--- | :--- |
| **R05** | Mitigar / Controlar | Formalizar contrato JSON versionado (campos, tipos, unidades e ISO timestamp) antes de codificar `2.1` y `2.2`. | Juan José Valencia Jiménez | Error de validación `400/422` o campos nulos al publicar tramas de prueba hacia el backend. |
| **R06** | Mitigar / Aceptar | Medir RSSI Wi-Fi en banco, garantizar alarma local independiente (`HU-02`) y validar cola circular offline >= 30 min (`HU-08`). | Juan José Valencia Jiménez | Latencia > 2 s sostenida o desconexión MQTT durante pruebas de laboratorio. |
| **R07** | Controlar | Definir índices y restricciones de unicidad `(motor_id, timestamp)` y probar escrituras/consultas antes de pruebas integrales. | Juan José Valencia / Pedro José López | Registros duplicados, pérdida de inserciones o discrepancia en exportación CSV. |
| **R08** | Mitigar / Controlar | Validar wireframes y criterios Gherkin con el Product Owner y usuario antes de cerrar el Sprint 4. | Carlos Manuel Arango / Yulieth Tatiana Rengifo | Solicitud de nuevo campo, filtro o cambio de flujo visual una vez iniciado el Sprint 5. |
| **R09** | Mitigar / Contingencia | Agendar sesiones con 2 semanas de antelación y contar con usuario suplente (técnico/laboratorista electromecánico). | Carlos Manuel Arango / Yulieth Tatiana Rengifo | Falta de confirmación 72 h antes de la sesión de validación o cancelación de cita. |
| **R10** | Controlar | Cruzar calendario de parciales/entregas de los 4 integrantes cada lunes y redistribuir tareas no críticas con apoyo cruzado. | Yulieth Tatiana Rengifo | Retraso > 48 h en paquete de ruta crítica o aviso de indisponibilidad semanal de un miembro. |
| **R11** | Contingencia | Cotizar en al menos dos proveedores locales antes de Semana 3 y definir sensor sustituto pin/función compatible. | Yulieth Tatiana Rengifo / Juan José Valencia | Proveedor sin existencias inmediatas o promesa de entrega > 4 días hábiles. |
| **R12** | Controlar | Radicar reserva de banco e instrumentos con el monitor de laboratorio una semana antes de cada bloque de pruebas. | Yulieth Tatiana Rengifo | Sin confirmación escrita de laboratorio 48 h antes de la prueba programada. |
| **R13** | Evitar / Mitigar | Ejecutar obligatoriamente el Checklist de Seguridad del Plan de Calidad antes de energizar; usar guarda acrílica y fusible/relé. | Yulieth Tatiana Rengifo / Juan José Valencia | Cable expuesto, calentamiento anormal, vibración estructural suelta o ausencia de supervisión; **paro inmediato**. |

### 6.3 Zona Verde — Aceptación Controlada

| ID | Estrategia | Acción de revisión | Dueño de seguimiento | Disparador observable (*Trigger*) |
| :---: | :---: | :--- | :--- | :--- |
| **R14** | Aceptar activamente | Registrar todo evento de alerta en BD y panel web aunque falle el proveedor externo de correo/push, con reintento controlado. | Juan José Valencia Jiménez | Timeout o respuesta de error del servicio SMTP/notificación en prueba de `4.3`. |
| **R15** | Aceptar activamente | Ejecutar prueba corta de comprensión visual con el Product Owner y usuario, ajustando textos/tooltips confusos en `5.3`. | Carlos Manuel Arango / Juan José Valencia | El evaluador duda al interpretar una unidad, color de semáforo o etiqueta de falla. |
| **R16** | Controlar | Actualizar documentos PMI, diagramas y README al cierre de cada sprint como parte de la *Definition of Done (DoD)*. | Yulieth Tatiana Rengifo / Todos | Paquete cerrado en código cuyo manual o registro de gestión no esté actualizado en `main`. |

---

## 7. Cálculo de la Reserva de Contingencia

Para cubrir los riesgos aceptados y monitoreados de zonas ámbar y verde (`R05`–`R16`) cuyos costos no están pre-incluidos como horas fijas dentro del BAC (\$5.600.000 COP), se calcula el **Valor Monetario Esperado ($\text{VME} = P \times C_e$)** aplicando la escala definida (`P2 = 30 %`, `P3 = 50 %`, `P4 = 70 %`):

| ID | Zona | Probabilidad ($P$) | Horas si ocurre | Costo estimado del evento ($C_e$) | **VME — Aporte a Contingencia** |
| :---: | :---: | :---: | :---: | :---: | :---: |
| **R05** | 🟠 Ámbar | 50 % (P3) | 16 h | \$320.000 | \$160.000 |
| **R06** | 🟠 Ámbar | 50 % (P3) | 10 h | \$200.000 | \$100.000 |
| **R07** | 🟠 Ámbar | 50 % (P3) | 16 h | \$320.000 | \$160.000 |
| **R08** | 🟠 Ámbar | 50 % (P3) | 14 h | \$280.000 | \$140.000 |
| **R09** | 🟠 Ámbar | 70 % (P4) | 12 h | \$240.000 | \$168.000 |
| **R10** | 🟠 Ámbar | 50 % (P3) | 16 h | \$320.000 | \$160.000 |
| **R11** | 🟠 Ámbar | 50 % (P3) | 16 h | \$320.000 | \$160.000 |
| **R12** | 🟠 Ámbar | 50 % (P3) | 8 h | \$160.000 | \$80.000 |
| **R13** | 🟠 Ámbar | 30 % (P2) | 24 h | \$480.000 | \$144.000 |
| **R14** | 🟢 Verde | 30 % (P2) | 6 h | \$120.000 | \$36.000 |
| **R15** | 🟢 Verde | 30 % (P2) | 8 h | \$160.000 | \$48.000 |
| **R16** | 🟢 Verde | 30 % (P2) | 4 h | \$80.000 | \$24.000 |
| — | **Total** | — | — | **\$3.000.000** | **\$1.380.000 COP** |

- **Inversión preventiva ya integrada al BAC (`R01`–`R04`):** **\$420.000 COP** (21 horas).
- **Reserva de Contingencia recomendada (`R05`–`R16`):** **\$1.380.000 COP** (resguardada fuera del BAC para ser liberada por la PM únicamente ante materialización comprobada de un disparador).

---

## 8. Protocolo de Monitoreo y Estado al Corte (`01/12/2026` — Semana 11)

La Gerente del Proyecto (**Yulieth Tatiana Rengifo**) lidera la revisión semanal del registro de riesgos junto con el corte de Valor Ganado:

1. **Riesgos rojos mitigados exitosamente hasta Semana 11:**
   - `R01` (Cerrado/Mitigado en S02): La matriz de compatibilidad evitó daños por niveles 5V/3.3V entre ACS712 y el ADC del ESP32 mediante acondicionamiento resistivo.
   - `R02` (Mitigado en S05): Se presentó ruido moderado en el acelerómetro MPU6050 al arrancar el motor; se controló con fijación rígida, cable apantallado y ventaneo digital (+2 h adicionales absorbidas en calibración).
   - `R03` y `R04` (Mitigados en S07–S09): La combinación de datos públicos de referencia con mediciones propias permitió superar el umbral de accuracy (>= 88 % alcanzado en evaluación `3.3`).
2. **Riesgos bajo vigilancia activa en Sprint 6 (`S11`–`S12`):**
   - `R05` / `R06` / `R14`: Monitoreados durante las pruebas extremo a extremo (`5.1`, `5.2`) y el ajuste final de notificaciones remotas (`4.3`).
   - `R10` y `R16`: Vigilancia estrecha en las semanas finales (`S12`–`S13`) por cierre simultáneo de semestre académico; esta estandarización documental mitiga directamente `R16`.
