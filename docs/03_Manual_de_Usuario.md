# 03. Manual de Operación del Usuario y Guion de Sustentación (`PI2-GP-2026-8S`)

> **Navegación:** [Índice `docs/`](./README.md) · [01. Arquitectura](./01_Manual_de_Arquitectura.md) · [02. Instalación y Ejecución](./02_Guia_de_Instalacion_y_Ejecucion.md) · **03. Manual de Usuario** · [Plan de Calidad (`../DOCUMENTOS_GESTION_PROYECTOS/06_Plan_de_Calidad.md`)](../DOCUMENTOS_GESTION_PROYECTOS/06_Plan_de_Calidad.md)

---

## 1. Audiencia y Propósito Operativo

Este manual está dirigido a **jefes de mantenimiento (`S07`)**, **operarios y técnicos de planta (`S08`)**, así como al **Product Owner y jurados evaluadores (`S01`, `S02`)**. Describe cómo supervisar motores eléctricos en tiempo real sin jerga compleja de ciencia de datos, cómo interpretar las alertas locales y predictivas, cómo ajustar umbrales operativos y cómo conducir la demostración integral del **Hito 5**.

---

## 2. Seguridad Obligatoria Antes de Operar en Banco Físico (`R13`)

> [!CAUTION]
> **Regla Transversal de Seguridad en Laboratorio (`06_Plan_de_Calidad.md` §4.3):** Ninguna prueba con ejes rotativos o alimentación de potencia se ejecuta en solitario ni sin guarda física instalada. Si cualquiera de las condiciones siguientes no se cumple, la sesión física se suspende y la demostración se realiza mediante el **Gemelo Digital (`simulator/`)**.

Lista de verificación previa (detalle técnico en [`firmware/PINOUT_AND_SAFETY.md`](../firmware/PINOUT_AND_SAFETY.md)):
1. **Aislamiento eléctrico:** Sin conductores pelados, empalmes termoencogibles y borneras firmes.
2. **Contraste de tensiones (`CP-01`):** Medición previa con multímetro en `12 V`, `5 V` y `3,3 V` (`±5 %`) antes de insertar el `ESP32`, verificando `~1,67 V` en reposo sobre `GPIO 34`.
3. **Guarda mecánica:** Cubierta protectora asegurada sobre el eje, acople, disco óptico `FC-03` y masa de desbalance.
4. **Paro rápido:** Interruptor general y módulo relé de corte situados a `< 50 cm` del operador.
5. **Acompañamiento:** Mínimo dos integrantes del equipo o supervisión presencial del laboratorista.

---

## 3. Recorrido por las Vistas del Dashboard Industrial (`http://localhost:5173`)

### 3.1 Cabecera Global de Estado del Motor (`MotorStatusHeader`)
Visible de forma permanente en la parte superior de todas las pestañas:
- **Estado Operativo del Motor (`motor-01`):**
  - 🟢 **ENCENDIDO (`En línea`):** El nodo reporta lecturas frescas (`<= 5,0 s`) con giro activo.
  - ⚪ **APAGADO:** El nodo está en línea pero el motor se encuentra detenido (`RPM < 50` y `Corriente < 0,3 A`).
  - 🔴 **DESCONECTADO (`Desconectado / Dato no disponible`):** Han transcurrido **más de `5,0 s`** sin recibir telemetría (`HU-01`, `CP-07`). El sistema bloquea la visualización del último dato como vigente para evitar decisiones sobre lecturas obsoletas.
- **Indicadores de infraestructura:** Estado del enlace WebSocket (`WS En Vivo`), salud del Backend/IA, versión vigente de umbrales (`v1`, `v2`...) y botón de acceso rápido al **Simulador ESP32**.

---

### 3.2 Pestaña 1: Monitoreo en Tiempo Real (`HU-01`, `HU-02`, `HU-04`)

1. **Espejo de Alarma Física Local del Nodo `ESP32` (`LocalAlarmMirror`):**
   - Refleja en pantalla el estado exacto de los actuadores autónomos de planta: **LED Verde** (*Normal*), **LED Amarillo** (*Advertencia preventiva*) o **LED Rojo + Buzzer Sonoro + Relé de Corte** (*Crítico*, activado en `< 2 s` incluso sin Wi-Fi).
2. **Cuatro Tarjetas de Variables Físicas (`SensorVariableCard`):**
   - **Temperatura (`°C`)**, **Vibración RMS (`mm/s` y `g`)**, **Corriente True-RMS (`A`)** y **Velocidad (`RPM`)**.
   - Cada tarjeta exhibe el valor actual, umbrales activos de advertencia y crítico, minigráfica de tendencia reciente (*sparkline*) y cambia explícitamente a **`Dato no disponible`** ante desconexión.
3. **Tarjeta de Diagnóstico por Inteligencia Artificial (`AiDiagnosticCard`):**
   - Traduce la salida del modelo `RandomForestClassifier` en una **etiqueta clara en español**, porcentaje de confianza (`%`), barras comparativas de probabilidad para las 5 clases y la **Acción Técnica Recomendada**:

| Clase Detectada | Severidad | ¿Qué revisar en el motor? (Acción Técnica Recomendada) |
| :--- | :---: | :--- |
| **Operación Normal** | Normal | Mantener rutina estándar de inspección preventiva; parámetros dentro de banda nominal. |
| **Desbalance Mecánico** | Advertencia / Crítico | Verificar fijación de base, balanceo dinámico del rotor, estado del acople y alineación de eje. |
| **Sobrecalentamiento Térmico** | Crítico | Inspeccionar ventilación forzada, limpieza de aletas disipadoras, temperatura ambiente y aislamiento de devanados. |
| **Sobrecarga Eléctrica / Mecánica** | Crítico | Reducir carga mecánica acoplada, revisar atascos en transmisión y verificar consumo frente a corriente nominal. |
| **Desgaste de Rodamiento** | Advertencia / Crítico | Programar lubricación o reemplazo de rodamientos e inspeccionar holgura radial/axial y sellos. |

4. **Panel de Tendencias Sincronizadas (`LiveTrendsPanel`):** Gráficas dinámicas de evolución segundo a segundo de las cuatro variables.

---

### 3.3 Pestaña 2: Salud del Motor y 7 Días (`HU-07`, `CP-11`)

- **Velocímetro Semicircular (`0–100 %`) y Semáforo Preventivo:**
  - 🟢 **Banda Verde (`80 – 100 %`):** Operación óptima saludable.
  - 🟡 **Banda Amarilla (`50 – 79 %`):** Degradación incipiente; programar intervención preventiva.
  - 🔴 **Banda Roja (`< 50 %`):** Condición severa de falla; intervenir de inmediato.
- **KPIs de Confiabilidad:** Horas totales acumuladas de operación (`184,5 h+`) y **Vida Útil Remanente estimada (`RUL` en horas)**.
- **Curva Histórica de los Últimos 7 Días:** Muestra el promedio y mínimo diario de salud junto con las bandas de referencia (`80 %` y `50 %`) y el conteo diario de anomalías registradas.

---

### 3.4 Pestaña 3: Historial y Exportación CSV (`HU-06`, `CP-08`)

- **Barra de Filtros Combinados:** Permite acotar por **Fecha/Hora Inicio**, **Fecha/Hora Fin** (atajos rápidos `1 h`, `24 h`, `7 d`), **Variable Física** (`Todas`, `Temperatura`, `Vibración`, `Corriente`, `RPM`) y **Tipo de Evento / Falla** (`Normal`, `Advertencia`, `Crítico` o cualquiera de las 4 fallas específicas).
- **Mensaje explícito de consulta vacía:** Cuando un filtro no arroja coincidencias, el panel informa claramente: **`Sin registros para los criterios seleccionados`**.
- **Botón `Exportar CSV`:** Descarga de inmediato `historial_motor-01_YYYY-MM-DD.csv` codificado en UTF-8 con estampas ISO 8601 y unidades explícitas listo para Excel, Python o MATLAB.

---

### 3.5 Pestaña 4: Umbrales y Notificaciones (`HU-03`, `HU-05`, `CP-09`, `CP-10`)

1. **Editor Validado de Umbrales Operativos:**
   - Permite ajustar los niveles de **Advertencia** y **Crítico** de las 4 variables dentro de sus límites metrológicos (`Temp: 20–85 °C`, `Vib: 0,1–25 mm/s`, `Corriente: 0,2–10 A`, `Velocidad: 300–3600 RPM`).
   - **Protección contra errores de configuración:** Si se ingresa un umbral crítico menor o igual al de advertencia (`Crítico <= Advertencia`) o fuera de rango físico, la interfaz bloquea el guardado y detalla la regla incumplida en español.
   - Al guardar valores válidos, se muestra la confirmación de **sincronización con el nodo `ESP32` en `< 5 s`** sin reiniciar el equipo.
2. **Parámetros de Notificación Remota y Bitácora Anti-Spam:**
   - Configura el correo del responsable de mantenimiento y la **ventana de enfriamiento (*cooldown*, p. ej. `300 s`)**.
   - La tabla inferior audita transparentemente qué alertas fueron **Enviadas** (`< 10 s`) y cuáles fueron **Suprimidas por Anti-Spam** durante anomalías sostenidas (`0` correos repetitivos).

---

### 3.6 Consola Interactiva de Banco de Pruebas (`Simulador ESP32`)

Accesible desde el botón flotante inferior derecho **`Simulador ESP32`** o desde la cabecera superior:
- **Selector de 5 Modos Operativos en 1 Clic:** Conmuta en caliente la física del motor entre `Normal`, `Desbalance`, `Sobrecalentamiento`, `Sobrecarga` y `Desgaste de Rodamiento`.
- **Resiliencia Wi-Fi y Cola `LittleFS`:** Permite pulsar **`Simular Corte Wi-Fi`** (observando cómo sube la barra de ocupación de tramas retenidas en memoria local y sigue operando la alarma física del `ESP32`), **`Reconectar Wi-Fi (Sync)`** o disparar la **`Ráfaga Offline 32 min (CP-05)`** (`1.920` tramas sincronizadas cronológicamente en segundos).
- **Energía del Nodo (`CP-07`) e Inyección de Tramas Corruptas (`CP-04`):** Botones dedicados para apagar el nodo (`0 V`) y comprobar el paso a *Desconectado* tras `5 s`, o enviar `10` tramas corruptas verificando su rechazo limpio en el contador del Backend.

---

## 4. Guion Paso a Paso de Demostración en Vivo (Sustentación Hito 5 · ~10 min)

| Minuto | Paso en Pantalla | Qué Demostrar ante los Evaluadores (`S01`, `S02`) | HU / Prueba |
| :---: | :--- | :--- | :---: |
| **00–01** | Arranque (`.\start_dev.ps1`) y vista **Tiempo Real** | Mostrar las 4 variables actualizándose en `< 2 s` con unidades físicas, LED Verde local y diagnóstico **`Operación Normal`** (`> 90 %` confianza). | `HU-01`, `CP-04` |
| **01–03** | Abrir drawer **`Simulador ESP32`** y alternar modos | Activar en vivo **Desbalance**, **Desgaste de Rodamiento**, **Sobrecalentamiento** y **Sobrecarga**. Mostrar cómo cambian instantáneamente la clase IA, la acción técnica recomendada, el LED Amarillo/Rojo + Buzzer y el aviso *Toast* de alerta remota. | `HU-02`, `HU-04`, `CP-06` |
| **03–05** | Pestaña **Salud del Motor y 7 Días** | Exhibir el velocímetro porcentual (`0–100 %`), las `184,5 h+` de operación, la estimación de RUL y la curva histórica de 7 días con bandas verde/amarilla/roja. | `HU-07`, `CP-11` |
| **05–07** | Pestaña **Umbrales y Notificaciones** | 1) Intentar ingresar `Crítico = 55 °C < Advertencia = 60 °C` para evidenciar el bloqueo de validación.<br/>2) Guardar `Advertencia = 58 °C, Crítico = 70 °C` y mostrar la confirmación `< 5 s`.<br/>3) Señalar en la bitácora la primera alerta despachada (`< 10 s`) y las siguientes marcadas como *Suprimida Anti-Spam*. | `HU-05`, `HU-03`, `CP-09`, `CP-10` |
| **07–09** | Drawer **`Simulador ESP32`**: Wi-Fi, Ráfaga 32 min y Tramas Corruptas | 1) Pulsar **Simular Corte Wi-Fi**, activar una falla crítica y mostrar que el LED Rojo + Buzzer local actúa sin Internet (`CP-03`) mientras crece el búfer `LittleFS`; pulsar **Reconectar Wi-Fi**.<br/>2) Ejecutar **Ráfaga Offline 32 min** (`1.920` tramas volcadas sin duplicados, `CP-05`) e **Inyectar 10 Tramas Corruptas** (`CP-04`). | `HU-02`, `HU-08`, `CP-03..05` |
| **09–10** | Apagar nodo (`> 5 s`) y pestaña **Historial / CSV** | 1) Pulsar **Apagar Nodo ESP32**, contar `5 s` y mostrar el cambio automático a **`Desconectado / Dato no disponible`** (`CP-07`); volver a encender.<br/>2) En **Historial**, filtrar por `Sobrecalentamiento` y pulsar **Exportar CSV** abriendo el archivo generado (`CP-08`). | `HU-01`, `HU-06`, `CP-07`, `CP-08` |
