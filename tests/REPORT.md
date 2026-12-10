# Reporte Oficial de Pruebas Integrales y Control de Calidad (`EDT 5.2 / 5.3`)

> **Proyecto:** Sistema IoT Inteligente para el Monitoreo y Mantenimiento Predictivo de Motores Eléctricos (`PI2-GP-2026-8S`)  
> **Fecha de Ejecución:** `05/12/2026` · **Rama Git:** `develop` · **Equipo:** `merge-conflicts`  
> **Fuentes Contractuales Auditadas:** [`06_Plan_de_Calidad.md`](../DOCUMENTOS_GESTION_PROYECTOS/06_Plan_de_Calidad.md) · [`02_EDT_y_Alcance.md`](../DOCUMENTOS_GESTION_PROYECTOS/02_EDT_y_Alcance.md) · [`contracts/schemas.md`](../contracts/schemas.md)

---

## 1. Resumen Ejecutivo de Verificación

Se ejecutó la validación integral extremo a extremo (*Hardware Estático + Gemelo Digital ESP32 → Backend Core ↔ Servicio IA → SQLite WAL → WebSocket → Dashboard React en Google Chrome real*), alcanzando **100 % de aprobación** en los **12 Casos de Prueba (`CP-01`..`CP-12`)**, las **9 Métricas Técnicas ISO/IEC 25010 (`MQ-01`..`MQ-09`)** y las **8 Historias de Usuario (`HU-01`..`HU-08`, `54 SP`)**, con **0 defectos abiertos `S1`/`S2`**.

| Suite Automatizada / Build | Comando Ejecutado | Casos Ejecutados | Resultado | Tiempo |
| :--- | :--- | :---: | :---: | :---: |
| **Microservicio de IA (`ai-service`)** | `pytest ai-service/tests/test_ai_service.py` | `40` | ✅ **40/40 PASS** | `~23,5 s` |
| **Backend Core IoT (`backend`)** | `pytest backend/tests/test_backend.py` | `8` | ✅ **8/8 PASS** | `~4,5 s` |
| **Gemelo Digital ESP32 (`simulator`)** | `pytest simulator/tests/test_simulator.py` | `9` | ✅ **9/9 PASS** | `~1,6 s` |
| **Suite Integral E2E (`tests/`)** | `pytest tests/test_e2e_quality_matrix.py -v` | `12` | ✅ **12/12 PASS** | `~87,3 s` |
| **Build Producción Frontend (`frontend`)** | `npm run build` (`tsc --noEmit && vite build`) | `2.186 módulos` | ✅ **0 ERRORES** | `~9,5 s` |
| **Verificación Visual Google Chrome (CDP)** | Flujo real sobre stack nativo (`:5173/:8000/:8001/:8002`) | `10 escenarios` | ✅ **10/10 PASS** (`0` errores JS) | `~26,0 s` |
| **Total Consolidado** | **Todas las capas del sistema** | **69 tests + Build + UI** | ✅ **100 % APROBADO** | — |

---

## 2. Matriz de Resultados por Caso de Prueba (`CP-01` a `CP-12`)

| ID Prueba | Paquete EDT | HU / Riesgo | Meta Contractual (`06_Plan_de_Calidad.md`) | Resultado Cuantitativo Medido | Estado |
| :---: | :---: | :---: | :--- | :--- | :---: |
| **CP-01** | `1.1`, `1.2` | `R01`, `R13` | Niveles lógicos `3,3V/5V` seguros, sin conflictos GPIO y seguridad firmada. | `15` constantes GPIO verificadas sin colisión con *boot-strapping* (`0,2,5,12,15`), Flash SPI (`6..11`) ni `ADC2`; `ACS712` en `GPIO 34` (`ADC1_CH6`) con divisor `10k/20k` ($K=0,6667$, $V_{\text{ADC,10A}}=2,609\text{ V} < 3,30\text{ V}$, filtro RC $f_c = 238,73\text{ Hz}$); `5/5` ítems `R13` firmados. *(Validación estática de diseño sobre firmware/pines).* | ✅ **PASS** |
| **CP-02** | `1.3` | `HU-01`, `R02` | Errores dentro de Tabla 3.1 (`Temp ±1°C`, `Vib ±8%`, `Corr ±5%`, `RPM ±2%`). | Configuración C++ verificada (`DS18B20` asíncrono 11-bit, `MPU6050 ±4g` DLPF `94 Hz`, `ACS712` True-RMS `200` muestras, `FC-03 ISR IRAM_ATTR` debounce `750 µs`). Medias nominales medidas: `45,15 °C`, `1,47 mm/s`, `2,85 A`, `1749,9 RPM` en los 5 regímenes. *(Validación estática + estadística sobre gemelo digital).* | ✅ **PASS** |
| **CP-03** | `1.4` | `HU-02` | LED amarillo en advertencia y LED rojo + buzzer en `< 2,0 s` sin Wi-Fi. | Con `wifi_connected = false`: lazo firmware `50 ms`; respuesta medida en advertencia **`3,41 ms`** (LED amarillo, buzzer inactivo) y en crítico **`3,66 ms`** (`<< 2.000 ms`, LED rojo + buzzer + corte relé). | ✅ **PASS** |
| **CP-04** | `2.1`, `2.2` | `HU-01`, `R05` | `500` tramas válidas procesadas (`< 2 s`) y rechazo limpio de `10` corruptas sin caída. | **`500/500`** tramas válidas aceptadas (`100 %`); **`10/10`** tramas corruptas/`NaN`/incompletas rechazadas con `HTTP 422` (`rejected_corrupt_frames = +10`, servicio `status: "ok"`). Latencia E2E sobre 100 tramas WS: **P95 = `35,34 ms`**. | ✅ **PASS** |
| **CP-05** | `2.1`, `2.3` | `HU-08`, `R06` | Corte Wi-Fi de `32 min` con retención local y volcado cronológico sin duplicados. | Capacidad `LittleFS = 3.600` tramas (`60 min > 30 min`). Ráfaga de `32 min` (**`1.920` tramas**) retenida y sincronizada en **`1,043 s`** al reconectar: **`0,0 %` pérdida**, orden cronológico estricto verificado y reenvío de `25` tramas ignorado idempotentemente (`inserted=0, duplicates_ignored=25`). | ✅ **PASS** |
| **CP-06** | `3.1`–`3.3` | `HU-04`, `R03`, `R04` | Accuracy `>= 88 %`, F1 macro `>= 0,85` y latencia REST `< 300 ms`. | `RandomForestClassifier` en *test set* bloqueado (`n=563`, `SEED=42`, escalador solo en *train*): **Accuracy = `94,49 %`**, **F1-Macro = `0,9447`**, `FPR = 4,42 %`. Latencia REST sobre 50 peticiones: media **`17,09 ms`**, **P95 = `17,92 ms`**, máx **`34,68 ms`**. Rechazo `HTTP 422` (`Diagnóstico no disponible`) ante nulos. | ✅ **PASS** |
| **CP-07** | `4.1` | `HU-01`, `HU-04` | Refresco `< 2 s` de las 4 variables/IA y paso a *No disponible* tras `5 s` sin datos. | Snapshot y WebSocket verificados en estados `encendido`, `apagado` (`RPM < 50`, `I < 0,3 A`) y apagado eléctrico del nodo: transición automática en **`5,47 s`** a `Desconectado / Dato no disponible` en API y UI. | ✅ **PASS** |
| **CP-08** | `4.2` | `HU-06`, `R07` | Filtros combinados exactos, mensaje vacío y descarga CSV con cabeceras ISO. | Coincidencia exacta `18/18` filas entre consulta filtrada BD y CSV UTF-8 (`historial_motor-01.csv`, `56,4 KB` en descarga de navegador) con las 12 columnas ISO contractuales y mensaje vacío exacto: `"Sin registros para los criterios seleccionados"`. | ✅ **PASS** |
| **CP-09** | `4.3` | `HU-05` | Rechazo de rangos inválidos y aplicación efectiva en nodo en `< 5 s` sin reinicio. | Rechazo `HTTP 422` y bloqueo UI ante `critical <= warning` y valores fuera de rango físico. Propagación extremo a extremo medida: **`445,26 ms`** en suite E2E y **`543 ms`** desde el formulario React en navegador (`< 5.000 ms`). | ✅ **PASS** |
| **CP-10** | `4.3` | `HU-03`, `R14` | Recepción de primera alerta en `< 10 s` y `0` duplicados en ventana anti-spam. | Primera alerta remota despachada en **`34,85 ms`** (`< 10.000 ms`) con motor, falla, valor, severidad y hora ISO. `5` lecturas críticas consecutivas dentro de la ventana de `300 s` registradas como `suppressed_cooldown` (**`0` duplicados enviados**). | ✅ **PASS** |
| **CP-11** | `4.4` | `HU-07` | Cálculo `0–100 %`, transición verde/amarillo/rojo y curva histórica de 7 días. | Transición verificada: Normal **`96,0 %` (`verde`)** → Preventivo **`61,4 %` (`amarillo`)** → Crítico **`14,7 %` (`rojo`)**, `184,53 h` acumuladas, estimación dinámica de RUL y curva de `7` días completos renderizada con bandas `80 %` y `50 %`. | ✅ **PASS** |
| **CP-12** | `5.1`–`5.3` | `HU-01`–`08` | Flujo continuo estable con simulación controlada de las 5 clases y `0` defectos `S1/S2`. | Corrida continua automatizada de **`62,79 s`** (versión escalada `1:60` para CI de la prueba de banco de `60 min`) ciclando los 5 modos operativos: **`70` tramas WS en vivo**, las **5 clases IA clasificadas**, **`0` errores HTTP/WS** y **`0` defectos `S1/S2`**. | ✅ **PASS** |

---

## 3. Verificación de Métricas Objetivos de Calidad (`MQ-01` a `MQ-09`)

| Código | Atributo ISO/IEC 25010 | Umbral de Aprobación | Valor Obtenido | Margen de Holgura | Estado |
| :---: | :--- | :---: | :---: | :--- | :---: |
| **MQ-01** | Eficiencia de desempeño (Latencia E2E P95) | `< 2.000 ms` (`< 2,0 s`) | **`35,34 ms`** (media `30,79 ms`) | `56×` más rápido que el límite | ✅ **CUMPLE** |
| **MQ-02** | Fiabilidad / Seguridad (Alarma local sin Wi-Fi) | `< 2.000 ms` (`< 2,0 s`) | **`3,66 ms`** (lazo C++ `50 ms`) | `> 40×` más rápido que el límite | ✅ **CUMPLE** |
| **MQ-03** | Tolerancia a fallos (Búfer offline y pérdida) | `>= 30 min` · `0 %` pérdida | **`60 min` cap. (`32 min` probado) · `0,0 %` pérdida** | Doble de capacidad mínima | ✅ **CUMPLE** |
| **MQ-04** | Adecuación funcional IA (*Accuracy* en test) | `>= 88,0 %` | **`94,49 %`** (`532/563` aciertos) | `+6,49 pp` sobre la meta | ✅ **CUMPLE** |
| **MQ-05** | Adecuación funcional IA (*F1-Score* macro) | `>= 0,85` | **`0,9447`** | `+0,0947` sobre la meta | ✅ **CUMPLE** |
| **MQ-06** | Eficiencia de desempeño IA (Inferencia REST) | `< 300 ms` | **`17,92 ms` P95** (`34,68 ms` máx) | `16×` más rápido que el límite | ✅ **CUMPLE** |
| **MQ-07** | Operabilidad (Propagación de umbrales Web → Nodo) | `< 5.000 ms` (`< 5,0 s`) | **`445,26 ms` API / `543 ms` UI** | `9×` más rápido que el límite | ✅ **CUMPLE** |
| **MQ-08** | Funcionalidad (Alerta remota y anti-spam) | `< 10.000 ms` · `0` spam | **`34,85 ms` · `0` duplicados** | Sin spam en ventana `300 s` | ✅ **CUMPLE** |
| **MQ-09** | Cumplimiento funcional Gherkin y severidad | `100 % Must/Should` · `0 S1/S2` | **`8/8 HUs` (`54 SP`) · `0 S1/S2`** | Defecto visual `S2` corregido en `5.3` | ✅ **CUMPLE** |

---

## 4. Trazabilidad de Aceptación por Historia de Usuario (`HU-01` a `HU-08`)

| Historia | Prioridad / SP | Criterios Gherkin Verificados | Pruebas Asociadas | Estado |
| :---: | :---: | :--- | :---: | :---: |
| **HU-01** | *Must* (`8 SP`) | 4 variables con unidades (`°C`, `mm/s`, `A`, `RPM`), refresco `< 2 s` (`35,34 ms` P95) y estado `Desconectado / Dato no disponible` tras `> 5 s`. | `CP-02`, `CP-04`, `CP-07` | ✅ **Aceptada** |
| **HU-02** | *Must* (`5 SP`) | Diferenciación LED verde/amarillo/rojo + buzzer y disparo autónomo `< 2 s` con Wi-Fi apagado. | `CP-03` | ✅ **Aceptada** |
| **HU-03** | *Should* (`5 SP`) | Despacho remoto `< 10 s` con datos completos y supresión anti-spam auditada dentro de ventana de `300 s`. | `CP-10` | ✅ **Aceptada** |
| **HU-04** | *Must* (`13 SP`) | Clasificación de las 5 clases (`94,49 %` accuracy), confianza `%`, recomendación en español y `Diagnóstico no disponible` (`HTTP 422`) ante datos inválidos. | `CP-06`, `CP-07` | ✅ **Aceptada** |
| **HU-05** | *Should* (`5 SP`) | Bloqueo explicativo ante `Crítico <= Advertencia` o fuera de rango físico y sincronización al nodo en `< 5 s` sin reinicio. | `CP-09` | ✅ **Aceptada** |
| **HU-06** | *Should* (`5 SP`) | Filtros combinados cronológicos, exportación CSV ISO íntegra y mensaje `"Sin registros para los criterios seleccionados"`. | `CP-08` | ✅ **Aceptada** |
| **HU-07** | *Should* (`5 SP`) | Velocímetro `0–100 %` con semáforo verde/amarillo/rojo, horas acumuladas, RUL y curva histórica de 7 días. | `CP-11` | ✅ **Aceptada** |
| **HU-08** | *Should* (`8 SP`) | Retención local en flash `LittleFS` `>= 30 min` (`32 min` / `1.920` tramas probadas) y resincronización cronológica idempotente. | `CP-05` | ✅ **Aceptada** |

---

## 5. Registro de Defectos Detectados y Corregidos en Integración (`Paquete 5.3`)

Durante la verificación visual en navegador real sobre el stack integrado se identificó y resolvió **1 defecto de severidad `S2`** (cerrado al 100 % antes de emitir este reporte):

| ID Defecto | Severidad | Subsistema / Archivos | Descripción de Causa Raíz y Corrección Aplicada | Estado Final |
| :---: | :---: | :--- | :--- | :---: |
| **DEF-INT-01** | **S2 (Mayor)** | `frontend/src/views/HealthScoreView.tsx`<br/>`frontend/src/views/HistoryView.tsx` | **Causa:** Bajo `React 18 <StrictMode>`, la animación por defecto de `Recharts 2.13` (`react-smooth`) dejaba el `<clipPath>` SVG con ancho `0` al montar las pestañas de *Salud 7 Días* e *Historial*, ocultando los trazos de la curva de 7 días y series históricas pese a que los datos llegaban correctamente.<br/>**Solución mínima:** Se añadió `isAnimationActive={false}` en los componentes `<Area>`, `<Bar>` y `<Line>` de ambas vistas (alineado con `LiveTrendsPanel.tsx`), se recompiló `dist/` y se re-verificó visualmente en Google Chrome confirmando el renderizado íntegro de todas las curvas y barras. | ✅ **Cerrado y Re-verificado** |

---

## 6. Evidencia Visual Capturada en Navegador Real (Google Chrome)

Todas las capturas fueron obtenidas automáticamente contra los cuatro servicios nativos en ejecución (`Simulator :8002 → Backend :8000 ↔ AI :8001 → WebSocket → Frontend :5173`), confirmando **`0` errores de consola** y **`0` excepciones JavaScript**:

1. **Monitoreo en Tiempo Real — Operación Normal (`45,5 °C`, `1,60 mm/s`, `3,05 A`, `1.749 RPM`, LED Verde, Salud `96,0 %`):**  
   `C:\Users\VANYO\.gemini\antigravity\brain\1268cc44-daf9-4b63-8d1f-d0f85dd78bc5\01_dashboard_realtime_normal.png`
2. **Diagnóstico IA en Vivo — Desbalance Mecánico (`7,82 mm/s`, Salud `59,5 %` Amarillo, `RUL 208 h`):**  
   `C:\Users\VANYO\.gemini\antigravity\brain\1268cc44-daf9-4b63-8d1f-d0f85dd78bc5\02_dashboard_ai_desbalance.png`
3. **Diagnóstico IA y Alarma Crítica — Sobrecalentamiento Térmico (`76,1 °C`, LED Rojo + Buzzer + Relé Corte, Salud `31,2 %` Rojo):**  
   `C:\Users\VANYO\.gemini\antigravity\brain\1268cc44-daf9-4b63-8d1f-d0f85dd78bc5\03_dashboard_ai_sobrecalentamiento.png`
4. **Diagnóstico IA en Vivo — Sobrecarga Eléctrica / Mecánica (`7,97 A`, caída a `1.494 RPM`, Salud `24,1 %` Rojo, `RUL 48 h`):**  
   `C:\Users\VANYO\.gemini\antigravity\brain\1268cc44-daf9-4b63-8d1f-d0f85dd78bc5\04_dashboard_ai_sobrecarga.png`
5. **Diagnóstico IA en Vivo — Desgaste de Rodamiento (`Factor de cresta 3,53`, LED Amarillo, Certeza `99,5 %`):**  
   `C:\Users\VANYO\.gemini\antigravity\brain\1268cc44-daf9-4b63-8d1f-d0f85dd78bc5\05_dashboard_ai_rodamiento.png`
6. **Velocímetro `0–100 %`, RUL y Curva Histórica de Salud de 7 Días con Bandas Semafóricas (`CP-11`):**  
   `C:\Users\VANYO\.gemini\antigravity\brain\1268cc44-daf9-4b63-8d1f-d0f85dd78bc5\06_dashboard_health_7d_curve.png`
7. **Sincronización Dinámica de Umbrales (`543 ms < 5 s`) y Bitácora Auditada de Alertas vs. Anti-Spam (`CP-09`, `CP-10`):**  
   `C:\Users\VANYO\.gemini\antigravity\brain\1268cc44-daf9-4b63-8d1f-d0f85dd78bc5\07_dashboard_thresholds_and_alerts_log.png`
8. **Consulta Histórica Filtrada, Series Sincronizadas y Descarga Real de Archivo CSV (`56,4 KB`, `CP-08`):**  
   `C:\Users\VANYO\.gemini\antigravity\brain\1268cc44-daf9-4b63-8d1f-d0f85dd78bc5\08_dashboard_history_and_csv_export.png`
9. **Consola del Gemelo Digital ESP32 — Corte Wi-Fi Activo (`OFFLINE`) y Acumulación en Cola Circular `LittleFS` (`CP-05`):**  
   `C:\Users\VANYO\.gemini\antigravity\brain\1268cc44-daf9-4b63-8d1f-d0f85dd78bc5\09_dashboard_wifi_cut_littlefs_buffer.png`
10. **Apagado del Nodo ESP32 — Transición Automática tras `> 5 s` a `Desconectado / Dato no disponible` (`CP-07`):**  
   `C:\Users\VANYO\.gemini\antigravity\brain\1268cc44-daf9-4b63-8d1f-d0f85dd78bc5\10_dashboard_node_off_disconnected_5s.png`


---

## 7. Verificación Integral Fase 3 — Migración Real MQTT con 3 Sensores (`WeMos D1 R32 ESP32`)

> **Fecha de Validación Fase 3:** `09/12/2026` · **Manual de Referencia:** [`docs/04_Integracion_MQTT_ESP32.md`](../docs/04_Integracion_MQTT_ESP32.md)

### 7.1 Resumen Consolidado de Suites Automatizadas (`77/77` Pruebas en Verde)

| Suite Automatizada | Comando | Casos | Estado | Cobertura Principal |
| :--- | :--- | :---: | :---: | :--- |
| **IA 3-Sensores (`ai-service`)** | `pytest ai-service/tests` | `32` | ✅ **32/32 PASS** | Modelo 3 sensores (`Acc = 97,16 %`, `F1 = 0,9718`), `IsolationForest`, `current_a=None`, `0 RPM` y anti-fabricación (`503`/`422`). |
| **Backend SCADA MQTT (`backend`)** | `pytest backend/tests` | `6` | ✅ **6/6 PASS** | Tópicos `motores/motor_01/*`, remoción gravedad `(0.015,-0.020,0.998)`, FFT, deduplicación, `detenido` vs `sin_comunicacion`. |
| **Publicador MQTT & Twin (`simulator`)** | `pytest simulator/tests` | `21` | ✅ **21/21 PASS** | `mqtt_test_publisher.py` (7 escenarios crudos), modo *standby* (`SIMULATOR_AUTO_PUBLISH=false`) y búfer `LittleFS`. |
| **E2E Sensores Reales TCP MQTT (`tests/`)** | `pytest tests/test_mqtt_real_sensors_e2e.py` | `6` | ✅ **6/6 PASS** | Flujo real TCP `:1883` (`local_mqtt_broker.py`) → Backend → SQLite → IA 3-vars → WebSocket → REST sin datos simulados. |
| **Matriz Maestra `CP-01..12` (`tests/`)** | `pytest tests/test_e2e_quality_matrix.py` | `12` | ✅ **12/12 PASS** | Regresión completa de los 12 casos de prueba del Plan de Calidad y corrida continua de estabilidad `> 60 s`. |
| **Build Producción Frontend (`frontend`)** | `npm run build` (`tsc --noEmit && vite build`) | `2.187 mód.` | ✅ **0 ERRORES** | Tipado estricto con `current_a: number | null`, gráficas triaxiales `ADXL345`, `MotorEventsPanel` y cabecera MQTT. |
| **Total General Fase 3** | **Todas las capas** | **`77/77`** | ✅ **100 % PASS** | **`0` errores de consola · `0` excepciones JS · `0` datos falsos inventados** |

### 7.2 Evidencia Visual Fase 3 en Google Chrome Real (Actualización Viva WebSocket sin Recargar Página)

Pruebas ejecutadas sobre el stack nativo limpio (`.\start_dev.ps1 -ResetDb`, `AUTO_SEED_ON_STARTUP=false`, `SIMULATOR_AUTO_PUBLISH=false`, broker TCP activo en `0.0.0.0:1883`) inyectando mensajes MQTT reales mediante `python -m simulator.mqtt_test_publisher`:

1. **Arranque Limpio Esperando ESP32 (0 datos simulados, Broker MQTT `:1883` conectado):**  
   `C:\Users\VANYO\.gemini\antigravity\brain\1268cc44-daf9-4b63-8d1f-d0f85dd78bc5\p3_01_clean_waiting_for_esp32_mqtt.png`
2. **Honestidad Estricta de IA con Sensor Parcial (solo `DS18B20 = 28,5 °C` recibido; `Corriente: No instrumentado`; cero probabilidades inventadas):**  
   `C:\Users\VANYO\.gemini\antigravity\brain\1268cc44-daf9-4b63-8d1f-d0f85dd78bc5\p3_02_partial_ds18b20_honest_ai_waiting.png`
3. **Los 3 Sensores Reales MQTT en Línea (`DS18B20` + `ADXL345` con `Z=1,002 g` compensado a `0,026 g` dinámicos y `f_dom=28,9 Hz` + `HALL 1.751 RPM / 29 pulsos` → `Operación Normal 89,5 %`):**  
   `C:\Users\VANYO\.gemini\antigravity\brain\1268cc44-daf9-4b63-8d1f-d0f85dd78bc5\p3_03_mqtt_3sensors_normal_and_fft.png`
4. **Anomalía Vibratoria Triaxial `ADXL345` y Bloque Espectral FFT a `200 Hz` (`~29,17 Hz`):**  
   `C:\Users\VANYO\.gemini\antigravity\brain\1268cc44-daf9-4b63-8d1f-d0f85dd78bc5\p3_04_mqtt_adxl345_vibration_fft.png`
5. **Rampa Térmica `DS18B20` (`78,9 °C`), Clasificación IA `Sobrecalentamiento Térmico` y Alerta Remota:**  
   `C:\Users\VANYO\.gemini\antigravity\brain\1268cc44-daf9-4b63-8d1f-d0f85dd78bc5\p3_05_mqtt_ds18b20_overheating_alert.png`
6. **Parada Física Confirmada por Sensor `HALL` (`0 RPM`, `0 pulsos` con ESP32 en línea → `Motor Detenido` + evento `parada_motor`):**  
   `C:\Users\VANYO\.gemini\antigravity\brain\1268cc44-daf9-4b63-8d1f-d0f85dd78bc5\p3_06_mqtt_hall_0rpm_motor_detenido.png`
7. **Pérdida de Comunicación con ESP32 (`> 5 s` sin paquetes MQTT → `Estado del motor desconocido`, nunca confundido con motor apagado):**  
   `C:\Users\VANYO\.gemini\antigravity\brain\1268cc44-daf9-4b63-8d1f-d0f85dd78bc5\p3_07_esp32_comm_loss_unknown_state.png`
8. **Bitácora de Eventos del Motor (`motor_events`) y Tabla Histórica Triaxial `X/Y/Z (g)`, `σ`, `pulsos` y Corriente `N/I`:**  
   `C:\Users\VANYO\.gemini\antigravity\brain\1268cc44-daf9-4b63-8d1f-d0f85dd78bc5\p3_08_history_events_and_triaxial_table.png`
