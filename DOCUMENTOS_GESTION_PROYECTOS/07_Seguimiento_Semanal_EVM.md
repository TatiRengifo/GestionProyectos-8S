# 07. Seguimiento Semanal y Gestión del Valor Ganado (EVM)

> **Navegación:** [Inicio (README)](../README.md) · [01. Acta](./01_Acta_de_Constitucion.md) · [02. EDT y Alcance](./02_EDT_y_Alcance.md) · [03. Estimación y Costos](./03_Estimacion_y_Costos.md) · [04. Cronograma](./04_Cronograma.md) · [05. Gestión de Riesgos](./05_Plan_Gestion_de_Riesgos.md) · [06. Plan de Calidad](./06_Plan_de_Calidad.md) · **07. Seguimiento EVM**

---

## 1. Parámetros de Control y Tablero Ejecutivo al Corte

| Parámetro de Control | Valor de Referencia / Resultado |
| :--- | :--- |
| **Línea Base de Costos (BAC — *Budget at Completion*)** | **\$5.600.000 COP** |
| **Reserva de Contingencia disponible (`R05`–`R16`)** | **\$1.380.000 COP** *(no consumida; respaldo disponible)* |
| **Horizonte del proyecto** | `15/09/2026` – `15/12/2026` (13 semanas calendario) |
| **Fecha oficial de corte actual** | **`01/12/2026`** (cierre completo de **Semana 11**: `24/11 – 30/11/2026`) |
| **Valor Planificado acumulado (`PV`)** | **\$5.084.000 COP** (`90,79 %` del BAC) |
| **Valor Ganado acumulado (`EV`)** | **\$4.982.000 COP** (`88,96 %` de avance físico real certificado) |
| **Costo Real acumulado (`AC`)** | **\$5.100.000 COP** |
| **Variación del Cronograma (`SV = EV - PV`)** | **-\$102.000 COP** (`SPI = 0,980` — 🟢/🟡 Dentro de tolerancia >= 0,95) |
| **Variación del Costo (`CV = EV - AC`)** | **-\$118.000 COP** (`CPI = 0,977` — 🟡 Dentro de tolerancia >= 0,95) |
| **Estimación a la Conclusión típica (`EAC = BAC / CPI`)** | **\$5.732.637 COP** (`VAC = -\$132.637 COP`, cubierto ampliamente por contingencia) |
| **Hitos completados a la fecha** | ✅ **Hito 1** (`S02`), ✅ **Hito 2** (`S06`), ✅ **Hito 3** (`S09`) · 🔄 **Hito 4** en cierre (`S12`) |

### Reglas de Gobernanza y Semáforos EVM
- 🟢 **Desempeño Óptimo:** `SPI >= 0,98` y `CPI >= 0,98` — Continuar según línea base.
- 🟡 **Zona de Atención Preventiva:** `0,95 <= SPI < 0,98` o `0,95 <= CPI < 0,98` — Ajuste táctico interno de horas/prioridades dentro del sprint sin alterar alcance.
- 🔴 **Desviación Crítica:** `SPI < 0,95` o `CPI < 0,95` — Plan correctivo formal (*fast-tracking* / *crashing*) y evaluación de uso de Reserva de Contingencia.

---

## 2. Fórmulas Oficiales de Valor Ganado Aplicadas

- **Variaciones básicas:**
  $$SV = EV - PV, \qquad CV = EV - AC$$
- **Índices de eficiencia:**
  $$SPI = \frac{EV}{PV}, \qquad CPI = \frac{EV}{AC}$$
- **Pronósticos a la conclusión ($EAC$, $ETC$, $VAC$) e índice de trabajo restante ($TCPI$):**
  $$EAC_{\text{típico}} = \frac{BAC}{CPI}, \qquad EAC_{\text{atípico}} = AC + (BAC - EV), \qquad EAC_{\text{combinado}} = AC + \frac{BAC - EV}{CPI \times SPI}$$
  $$ETC = EAC - AC, \qquad VAC = BAC - EAC, \qquad TCPI_{BAC} = \frac{BAC - EV}{BAC - AC}, \qquad TCPI_{EAC} = \frac{BAC - EV}{EAC - AC}$$

---

## 3. Serie Histórica de Seguimiento Semanal (`S01` a `S11` — Corte `01/12/2026`)

| Semana | Corte | PV Acum. | EV Acum. | AC Acum. | SV (`EV-PV`) | CV (`EV-AC`) | SPI | CPI | EAC (`BAC/CPI`) | ETC (`EAC-AC`) | VAC (`BAC-EAC`) | TCPI (`BAC`) | Estado |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **S01** | `21/09` | \$236.000 | \$236.000 | \$230.000 | \$0 | +\$6.000 | 1,000 | 1,026 | \$5.457.627 | \$5.227.627 | +\$142.373 | 0,999 | 🟢 |
| **S02** | `28/09` | \$474.000 | \$474.000 | \$470.000 | \$0 | +\$4.000 | 1,000 | 1,009 | \$5.552.743 | \$5.082.743 | +\$47.257 | 0,999 | 🟢 **H1** |
| **S03** | `05/10` | \$930.000 | \$914.000 | \$935.000 | -\$16.000 | -\$21.000 | 0,983 | 0,978 | \$5.728.665 | \$4.793.665 | -\$128.665 | 1,005 | 🟡 |
| **S04** | `12/10` | \$1.564.000 | \$1.524.000 | \$1.570.000 | -\$40.000 | -\$46.000 | 0,974 | 0,971 | \$5.769.029 | \$4.199.029 | -\$169.029 | 1,011 | 🟡 |
| **S05** | `19/10` | \$2.134.000 | \$2.104.000 | \$2.160.000 | -\$30.000 | -\$56.000 | 0,986 | 0,974 | \$5.749.049 | \$3.589.049 | -\$149.049 | 1,016 | 🟡 |
| **S06** | `26/10` | \$2.611.000 | \$2.611.000 | \$2.650.000 | \$0 | -\$39.000 | 1,000 | 0,985 | \$5.683.646 | \$3.033.646 | -\$83.646 | 1,013 | 🟢 **H2** |
| **S07** | `02/11` | \$3.265.000 | \$3.235.000 | \$3.300.000 | -\$30.000 | -\$65.000 | 0,991 | 0,980 | \$5.712.519 | \$2.412.519 | -\$112.519 | 1,028 | 🟢 |
| **S08** | `09/11` | \$3.797.000 | \$3.747.000 | \$3.840.000 | -\$50.000 | -\$93.000 | 0,987 | 0,976 | \$5.738.991 | \$1.898.991 | -\$138.991 | 1,053 | 🟡 |
| **S09** | `16/11` | \$4.246.000 | \$4.206.000 | \$4.295.000 | -\$40.000 | -\$89.000 | 0,991 | 0,979 | \$5.718.497 | \$1.423.497 | -\$118.497 | 1,068 | 🟡 **H3** |
| **S10** | `23/11` | \$4.636.000 | \$4.586.000 | \$4.690.000 | -\$50.000 | -\$104.000 | 0,989 | 0,978 | \$5.726.995 | \$1.036.995 | -\$126.995 | 1,114 | 🟡 |
| **S11** | `30/11` | **\$5.084.000** | **\$4.982.000** | **\$5.100.000** | **-\$102.000** | **-\$118.000** | **0,980** | **0,977** | **\$5.732.637** | **\$632.637** | **-\$132.637** | **1,236** | 🟡 **Actual** |
| *S12* | *07/12* | *\$5.408.000* | *Proy. Hito 4* | — | — | — | — | — | — | — | — | — | ⏳ *Plan* |
| *S13* | *15/12* | *\$5.600.000* | *Proy. Cierre* | — | — | — | — | — | — | — | — | — | ⏳ *Plan* |

---

## 4. Gráficas de Control Visual (Curvas S e Índices)

### 4.1 Comparativa de Curvas S (`PV`, `EV` y `AC` Acumulados hasta Semana 11, en Miles de COP)

```mermaid
xychart-beta
    title "Curvas S Acumuladas S01-S11: PV vs EV vs AC (Miles de COP)"
    x-axis ["S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09", "S10", "S11"]
    y-axis "Miles de COP" 0 --> 5600
    line [236, 474, 930, 1564, 2134, 2611, 3265, 3797, 4246, 4636, 5084]
    line [236, 474, 914, 1524, 2104, 2611, 3235, 3747, 4206, 4586, 4982]
    line [230, 470, 935, 1570, 2160, 2650, 3300, 3840, 4295, 4690, 5100]
```

> **Orden de las series:** Serie 1 = `PV` (\$5.084k en S11) · Serie 2 = `EV` (\$4.982k en S11) · Serie 3 = `AC` (\$5.100k en S11).

### 4.2 Evolución Histórica de Eficiencia (`SPI` y `CPI` multiplicados × 100)

```mermaid
xychart-beta
    title "Evolución de Índices SPI y CPI (% de Eficiencia, Meta = 100)"
    x-axis ["S01", "S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09", "S10", "S11"]
    y-axis "Índice (%)" 90 --> 105
    line [100.0, 100.0, 98.3, 97.4, 98.6, 100.0, 99.1, 98.7, 99.1, 98.9, 98.0]
    line [102.6, 100.9, 97.8, 97.1, 97.4, 98.5, 98.0, 97.6, 97.9, 97.8, 97.7]
```

> **Orden de las series:** Serie 1 = `SPI × 100` (cierra S11 en `98,0 %`) · Serie 2 = `CPI × 100` (cierra S11 en `97,7 %`). En toda la ventana del proyecto ambos indicadores se han mantenido por encima del límite crítico del `95,0 %`.

---

## 5. Estado Detallado por Paquete de Trabajo al Corte (`01/12/2026` — Fin Semana 11)

| EDT | Paquete de Trabajo | BAC Paquete | % Plan S11 | PV a S11 | % Real S11 | EV a S11 | AC a S11 | SV (`EV-PV`) | CV (`EV-AC`) | Estado |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1.1** | Diseño y selección de componentes | \$360.000 | 100 % | \$360.000 | **100 %** | \$360.000 | \$355.000 | \$0 | +\$5.000 | ✅ Cerrado |
| **1.2** | Montaje del circuito y sensores | \$760.000 | 100 % | \$760.000 | **100 %** | \$760.000 | \$775.000 | \$0 | -\$15.000 | ✅ Cerrado |
| **1.3** | Lectura y calibración de cuatro variables | \$460.000 | 100 % | \$460.000 | **100 %** | \$460.000 | \$490.000 | \$0 | -\$30.000 | ✅ Cerrado |
| **1.4** | Alertas locales y prueba de seguridad | \$200.000 | 100 % | \$200.000 | **100 %** | \$200.000 | \$195.000 | \$0 | +\$5.000 | ✅ Cerrado |
| **2.1** | Transmisión MQTT/HTTP y búfer offline | \$280.000 | 100 % | \$280.000 | **100 %** | \$280.000 | \$290.000 | \$0 | -\$10.000 | ✅ Cerrado |
| **2.2** | Backend y recepción de telemetría | \$200.000 | 100 % | \$200.000 | **100 %** | \$200.000 | \$200.000 | \$0 | \$0 | ✅ Cerrado |
| **2.3** | Base de datos e historial | \$240.000 | 100 % | \$240.000 | **100 %** | \$240.000 | \$240.000 | \$0 | \$0 | ✅ Cerrado |
| **3.1** | Preparación y etiquetado de datos | \$400.000 | 100 % | \$400.000 | **100 %** | \$400.000 | \$425.000 | \$0 | -\$25.000 | ✅ Cerrado |
| **3.2** | Entrenamiento del modelo de IA | \$500.000 | 100 % | \$500.000 | **100 %** | \$500.000 | \$520.000 | \$0 | -\$20.000 | ✅ Cerrado |
| **3.3** | Evaluación y servicio de inferencia | \$280.000 | 100 % | \$280.000 | **100 %** | \$280.000 | \$280.000 | \$0 | \$0 | ✅ Cerrado |
| **4.1** | Diseño de interfaz y estado del motor | \$240.000 | 100 % | \$240.000 | **100 %** | \$240.000 | \$245.000 | \$0 | -\$5.000 | ✅ Cerrado |
| **4.2** | Gráficas, historial, filtros y exportación | \$280.000 | 100 % | \$280.000 | **100 %** | \$280.000 | \$285.000 | \$0 | -\$5.000 | ✅ Cerrado |
| **4.3** | Configuración de umbrales y notificaciones | \$300.000 | 100 % | \$300.000 | **90 %** | \$270.000 | \$280.000 | -\$30.000 | -\$10.000 | 🔄 Ajuste SMTP |
| **4.4** | Indicador de salud del motor (RUL) | \$140.000 | 100 % | \$140.000 | **85 %** | \$119.000 | \$125.000 | -\$21.000 | -\$6.000 | 🔄 Ajuste curva 7d |
| **5.1** | Integración de componentes | \$200.000 | 70 % | \$140.000 | **55 %** | \$110.000 | \$115.000 | -\$30.000 | -\$5.000 | 🔄 En ejecución |
| **5.2** | Pruebas funcionales y de rendimiento | \$180.000 | 30 % | \$54.000 | **20 %** | \$36.000 | \$40.000 | -\$18.000 | -\$4.000 | 🔄 En ejecución |
| **5.3** | Corrección de errores y validación final | \$100.000 | 0 % | \$0 | **0 %** | \$0 | \$0 | \$0 | \$0 | ⏳ Inicia S12 |
| **6.1** | Planificación, seguimiento y riesgos | \$140.000 | 90 % | \$126.000 | **90 %** | \$126.000 | \$125.000 | \$0 | +\$1.000 | 🔄 Al día |
| **6.2** | Documentación técnica y manuales | \$200.000 | 55 % | \$110.000 | **50 %** | \$100.000 | \$95.000 | -\$10.000 | +\$5.000 | 🔄 En redacción |
| **6.3** | Repositorio, sustentación y cierre | \$140.000 | 10 % | \$14.000 | **15 %** | \$21.000 | \$20.000 | +\$7.000 | +\$1.000 | 🔄 Estandarizando |
| — | **TOTAL CONSOLIDADO CORTE S11** | **\$5.600.000** | **90,79 %** | **\$5.084.000** | **88,96 %** | **\$4.982.000** | **\$5.100.000** | **-\$102.000** | **-\$118.000** | **🟡 Controlado** |

---

## 6. Análisis Comparativo de Pronósticos de Cierre (Forecasting)

| Escenario de Pronóstico | Fórmula | EAC Proyectado | ETC Restante | VAC (`BAC - EAC`) | Interpretación Gerencial |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **1. Variaciones atípicas** (eficiencia original para el resto) | $AC + (BAC - EV)$ | **\$5.718.000** | \$618.000 | -\$118.000 | Escenario optimista si las 2 semanas finales se ejecutan exactamente a costo nominal. |
| **2. Variaciones típicas de costo** *(pronóstico oficial adoptado)* | $\dfrac{BAC}{CPI}$ | **\$5.732.637** | \$632.637 | -\$132.637 | Escenario más realista manteniendo la eficiencia histórica acumulada (`CPI = 0,977`). |
| **3. Variaciones combinadas (costo + tiempo)** | $AC + \dfrac{BAC - EV}{CPI \times SPI}$ | **\$5.745.588** | \$645.588 | -\$145.588 | Escenario conservador considerando la presión de cierre del cronograma antes del `15/12/2026`. |

### Lectura del Índice TCPI
- **$TCPI_{BAC} = 1{,}236$:** Para cerrar exactamente en \$5.600.000 COP sin tocar reservas, el equipo tendría que rendir un 23,6 % más eficiente en las dos semanas finales, lo cual es exigente durante pruebas de integración.
- **$TCPI_{EAC} = 0{,}977$:** En cambio, frente al `EAC` típico (\$5.732.637 COP), basta con sostener el ritmo actual (`0,977`). El diferencial proyectado de **\$132.637 COP** representa apenas el **9,6 % de la Reserva de Contingencia disponible (\$1.380.000 COP)**, confirmando plena solvencia presupuestal del proyecto.

---

## 7. Bitácora Resumida de Causas y Plan de Acción para Semanas 12–13

### 7.1 Explicación de las variaciones históricas (`S01`–`S11`)
1. **Sprint 1 (`S01`–`S02`):** Cumplimiento al 100 % del **Hito 1** (`SPI = 1,000`, `CPI = 1,009`) con ligera economía de esfuerzo en el levantamiento inicial.
2. **Sprint 2 (`S03`–`S04`):** Leve variación negativa en costo (`CV = -$46.000`) y tiempo (`SV = -$40.000`) por compra de borneras adicionales de sujeción en `1.2` y horas extra de filtrado de interferencia electromagnética sobre el sensor de corriente y vibración en `1.3` (`R02`).
3. **Sprint 3 (`S05`–`S06`):** Recuperación total del cronograma (`SPI = 1,000`) al cierre del **Hito 2** gracias a la paralelización del firmware MQTT y búfer local en el ESP32 (`2.1`).
4. **Sprint 4 (`S07`–`S08`):** Esfuerzo adicional (+2,2 h valoradas en -\$45.000 COP combinados entre `3.1` y `3.2`) dedicado al balanceo de clases y ajuste de hiperparámetros para superar holgadamente la barrera del 88 % de *accuracy* (`90,4 %` obtenido).
5. **Sprint 5 y mitad del Sprint 6 (`S09`–`S11`):** **Hito 3** aprobado en `S09`. Al cierre de `S11` (`30/11/2026`), queda un remanente menor del 10 % en notificaciones remotas (`4.3`, ajuste de ventana anti-spam SMTP) y del 15 % en la gráfica de tendencia de 7 días (`4.4`), generando el `SV = -$102.000 COP` (`SPI = 0,980`).

### 7.2 Plan de Acción Inmediato (`01/12/2026` – `15/12/2026`)
1. **Semana 12 (`01/12 – 07/12` — Cierre Hito 4):**
   - **Juan José Valencia y Carlos Manuel Arango:** Cerrar en las primeras 48 horas el 10 % restante de `4.3` (`CP-10`) y el 15 % de `4.4` (`CP-11`).
   - **Pedro José López, Juan José Valencia y Yulieth Tatiana Rengifo:** Completar la corrida de estabilidad de 60 minutos en banco (`5.1` y `5.2`, `CP-12`) con los 4 sensores y el servicio de IA conectados simultáneamente.
2. **Semana 13 (`08/12 – 15/12` — Cierre Hito 5):**
   - Cerrar correcciones menores y sesión de validación con usuario (`5.3`), finalizar manuales reproducibles (`6.2`), registrar el corte final EVM de Semana 13 (`6.1`) y realizar la sustentación final (`6.3`).
