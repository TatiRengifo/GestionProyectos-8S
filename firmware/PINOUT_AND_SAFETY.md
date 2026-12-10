# Esquema de Pines GPIO, Compatibilidad Eléctrica y Seguridad en Banco (`WeMos D1 R32` — ESP32)

> **Arquitectura Fase 3 (Integración Real MQTT):** La placa **WeMos D1 R32 (`Based ESP32 V1.0.0`)** se encarga **exclusivamente de adquirir y publicar las mediciones crudas** de los 3 sensores físicos hacia el broker **Mosquitto MQTT** (`motores/motor_01/{temperatura,vibracion,vibracion/bloque,rpm}`). Toda validación, compensación de gravedad estática (`1g`), FFT, cálculo de derivadas térmicas, almacenamiento e inferencia IA residen en la aplicación SCADA.  
> **Riesgos mitigados:** `R01` (Compatibilidad eléctrica `3.3 V / 5 V`), `R02` (Ruido electromagnético en cableado de motor), `R13` (Seguridad física y eléctrica en laboratorio).

---

## 1. Asignación Oficial de Pines en `WeMos D1 R32 (Based ESP32 V1.0.0)`

| Sensor / Función | Referencia Física | Serigrafía `WeMos D1 R32` | GPIO `ESP32` | Protocolo / Modo | Tópico MQTT Publicado / Suscrito |
| :--- | :--- | :---: | :---: | :--- | :--- |
| **1. Temperatura** | Sonda impermeable **`DS18B20`** | **`A1`** (`IO4`) | **`GPIO 4`** | Digital `1-Wire` (`3.3 V` + pull-up `4.7 kΩ`) | `motores/motor_01/temperatura` |
| **2. Vibración Triaxial** | Acelerómetro digital **`ADXL345`** (`GY-291`) | **`SDA` / `SCL`** dedicados | **`GPIO 21` (`SDA`)**<br>**`GPIO 22` (`SCL`)** | `I2C` `400 kHz` (`0x53`, `±4 g` Full-Res `3.9 mg/LSB`) | `motores/motor_01/vibracion`<br>`motores/motor_01/vibracion/bloque` |
| *Data-Ready IMU (opc.)* | Pin `INT1` del `ADXL345` | **`A2`** (`IO35`) | **`GPIO 35`** | Entrada pura `3.3 V` (`GPI35`) | *(Sincronización opcional)* |
| **3. Velocidad (RPM)** | Sensor Efecto Hall **`SS49E` / `A3144`** | **`D6`** (`IO27`) | **`GPIO 27`** | Entrada digital `3.3 V` + `ISR IRAM_ATTR` (antirrebote `4 ms`) | `motores/motor_01/rpm` |
| *Config. Muestreo FFT* | Suscripción remota desde Backend | — | — | MQTT `QoS 1` (`{"fs_hz": 200, "block_size": 64}`) | `motores/motor_01/config/muestreo` |

### Correspondencia de Alimentación y Pines Reservados (`R01` / `CP-01`)
1. **`ADXL345` (`GY-291`) a `3.3 V`:** Alimentar el pin `VCC/3V3` del `ADXL345` desde el riel **`3.3 V`** de la `WeMos D1 R32` y conectar `SDO` (`ALT ADDRESS`) a `GND` para fijar la dirección `I2C = 0x53` (`CS` conectado a `3.3 V` para seleccionar modo `I2C`). **Nunca conectar líneas `SDA/SCL` a pull-ups de `5 V`**.
2. **`DS18B20` a `3.3 V`:** Cable rojo (`VDD`) a `3.3 V`, negro (`GND`) a `GND` y amarillo/blanco (`DQ`) a **`GPIO 4` (`A1`)** con resistencia pull-up externa de **`4.7 kΩ`** hacia `3.3 V`.
3. **Sensor Hall (`A3144` / módulo `SS49E` con comparador `LM393`) a `3.3 V`:** Alimentar a **`3.3 V`** para que la salida digital `DO` entregue pulsos `CMOS 3.3 V` limpios directamente hacia **`GPIO 27` (`D6`)** (si se usa `A3144` discreto de colector abierto, añadir pull-up de `10 kΩ` a `3.3 V`).
4. **Pines excluidos por seguridad de arranque:** Se mantienen libres los pines de boot-strapping (`GPIO 0, 2, 5, 12, 15`), la flash SPI interna (`GPIO 6..11`), `GPIO 14` y los canales `ADC2` durante operación Wi-Fi. Si en una etapa futura se instrumenta un transductor analógico de `5 V` (p. ej. `ACS712-20A`) sobre la entrada reservada **`GPIO 34` (`ADC1_CH6`)**, es obligatorio el divisor resistivo `1 %` (`R1 = 10.0 kΩ`, `R2 = 20.0 kΩ`, $K_{\text{div}} = 2/3 \approx 0.6667$, con filtro antialiasing `C_f = 100 nF`, $f_c \approx 238.7\text{ Hz}$).

---

## 2. Contratos Exactos de Mensajes JSON Publicados por la `ESP32`

```json
// Tópico: motores/motor_01/temperatura
{"sensor": "DS18B20", "temperatura": 28.5, "unidad": "C"}

// Tópico: motores/motor_01/vibracion (valores crudos en g; en reposo horizontal Z ~ 0.998 g por gravedad)
{"sensor": "ADXL345", "x": 0.015, "y": -0.020, "z": 0.998, "unidad": "g"}

// Tópico: motores/motor_01/rpm (0 RPM cuando el eje está detenido con ESP32 en línea)
{"sensor": "HALL", "rpm": 1750, "pulsos": 29, "unidad": "RPM"}

// Tópico: motores/motor_01/vibracion/bloque (muestreo equiespaciado para FFT en backend)
{"sensor": "ADXL345", "unidad": "g", "fs_hz": 200.0, "muestras": [{"t_ms": 0, "x": 0.015, "y": -0.020, "z": 0.998}]}
```

---

## 3. Montaje Físico y Mitigación de Ruido Electromagnético (`R02`)

1. **Acoplamiento mecánico del `ADXL345`:** Fijar rígidamente el módulo `ADXL345` con tornillo `M3` (y separador aislante de nylon) sobre la carcasa metálica del motor cerca del alojamiento del rodamiento delantero. Documentar la orientación de los ejes (`+Z` vertical paralelo a la gravedad $\approx +1.0\text{ g}$, `X` radial horizontal, `Y` axial/transversal).
2. **Alineación del imán y sensor `HALL`:** Fijar `1` imán de neodimio balanceado sobre el collarín del eje con distancia de entrehierro de `2 – 4 mm` frente al sensor Hall (`A3144` / `SS49E`), verificando la polaridad magnética sur/norte antes de cerrar la guarda protectora.
3. **Cableado apantallado:** Emplear cable trenzado apantallado para el bus `I2C` (`< 35 cm`), `1-Wire` y señal `HALL`, aterrizando la malla **únicamente en el extremo del gabinete de la `WeMos D1 R32`** (`Star GND`) y separándolo de los conductores de potencia del motor.

---

## 4. Protocolo Obligatorio de Seguridad en Laboratorio (`R13` / `CP-01`)

Antes de energizar la `WeMos D1 R32` o el motor eléctrico en cada sesión de banco, verificar obligatoriamente:

- [x] **1. Inspección de aislamiento:** Empalmes aislados con termoencogible, borneras firmes y ausencia total de conductores expuestos.
- [x] **2. Verificación previa de tensiones (`CP-01`):** Confirmar con multímetro continuidad de `GND` común y niveles estables de `3.3 V ±3 %` en `ADXL345`, `DS18B20` y sensor `HALL` antes de energizar el motor.
- [x] **3. Guarda física sobre partes rotativas:** Protector acrílico asegurado cubriendo el eje, el acople y el imán del tacómetro `HALL` para impedir desprendimiento o contacto accidental.
- [x] **4. Corte rápido accesible:** Interruptor general de desenergización del motor ubicado a **menos de `50 cm`** del operador.
- [x] **5. Supervisión en pruebas con carga:** Presencia mínima de **dos integrantes del equipo** o acompañamiento del laboratorista.
