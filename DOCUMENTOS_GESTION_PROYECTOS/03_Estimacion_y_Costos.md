# 03. Plan de Estimación de Esfuerzo, Recursos y Presupuesto (Costos)

> **Navegación:** [Inicio (README)](../README.md) · [01. Acta](./01_Acta_de_Constitucion.md) · [02. EDT y Alcance](./02_EDT_y_Alcance.md) · **03. Estimación y Costos** · [04. Cronograma](./04_Cronograma.md) · [05. Gestión de Riesgos](./05_Plan_Gestion_de_Riesgos.md) · [06. Plan de Calidad](./06_Plan_de_Calidad.md) · [07. Seguimiento EVM](./07_Seguimiento_Semanal_EVM.md)

---

## 1. Enfoque Metodológico de Estimación

Para garantizar precisión tanto a nivel de funcionalidades de usuario como de paquetes técnicos de trabajo, el proyecto combina **tres técnicas complementarias** alineadas con PMBOK y Scrum:

1. **Estimación Relativa Ágil (*Planning Poker* — Top-Down funcional):**
   - Aplicada sobre las **8 Historias de Usuario (`HU-01` a `HU-08`)** utilizando la escala Fibonacci modificada (`1, 2, 3, 5, 8, 13, 21`).
   - Volumen funcional total estimado: **54 Story Points (SP)** distribuidos en 6 Sprints (velocidad objetivo promedio de **9 SP/Sprint**, equivalente a ~4,44 horas base por punto de historia).
2. **Estimación por Tres Valores — PERT (*Bottom-Up* sobre la EDT):**
   - Aplicada a cada uno de los **20 paquetes de trabajo** considerando escenarios Optimista ($O$), Más Probable ($M$) y Pesimista ($P$) bajo distribución Beta:
     $$E = \frac{O + 4M + P}{6}, \qquad \sigma = \frac{P - O}{6}, \qquad \sigma^2 = \left(\frac{P - O}{6}\right)^2$$
   - Permite capturar la asimetría del riesgo técnico en calibración electrónica (`1.3`) y entrenamiento de IA (`3.2`), donde el retrabajo potencial desplaza el escenario pesimista hacia la derecha.
3. **Estimación Ascendente (*Bottom-Up*) de Costos Directos y Reservas:**
   - Valoración paramétrica de la hora-equipo académica a **\$20.000 COP/hora** (consistente con el Plan de Gestión de Riesgos), más cotización de componentes electrónicos locales (**BOM: \$380.000 COP**), acciones preventivas de riesgos críticos (**\$420.000 COP**) y reservas por Valor Monetario Esperado (VME).

---

## 2. Estimación Ágil por Puntos de Historia

| ID | Historia de Usuario | Complejidad Técnica | Incertidumbre | Story Points | Esfuerzo Equivalente Apróx. |
| :---: | :--- | :---: | :---: | :---: | :---: |
| **HU-01** | Monitoreo multivariable en tiempo real (< 2 s) | Media-Alta | Media | **8 SP** | ~36 h |
| **HU-02** | Alertas locales autónomas (buzzer + LED) | Baja-Media | Baja | **5 SP** | ~22 h |
| **HU-03** | Notificaciones remotas con ventana anti-spam | Media | Baja | **5 SP** | ~22 h |
| **HU-04** | Clasificación de fallas mediante IA (>= 88 %) | Alta | Alta | **13 SP** | ~58 h |
| **HU-05** | Configuración dinámica de umbrales desde web | Media | Media | **5 SP** | ~22 h |
| **HU-06** | Consulta filtrada de historial y exportación CSV | Media | Baja | **5 SP** | ~22 h |
| **HU-07** | Indicador porcentual de salud del motor (RUL 7d) | Media | Media | **5 SP** | ~22 h |
| **HU-08** | Búfer local offline (>= 30 min) y resincronización | Media-Alta | Media | **8 SP** | ~36 h |
| — | **Total Product Backlog** | — | — | **54 SP** | **240 h base** |

---

## 3. Estimación por Tres Valores (PERT) por Paquete de la EDT

| EDT | Paquete de trabajo | % EDT | Optimista ($O$) | Más Probable ($M$) | Pesimista ($P$) | Esperado ($E$) | Desv. Est. ($\sigma$) | Varianza ($\sigma^2$) |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1.1** | Diseño y selección de componentes | 5 % | 8 h | 11 h | 20 h | **12 h** | 2,00 h | 4,00 |
| **1.2** | Montaje del circuito y sensores | 8 % | 14 h | 18 h | 28 h | **19 h** | 2,33 h | 5,44 |
| **1.3** | Lectura y calibración de cuatro variables | 8 % | 13 h | 18 h | 29 h | **19 h** | 2,67 h | 7,11 |
| **1.4** | Alertas locales y prueba de seguridad | 4 % | 7 h | 9 h | 17 h | **10 h** | 1,67 h | 2,78 |
| **2.1** | Transmisión MQTT/HTTP y búfer offline | 6 % | 10 h | 13 h | 22 h | **14 h** | 2,00 h | 4,00 |
| **2.2** | Backend y recepción de telemetría | 4 % | 7 h | 9 h | 17 h | **10 h** | 1,67 h | 2,78 |
| **2.3** | Base de datos e historial | 5 % | 8 h | 11 h | 20 h | **12 h** | 2,00 h | 4,00 |
| **3.1** | Preparación y etiquetado de datos | 6 % | 9 h | 13 h | 23 h | **14 h** | 2,33 h | 5,44 |
| **3.2** | Entrenamiento del modelo de IA | 8 % | 14 h | 19 h | 30 h | **20 h** | 2,67 h | 7,11 |
| **3.3** | Evaluación y servicio de inferencia | 6 % | 10 h | 13 h | 22 h | **14 h** | 2,00 h | 4,00 |
| **4.1** | Diseño de interfaz y estado del motor | 5 % | 8 h | 11 h | 20 h | **12 h** | 2,00 h | 4,00 |
| **4.2** | Gráficas, historial, filtros y exportación | 6 % | 10 h | 13 h | 22 h | **14 h** | 2,00 h | 4,00 |
| **4.3** | Configuración de umbrales y notificaciones | 6 % | 10 h | 14 h | 24 h | **15 h** | 2,33 h | 5,44 |
| **4.4** | Indicador de salud del motor (RUL) | 3 % | 4 h | 6 h | 14 h | **7 h** | 1,67 h | 2,78 |
| **5.1** | Integración de componentes | 4 % | 6 h | 9 h | 18 h | **10 h** | 2,00 h | 4,00 |
| **5.2** | Pruebas funcionales y de rendimiento | 4 % | 6 h | 8 h | 16 h | **9 h** | 1,67 h | 2,78 |
| **5.3** | Corrección de errores y validación final | 2 % | 3 h | 4 h | 11 h | **5 h** | 1,33 h | 1,78 |
| **6.1** | Planificación, seguimiento y riesgos | 3 % | 5 h | 7 h | 9 h | **7 h** | 0,67 h | 0,44 |
| **6.2** | Documentación técnica y manuales | 4 % | 7 h | 9 h | 17 h | **10 h** | 1,67 h | 2,78 |
| **6.3** | Repositorio, sustentación y cierre | 3 % | 5 h | 7 h | 9 h | **7 h** | 0,67 h | 0,44 |
| — | **Total Esfuerzo Base EDT** | **100 %** | **164 h** | **222 h** | **390 h** | **240 h** | **8,67 h** | **75,11** |

### Interpretación Estadística del Esfuerzo
Asumiendo independencia entre paquetes de trabajo, la desviación estándar agregada del esfuerzo base es $\sigma_{\text{total}} = \sqrt{75{,}11} \approx 8{,}67\text{ h}$:
- **Intervalo al 68 % de confianza ($E \pm 1\sigma$):** `231,3 h` a `248,7 h`.
- **Intervalo al 95 % de confianza ($E \pm 2\sigma$):** `222,7 h` a `257,3 h`.
- Al incorporar explícitamente **21 horas adicionales de mitigación preventiva** para los riesgos rojos (`R01`–`R04`), el plan operativo cubre **261 horas-equipo**, superando el límite superior del 95 % de confianza del esfuerzo base.

---

## 4. Estimación de Recursos Humanos y Carga por Integrante

Se adopta una tarifa de valoración interna académica uniforme de **\$20.000 COP / hora-equipo** para los cuatro perfiles de Ingeniería de Sistemas:

| Integrante | Rol principal | Horas Base EDT | Horas Mitigación Preventiva | Horas Totales Asignadas | % Carga Equipo | Dedicación Media (13 sem.) | Costo Valorado (COP) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Yulieth Tatiana Rengifo** | Project Manager & Hardware | 55 h | 5 h (`R01`, `R02`) | **60 h** | 23,0 % | 4,6 h/sem | \$1.200.000 |
| **Carlos Manuel Arango** | Product Owner & UI / Validación | 51 h | 0 h | **51 h** | 19,5 % | 3,9 h/sem | \$1.020.000 |
| **Juan José Valencia Jiménez** | Scrum Master & Líder IoT / Web | 71 h | 5 h (`R01`, `R02`) | **76 h** | 29,1 % | 5,8 h/sem | \$1.520.000 |
| **Pedro José López Quiroz** | Líder de IA, Datos y QA | 63 h | 11 h (`R03`, `R04`) | **74 h** | 28,4 % | 5,7 h/sem | \$1.480.000 |
| **Total Equipo (4 miembros)** | — | **240 h** | **21 h** | **261 h** | **100,0 %** | **20,1 h/sem** | **\$5.220.000** |

---

## 5. Estimación de Costos Directos — Lista de Materiales (BOM e Infraestructura)

| Ítem | Componente / Recurso Directo | Paquete EDT | Cant. | Costo Unitario Est. (COP) | Subtotal (COP) |
| :---: | :--- | :---: | :---: | :---: | :---: |
| **M01** | Microcontrolador Wi-Fi `ESP32 DevKit V1` (1 principal + 1 respaldo stock crítico) | `1.2` | 2 | \$28.000 | \$56.000 |
| **M02** | Sensores de vibración triaxial (`MPU6050` + `ADXL345` para contraste) | `1.2` | 1 kit | \$28.000 | \$28.000 |
| **M03** | Sensores de temperatura (`DS18B20` sonda impermeable + termopar `MAX6675`) | `1.2` | 1 kit | \$36.000 | \$36.000 |
| **M04** | Sensores de corriente (`ACS712-20A` + pinza no invasiva `SCT-013-030`) | `1.2` | 1 kit | \$52.000 | \$52.000 |
| **M05** | Sensor óptico ranurado infrarrojo (`FC-03` / `TCRT5000`) + disco codificador RPM | `1.2` | 1 kit | \$18.000 | \$18.000 |
| **M06** | Motor eléctrico DC de baja potencia con base y acople para banco de pruebas | `1.2` | 1 | \$85.000 | \$85.000 |
| **M07** | Fuente conmutada 12V/5V, reguladores `LM2596` y módulo relé optoacoplado | `1.2` | 1 kit | \$48.000 | \$48.000 |
| **M08** | Alertas locales y seguridad (buzzer, LEDs, borneras, cables apantallados, guarda acrílica) | `1.2` | 1 lote | \$57.000 | \$57.000 |
| **M09** | Servicios Cloud / Broker MQTT / Hosting Backend y BD (capa académica gratuita) | `2.2` / `2.3` | Global | \$0 | \$0 |
| — | **Total Costos Directos de Materiales (BOM)** | — | — | — | **\$380.000** |

---

## 6. Consolidación de Cuentas de Control y Línea Base de Costos (BAC)

### 6.1 Desglose Financiero por Paquete y Cuenta de Control

| Código | Entregable / Paquete de Trabajo | Costo Esfuerzo Base | Mitigación Preventiva (`R01`–`R04`) | Costo Materiales (BOM) | **Presupuesto BAC Asignado** | % del BAC |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: |
| **1** | **Hardware y adquisición de datos** | **\$1.200.000** | **\$200.000** | **\$380.000** | **\$1.780.000** | **31,79 %** |
| `1.1` | Diseño y selección de componentes | \$240.000 | \$120.000 (`R01`, 6 h) | \$0 | \$360.000 | 6,43 % |
| `1.2` | Montaje del circuito y sensores | \$380.000 | \$0 | \$380.000 | \$760.000 | 13,57 % |
| `1.3` | Lectura y calibración de cuatro variables | \$380.000 | \$80.000 (`R02`, 4 h) | \$0 | \$460.000 | 8,21 % |
| `1.4` | Alertas locales y prueba de seguridad | \$200.000 | \$0 | \$0 | \$200.000 | 3,57 % |
| **2** | **Comunicación IoT y almacenamiento** | **\$720.000** | **\$0** | **\$0** | **\$720.000** | **12,86 %** |
| `2.1` | Transmisión MQTT/HTTP y búfer offline | \$280.000 | \$0 | \$0 | \$280.000 | 5,00 % |
| `2.2` | Backend y recepción de telemetría | \$200.000 | \$0 | \$0 | \$200.000 | 3,57 % |
| `2.3` | Base de datos e historial | \$240.000 | \$0 | \$0 | \$240.000 | 4,29 % |
| **3** | **Modelo de inteligencia artificial** | **\$960.000** | **\$220.000** | **\$0** | **\$1.180.000** | **21,07 %** |
| `3.1` | Preparación y etiquetado de datos | \$280.000 | \$120.000 (`R03`, 6 h) | \$0 | \$400.000 | 7,14 % |
| `3.2` | Entrenamiento del modelo de IA | \$400.000 | \$100.000 (`R04`, 5 h) | \$0 | \$500.000 | 8,93 % |
| `3.3` | Evaluación y servicio de inferencia | \$280.000 | \$0 | \$0 | \$280.000 | 5,00 % |
| **4** | **Dashboard y alertas remotas** | **\$960.000** | **\$0** | **\$0** | **\$960.000** | **17,14 %** |
| `4.1` | Diseño de interfaz y estado del motor | \$240.000 | \$0 | \$0 | \$240.000 | 4,29 % |
| `4.2` | Gráficas, historial, filtros y exportación | \$280.000 | \$0 | \$0 | \$280.000 | 5,00 % |
| `4.3` | Configuración de umbrales y notificaciones | \$300.000 | \$0 | \$0 | \$300.000 | 5,36 % |
| `4.4` | Indicador de salud del motor (RUL) | \$140.000 | \$0 | \$0 | \$140.000 | 2,50 % |
| **5** | **Integración, pruebas y validación** | **\$480.000** | **\$0** | **\$0** | **\$480.000** | **8,57 %** |
| `5.1` | Integración de componentes | \$200.000 | \$0 | \$0 | \$200.000 | 3,57 % |
| `5.2` | Pruebas funcionales y de rendimiento | \$180.000 | \$0 | \$0 | \$180.000 | 3,21 % |
| `5.3` | Corrección de errores y validación final | \$100.000 | \$0 | \$0 | \$100.000 | 1,79 % |
| **6** | **Gestión y documentación** | **\$480.000** | **\$0** | **\$0** | **\$480.000** | **8,57 %** |
| `6.1` | Planificación, seguimiento y riesgos | \$140.000 | \$0 | \$0 | \$140.000 | 2,50 % |
| `6.2` | Documentación técnica y manuales | \$200.000 | \$0 | \$0 | \$200.000 | 3,57 % |
| `6.3` | Repositorio, sustentación y cierre | \$140.000 | \$0 | \$0 | \$140.000 | 2,50 % |
| — | **TOTAL LÍNEA BASE DE COSTOS (BAC)** | **\$4.800.000** | **\$420.000** | **\$380.000** | **\$5.600.000** | **100,00 %** |

### 6.2 Estructura Agregada del Presupuesto según Estándar PMI

```mermaid
flowchart BT
    WP["Estimaciones de Paquetes EDT (240 h)<br/>$4.800.000 COP"]
    BOM["Costos Directos Hardware BOM<br/>$380.000 COP"]
    MIT["Mitigación Preventiva Riesgos Rojos (21 h)<br/>$420.000 COP"]
    BAC["LÍNEA BASE DE COSTOS (BAC para EVM)<br/>$5.600.000 COP"]
    CR["Reserva de Contingencia (Riesgos R05-R16 por VME)<br/>$1.380.000 COP"]
    AUTH["Presupuesto Autorizado de Ejecución<br/>$6.980.000 COP"]
    MR["Reserva de Gestión (5% imprevistos desconocidos)<br/>$349.000 COP"]
    TOT["PRESUPUESTO TOTAL DEL PROYECTO<br/>$7.329.000 COP"]

    WP & BOM & MIT --> BAC
    BAC & CR --> AUTH
    AUTH & MR --> TOT
```

| Nivel Presupuestal | Concepto | Valor (COP) | Regla de Gobernanza |
| :--- | :--- | :---: | :--- |
| **1. Línea Base de Desempeño (BAC)** | Esfuerzo EDT + BOM + Mitigación preventiva | **\$5.600.000** | Referencia oficial para medir **PV, EV y AC** en el seguimiento semanal EVM. |
| **2. Reserva de Contingencia** | VME de riesgos aceptados/monitoreados (`R05`–`R16`) | **\$1.380.000** | Administrada por la PM únicamente si se activa un disparador documentado. |
| **Subtotal Operativo** | **BAC + Reserva de Contingencia** | **\$6.980.000** | Techo autorizado bajo control de la Gerencia del Proyecto. |
| **3. Reserva de Gestión (5 %)** | Imprevistos desconocidos (*unknown-unknowns*) | **\$349.000** | Requiere aprobación explícita del Patrocinio Académico para incorporarse al BAC. |
| **Presupuesto Total** | **Costo total estimado del proyecto** | **\$7.329.000** | Presupuesto global de referencia académica. |
