#ifndef CONFIG_H
#define CONFIG_H

#include <Arduino.h>

// =============================================================================
// Configuración del Nodo ESP32 (WeMos D1 R32) — Publicador Puro Mosquitto MQTT
// Regla Arquitectónica (Sección 1):
//   "La ESP32 se encargará exclusivamente de adquirir y publicar los datos de los
//    sensores. La aplicación será responsable de recibirlos, validarlos,
//    procesarlos, almacenarlos y utilizarlos para el monitoreo."
// =============================================================================

namespace AppConfig {

// --- Identificador del Motor en Tópicos MQTT ---
constexpr const char* SCHEMA_VERSION             = "2.0-mqtt-raw";
constexpr const char* MOTOR_ID                   = "motor_01";

// --- Red Wi-Fi de Planta / Laboratorio ---
constexpr const char* DEFAULT_WIFI_SSID          = "IOT_PLANTA_LAB";
constexpr const char* DEFAULT_WIFI_PASSWORD      = "Motores2026*";

// --- Broker Mosquitto MQTT (Conexión Persistente + Reconexión Automática) ---
constexpr const char* DEFAULT_MQTT_HOST          = "192.168.1.100";
constexpr uint16_t    DEFAULT_MQTT_PORT          = 1883;
constexpr const char* DEFAULT_MQTT_USERNAME      = "";
constexpr const char* DEFAULT_MQTT_PASSWORD      = "";
constexpr uint16_t    MQTT_KEEPALIVE_SEC         = 30;
constexpr uint16_t    MQTT_PACKET_BUFFER_BYTES   = 16384;

// --- Tópicos MQTT Oficiales por Sensor (Fase 3 SCADA) ---
// 1. Temperatura DS18B20: {"sensor":"DS18B20","temperatura":28.5,"unidad":"C"}
constexpr const char* MQTT_TOPIC_TEMPERATURA     = "motores/motor_01/temperatura";

// 2. Vibración ADXL345 puntual: {"sensor":"ADXL345","x":0.015,"y":-0.020,"z":0.998,"unidad":"g"}
constexpr const char* MQTT_TOPIC_VIBRACION       = "motores/motor_01/vibracion";

// 3. Vibración ADXL345 bloque FFT: {"sensor":"ADXL345","unidad":"g","fs_hz":200.0,"muestras":[...]}
constexpr const char* MQTT_TOPIC_VIBRACION_BLOCK = "motores/motor_01/vibracion/bloque";

// 4. Velocidad HALL: {"sensor":"HALL","rpm":1750,"pulsos":29,"unidad":"RPM"}
constexpr const char* MQTT_TOPIC_RPM             = "motores/motor_01/rpm";

// 5. Suscripción de configuración dinámica de muestreo solicitada por el backend
constexpr const char* MQTT_TOPIC_SAMPLING_CFG    = "motores/motor_01/config/muestreo";

// --- Cadencias de Adquisición y Publicación ---
constexpr uint32_t TEMP_PUBLISH_INTERVAL_MS      = 1000;  // 1.0 s lectura y envío DS18B20
constexpr uint32_t VIB_PUBLISH_INTERVAL_MS       = 250;   // 4 Hz muestras puntuales X, Y, Z crudas en g
constexpr uint32_t RPM_PUBLISH_INTERVAL_MS       = 1000;  // 1.0 s ventana de conteo Hall (RPM + pulsos)
constexpr uint32_t VIB_BLOCK_PUBLISH_MS          = 2500;  // Envío periódico de bloque temporizado p/ FFT

// Reconexión no bloqueante con backoff exponencial
constexpr uint32_t WIFI_RETRY_INTERVAL_MS        = 5000;
constexpr uint32_t MQTT_RETRY_MIN_MS             = 1000;
constexpr uint32_t MQTT_RETRY_MAX_MS             = 15000;

// --- Parámetros Físicos de Sensores Reales ---
// ADXL345 I2C (0x53 con SDO/ALT ADDRESS a GND; 0x1D alternativo)
constexpr uint8_t  ADXL345_ADDR_PRIMARY          = 0x53;
constexpr uint8_t  ADXL345_ADDR_SECONDARY        = 0x1D;
constexpr float    ADXL345_DEFAULT_FS_HZ         = 200.0f; // Frecuencia de muestreo de bloque (50..400 Hz)
constexpr size_t   ADXL345_DEFAULT_BLOCK_SIZE    = 64;     // Muestras por bloque FFT (16..128)
constexpr size_t   ADXL345_MAX_BLOCK_SIZE        = 128;

// Sensor Hall (SS49E con comparador LM393 o A3144 colector abierto)
constexpr uint8_t  HALL_MAGNETS_PER_REV          = 1;      // 1 imán en eje -> 29 pulsos/s a ~1750 RPM
constexpr uint32_t HALL_DEBOUNCE_MIN_US          = 4000;   // 4 ms antirrebote (hasta 15,000 RPM @ 1 imán)
constexpr uint32_t HALL_STOP_TIMEOUT_MS          = 2000;   // > 2.0 s sin pulsos => 0 RPM (motor detenido)

// --- Constantes Metrológicas y de Referencia del Plan de Calidad (CP-01..CP-03) ---
constexpr uint32_t CONTROL_LOOP_PERIOD_MS    = 50;
constexpr size_t   MOVING_AVG_WINDOW         = 6;
constexpr uint32_t CURRENT_SAMPLE_US         = 333;
constexpr uint8_t  ENCODER_SLOTS_PER_REV     = 20;
constexpr uint32_t RPM_DEBOUNCE_MIN_US       = 750;
constexpr uint32_t RPM_ZERO_TIMEOUT_MS       = 1500;
constexpr float    VIB_EFFECTIVE_FREQ_HZ     = 29.17f;

constexpr float TEMP_MIN_ALLOWED_C           = 20.0f;
constexpr float TEMP_MAX_ALLOWED_C           = 85.0f;
constexpr float TEMP_DEFAULT_WARNING_C       = 60.0f;
constexpr float TEMP_DEFAULT_CRITICAL_C      = 72.0f;

constexpr float VIB_MIN_ALLOWED_MMS          = 0.1f;
constexpr float VIB_MAX_ALLOWED_MMS          = 25.0f;
constexpr float VIB_DEFAULT_WARNING_MMS      = 4.5f;
constexpr float VIB_DEFAULT_CRITICAL_MMS     = 7.1f;

constexpr float CURR_MIN_ALLOWED_A           = 0.2f;
constexpr float CURR_MAX_ALLOWED_A           = 10.0f;
constexpr float CURR_DEFAULT_WARNING_A       = 5.5f;
constexpr float CURR_DEFAULT_CRITICAL_A      = 7.5f;

constexpr float RPM_MIN_ALLOWED              = 300.0f;
constexpr float RPM_MAX_ALLOWED              = 3600.0f;
constexpr float RPM_DEFAULT_WARNING          = 1950.0f;
constexpr float RPM_DEFAULT_CRITICAL         = 2200.0f;
constexpr float RPM_UNDERLOAD_STALL_WARN         = 1450.0f;
constexpr float CURRENT_ENERGIZED_MIN_A          = 1.0f;

constexpr size_t   OFFLINE_RING_CAPACITY         = 3600;
constexpr size_t   OFFLINE_FLUSH_BATCH_SIZE      = 50;
constexpr const char* LITTLEFS_RING_DATA         = "/ring_frames.bin";
constexpr const char* LITTLEFS_RING_META         = "/ring_meta.bin";

}  // namespace AppConfig

#endif  // CONFIG_H
