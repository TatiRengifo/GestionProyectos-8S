# 01. Acta de Constitución del Proyecto (Project Charter)

> **Navegación:** [Inicio (README)](../README.md) · **01. Acta** · [02. EDT y Alcance](./02_EDT_y_Alcance.md) · [03. Estimación y Costos](./03_Estimacion_y_Costos.md) · [04. Cronograma](./04_Cronograma.md) · [05. Gestión de Riesgos](./05_Plan_Gestion_de_Riesgos.md) · [06. Plan de Calidad](./06_Plan_de_Calidad.md) · [07. Seguimiento EVM](./07_Seguimiento_Semanal_EVM.md)

---

## 1. Información General del Proyecto

| Campo | Detalle |
| :--- | :--- |
| **Código del proyecto** | `PI2-GP-2026-8S` |
| **Nombre del proyecto** | Sistema IoT inteligente para el monitoreo y mantenimiento predictivo de motores eléctricos |
| **Equipo ejecutor** | Equipo `merge-conflicts` — Ingeniería de Sistemas (8.º Semestre), Universidad del Valle |
| **Patrocinador académico** | Docentes titulares de *Gestión de Proyectos* y *Proyecto Integrador II* — Escuela de Ingeniería de Sistemas y Computación |
| **Gerente del proyecto (PM)** | Yulieth Tatiana Rengifo |
| **Product Owner (PO)** | Carlos Manuel Arango |
| **Cliente / Usuarios objetivo** | Talleres, pequeñas industrias y laboratorios con motores eléctricos (jefes de mantenimiento, operarios y técnicos) |
| **Fecha de inicio** | `15/09/2026` |
| **Fecha de finalización programada** | `15/12/2026` (13 semanas calendario / 6 Sprints + cierre) |
| **Presupuesto base estimado (BAC)** | \$5.600.000 COP (más Reserva de Contingencia preliminar de \$1.380.000 COP) |

---

## 2. Definición del Problema y Justificación

Los motores eléctricos constituyen el corazón de la mayoría de los procesos productivos y de laboratorio y son, al mismo tiempo, uno de los activos con mayor índice de fallas inesperadas: desbalance y desalineación mecánica (vibración), desgaste de rodamientos, sobrecalentamiento, sobrecorriente y sobrecarga.

En talleres y pequeñas industrias el mantenimiento suele ser **correctivo** (se interviene cuando el motor ya falló) o **preventivo por calendario** (se interviene aunque no sea necesario), lo que ocasiona paradas no planificadas, costos elevados de reparación y consumo energético ineficiente. Las soluciones comerciales industriales existentes son costosas, operan de forma aislada, carecen de alertas remotas accesibles en tiempo real y no integran modelos de Inteligencia Artificial que anticipen anomalías a partir de patrones multivariables de operación.

Este proyecto propone el diseño, construcción y validación a escala de laboratorio de una plataforma IoT de bajo costo con analítica predictiva e interfaz web responsiva para democratizar el monitoreo basado en condición.

---

## 3. Objetivos del Proyecto y Criterios de Éxito

| # | Objetivo | Criterio cuantificable de evaluación |
| :---: | :--- | :--- |
| **O1** | Diseñar e implementar un prototipo físico IoT para monitorear el estado operativo de un motor eléctrico. | Integración funcional y calibrada de **4 variables** (vibración con acelerómetro MPU6050/ADXL345, temperatura con DS18B20/MAX6675, corriente con ACS712/SCT-013 y velocidad RPM con sensor óptico/encoder), con telemetría continua vía MQTT/HTTP y latencia extremo a extremo **< 2 segundos**. |
| **O2** | Desarrollar e integrar un modelo de Inteligencia Artificial para detección de anomalías y mantenimiento predictivo. | Despliegue mediante API de un modelo supervisado/semisupervisado (Random Forest / clasificador de ventanas temporales) capaz de distinguir operación normal frente a fallas incipientes (desbalance, sobrecalentamiento, sobrecarga, desgaste de rodamiento) con **accuracy >= 88 %** sobre el conjunto de prueba y menor tasa de falsas alarmas que un umbral fijo. |
| **O3** | Proporcionar una interfaz de usuario (Dashboard Web responsivo) y mecanismos de alerta local y remota. | Plataforma web operativa que visualice las 4 variables en tiempo real, permita configurar umbrales dinámicamente, muestre el historial filtrable/exportable a CSV, calcule un indicador de salud del motor y emita alertas locales (< 2 s sin depender de Wi-Fi) y remotas (< 10 s). |
| **O4** | Cumplir con los hitos de entrega, calidad, presupuesto y documentación bajo el estándar PMI y marco Scrum. | Entrega del **100 % de los artefactos de gestión y documentación técnica** (Acta, EDT, Estimación, Cronograma, Riesgos, Calidad, EVM, manuales y código versionado en Git), manteniendo un desempeño de cronograma y costo controlado (`SPI >= 0,95`, `CPI >= 0,95`) dentro del calendario académico. |

---

## 4. Alcance del Proyecto

### 4.1 Dentro del alcance (Inclusiones)
- Diseño esquemático, lista de materiales (BOM) y prototipo funcional con microcontrolador Wi-Fi (`ESP32 DevKit V1`).
- Adquisición y calibración de sensores de vibración, temperatura, corriente y velocidad (RPM) sobre un motor eléctrico de laboratorio de baja potencia.
- Módulo de comunicación inalámbrica vía protocolo MQTT/HTTP con almacenamiento temporal local (búfer offline en memoria flash >= 30 minutos) y resincronización automática.
- Backend receptor y base de datos para persistencia de telemetría y eventos históricos.
- Modelo de IA entrenado, validado y expuesto como servicio de inferencia para clasificación de fallas y cálculo del indicador de salud / tendencia RUL.
- Dashboard web responsivo para visualización en tiempo real, gráficas históricas, exportación CSV y configuración dinámica de umbrales.
- Sistema de alerta local autónoma (buzzer + LED multicolor) y notificaciones remotas (correo electrónico / notificación web).
- Suite completa de gestión del proyecto y manuales técnicos reproducibles.

### 4.2 Fuera del alcance (Exclusiones)
- Comercialización del producto, certificación industrial o sellos normativos (UL, RETIE, IEC).
- Monitoreo de motores de media o alta tensión o de potencias industriales elevadas (la validación se limita a motores de baja potencia en laboratorio).
- Control de velocidad mediante variadores de frecuencia (VFD); el paro seguro se limita a señalización o conmutación de baja potencia por relé optoacoplado.
- Integración con sistemas SCADA, PLC industriales o ERP corporativos de mantenimiento.
- Provocación de fallas mecánicas o eléctricas destructivas reales en el motor (las anomalías se simulan de forma controlada y segura).
- Fabricación de carcasas plásticas por inyección industrial (se emplea soporte de banco o caja de prototipado).

---

## 5. Suposiciones y Restricciones

### 5.1 Suposiciones
- Se cuenta con conectividad Wi-Fi y suministro eléctrico regulado (110 V AC / 12 V DC / 5 V DC) en el laboratorio de pruebas.
- Se dispone de un motor eléctrico de baja potencia y de elementos seguros para simular cargas y desbalances controlados.
- Los sensores comerciales seleccionados ofrecen sensibilidad y frecuencia de muestreo suficientes a escala de prototipo.
- El equipo cuenta con entornos gratuitos o académicos para alojar el broker MQTT, backend, base de datos y servicio de inferencia sin costos recurrentes de nube.
- Los integrantes disponen de las herramientas de desarrollo requeridas (PlatformIO/Arduino IDE, Python, Git y stack web).

### 5.2 Restricciones
- **Tiempo:** Fecha límite inamovible asociada al cierre del semestre académico (`15/12/2026`).
- **Presupuesto:** Línea base de costos acotada a **\$5.600.000 COP** (valoración académica del esfuerzo a \$20.000 COP/h más \$380.000 COP de compras directas de hardware financiadas por el equipo).
- **Técnica:** Capacidad de memoria SRAM/Flash del ESP32 para el búfer offline y necesidad de preprocesamiento de señales para mitigar ruido eléctrico y mecánico.
- **Seguridad física:** Prohibición estricta de operar ejes giratorios sin resguardo, provocar cortocircuitos/sobrecargas térmicas o intervenir circuitos energizados sin aplicar lista de chequeo y supervisión de laboratorio.

---

## 6. Riesgos Iniciales de Alto Nivel

> El desglose exhaustivo de los 16 riesgos (`R01`–`R16`), su cuantificación VME y planes de respuesta se documentan en [05_Plan_Gestion_de_Riesgos.md](./05_Plan_Gestion_de_Riesgos.md).

| ID | Riesgo estratégico | Impacto potencial | Responsable principal |
| :---: | :--- | :--- | :--- |
| **R01 / R11** | Incompatibilidad eléctrica, daño o retraso de suministro en sensores, microcontrolador o motor. | **Alto** — Bloqueo del montaje y retraso en adquisición de datos. | Yulieth Tatiana Rengifo / Juan José Valencia |
| **R02** | Ruido eléctrico y vibraciones parásitas que contaminen las lecturas de corriente y acelerómetro. | **Alto** — Falsas alarmas y degradación de las entradas del modelo. | Yulieth Tatiana Rengifo / Juan José Valencia |
| **R03 / R04** | Insuficiencia o desbalance de datos etiquetados que impida alcanzar la meta de accuracy >= 88 %. | **Muy Alto** — Incumplimiento del criterio de aceptación central de IA. | Pedro José López Quiroz |
| **R06** | Inestabilidad de la red Wi-Fi del laboratorio o pérdida de paquetes durante demostraciones. | **Medio** — Datos desactualizados en dashboard o demora en alertas remotas. | Juan José Valencia Jiménez |
| **R08 / R10** | Cambios tardíos en requisitos de interfaz o sobrecarga académica cruzada entre asignaturas. | **Medio-Alto** — Retrabajo en frontend y cuellos de botella en integración. | Yulieth Tatiana Rengifo / Carlos Manuel Arango |

---

## 7. Resumen de Hitos Principales

| Hito | Entregable verificable principal | Semana del proyecto | Fecha objetivo |
| :--- | :--- | :---: | :---: |
| **Hito 1:** Aprobación de Inicio y Diseño Base | Acta de constitución firmada, EDT, historias de usuario, arquitectura y BOM validada. | Semana 2 | `28/09/2026` |
| **Hito 2:** Prototipo Hardware y Telemetría IoT | Circuito ensamblado, 4 variables calibradas, alerta local operativa y envío MQTT + BD funcionando. | Semana 6 | `26/10/2026` |
| **Hito 3:** Modelo de IA Entrenado y Servido | Dataset curado, modelo evaluado con accuracy >= 88 % y microservicio API de inferencia desplegado. | Semana 9 | `16/11/2026` |
| **Hito 4:** Integración Total (IoT + IA + Dashboard) | Plataforma conectada extremo a extremo, umbrales dinámicos, alertas remotas y pruebas funcionales aprobadas. | Semana 12 | `07/12/2026` |
| **Hito 5:** Sustentación Final y Cierre | Demostración en vivo del prototipo, manuales técnicos, cierre EVM y entrega oficial del repositorio. | Semana 13 | `15/12/2026` |

---

## 8. Catálogo Resumen de Historias de Usuario

| ID | Historia de usuario | Criterios clave de aceptación | Prioridad |
| :---: | :--- | :--- | :---: |
| **HU-01** | Como jefe de mantenimiento, quiero ver en tiempo real la temperatura, vibración, corriente y RPM del motor en un dashboard, para conocer su estado sin acercarme a la máquina. | • Actualización de las 4 variables con latencia < 2 s.<br>• Unidad de medida, estado operativo y gráfica de tendencia por variable.<br>• Indicación explícita cuando un sensor pierde conexión. | Alta (*Must*) |
| **HU-02** | Como operario, quiero recibir una alerta sonora y visual local (buzzer + LED) cuando una variable supere su umbral crítico, para reaccionar de inmediato aunque no esté frente al dashboard. | • Activación en < 2 s tras superar el umbral.<br>• Diferenciación visual entre nivel de advertencia y nivel crítico.<br>• Funcionamiento autónomo incluso sin conexión Wi-Fi. | Alta (*Must*) |
| **HU-03** | Como jefe de mantenimiento, quiero recibir notificaciones remotas ante una anomalía detectada, para enterarme de una posible falla estando fuera de la planta. | • Notificación con motor, variable afectada, valor y marca temporal.<br>• Envío en < 10 s desde la detección.<br>• Ventana configurable anti-repetición para evitar spam de alertas idénticas. | Media (*Should*) |
| **HU-04** | Como ingeniero de mantenimiento, quiero que el sistema clasifique automáticamente el tipo de falla mediante IA, para saber qué intervención técnica realizar. | • Accuracy global >= 88 % sobre conjunto de prueba independiente.<br>• Visualización de clase predicha y porcentaje de confianza.<br>• Tasa de falsas alarmas inferior a la de un umbral estático simple. | Alta (*Must*) |
| **HU-05** | Como jefe de mantenimiento, quiero configurar desde el dashboard los umbrales de temperatura, corriente y vibración del motor, para adaptar el sistema a distintas condiciones operativas. | • Edición y persistencia de umbrales sin reiniciar el microcontrolador.<br>• Validación de rangos permitidos y rechazo de valores inválidos.<br>• Reflejo efectivo de los nuevos umbrales en < 5 s. | Media (*Should*) |
| **HU-06** | Como analista de mantenimiento, quiero consultar y exportar el historial de lecturas y eventos por rango de fechas, para identificar patrones y sustentar decisiones. | • Filtros combinables por rango de fechas, variable y tipo de evento.<br>• Exportación íntegra de resultados en formato CSV.<br>• Conservación de datos históricos durante todo el ciclo del proyecto. | Media (*Should*) |
| **HU-07** | Como jefe de mantenimiento, quiero visualizar un indicador de "salud del motor" con su tendencia reciente, para planificar mantenimiento antes de una parada imprevista. | • Índice expresado en porcentaje (0–100 %) y semáforo verde/amarillo/rojo.<br>• Actualización automática en cada ventana de inferencia.<br>• Visualización de la curva de tendencia de los últimos 7 días. | Media (*Should*) |
| **HU-08** | Como técnico de campo, quiero que el dispositivo almacene lecturas localmente si cae la red Wi-Fi y las sincronice al reconectarse, para no perder eventos críticos. | • Búfer local capaz de retener como mínimo 30 minutos de telemetría.<br>• Reenvío en orden cronológico estricto al restablecerse la red.<br>• Cero pérdida de eventos críticos ocurridos durante la desconexión. | Media (*Should*) |

---

## 9. Autoridad Asignada y Aprobación del Acta

### 9.1 Nivel de autoridad de la Gerente del Proyecto
Se designa a **Yulieth Tatiana Rengifo** como Gerente del Proyecto, con autoridad para:
1. Coordinar la asignación semanal de tareas y balancear cargas entre los cuatro integrantes según el cronograma y la matriz RACI.
2. Controlar la línea base de alcance, cronograma y costos (**BAC: \$5.600.000 COP**), escalando cualquier cambio estructural de alcance a los docentes patrocinadores.
3. Autorizar el uso justificado de la **Reserva de Contingencia (\$1.380.000 COP)** cuando se active formalmente un disparador documentado en el Plan de Gestión de Riesgos.

### 9.2 Registro de Firmas y Compromiso del Equipo

| Rol en el proyecto | Nombre completo | Institución / Identificación | Estado |
| :--- | :--- | :--- | :---: |
| **Gerente del Proyecto (PM)** | Yulieth Tatiana Rengifo | Estudiante Ing. de Sistemas — Universidad del Valle | Firmado / Aprobado |
| **Product Owner (PO)** | Carlos Manuel Arango | Estudiante Ing. de Sistemas — Universidad del Valle | Firmado / Aprobado |
| **Scrum Master / Líder IoT & Web** | Juan José Valencia Jiménez | Estudiante Ing. de Sistemas — Universidad del Valle | Firmado / Aprobado |
| **Líder de IA, Datos y QA** | Pedro José López Quiroz | Estudiante Ing. de Sistemas — Cód. `2359423` — Univalle | Firmado / Aprobado |
| **Patrocinio / Evaluación Académica** | Docentes de Gestión de Proyectos y Proyecto Integrador II | Escuela de Ingeniería de Sistemas y Computación — Univalle | Revisión académica |
