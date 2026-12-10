#include <Arduino.h>

#include "pins.h"
#include "config.h"
#include "sensors.h"
#include "comms.h"

// =============================================================================
// Firmware Principal — WeMos D1 R32 (Based ESP32 V1.0.0) -> Mosquitto MQTT
//
// Principio Arquitectónico (Sección 1):
//   "La ESP32 se encargará exclusivamente de adquirir y publicar los datos de los
//    sensores. La aplicación será responsable de recibirlos, validarlos,
//    procesarlos, almacenarlos y utilizarlos para el monitoreo."
//
// Tópicos publicados:
//   - motores/motor_01/temperatura       (DS18B20, GPIO 4 / A1)
//   - motores/motor_01/vibracion         (ADXL345, I2C 0x53 SDA=21 SCL=22)
//   - motores/motor_01/vibracion/bloque  (ADXL345 bloque temporizado para FFT)
//   - motores/motor_01/rpm               (HALL SS49E/A3144, GPIO 27 / D6)
// =============================================================================

namespace {

RawSensorNode            g_sensorNode;
MqttRawSensorPublisher   g_mqttPublisher(g_sensorNode);
Adxl345Sample            g_vibBlockBuffer[AppConfig::ADXL345_MAX_BLOCK_SIZE];

uint32_t g_lastTempPubMs     = 0;
uint32_t g_lastVibPubMs      = 0;
uint32_t g_lastRpmPubMs      = 0;
uint32_t g_lastVibBlockPubMs = 0;

}  // namespace

void setup() {
    Serial.begin(115200);
    delay(100);
    Serial.println("\n==============================================================");
    Serial.println(" WeMos D1 R32 (ESP32) | Nodo Sensorial Puro -> Mosquitto MQTT ");
    Serial.printf(" Motor ID: %s | Sensores: DS18B20 + ADXL345 + HALL\n", AppConfig::MOTOR_ID);
    Serial.println("==============================================================");

    g_sensorNode.begin();
    Serial.printf("[HW] DS18B20 (GPIO %u): %s | ADXL345 (I2C 0x%02X): %s | HALL (GPIO %u): ACTIVO\n",
                  Pins::TEMP_ONEWIRE_DQ,
                  g_sensorNode.isDs18b20Ready() ? "DETECTADO" : "NO DETECTADO",
                  g_sensorNode.adxlAddress(),
                  g_sensorNode.isAdxl345Ready() ? "DETECTADO" : "NO DETECTADO",
                  Pins::HALL_RPM_PIN);

    g_mqttPublisher.begin();

    const uint32_t nowMs  = millis();
    g_lastTempPubMs       = nowMs;
    g_lastVibPubMs        = nowMs;
    g_lastRpmPubMs        = nowMs;
    g_lastVibBlockPubMs   = nowMs;
}

void loop() {
    g_mqttPublisher.loop();
    const uint32_t nowMs = millis();

    // 1. Publicación puntual de vibración triaxial cruda ADXL345 (x, y, z en g)
    if (nowMs - g_lastVibPubMs >= AppConfig::VIB_PUBLISH_INTERVAL_MS) {
        g_lastVibPubMs = nowMs;
        const Adxl345Sample vib = g_sensorNode.readVibrationAdxl345();
        if (vib.valid) {
            g_mqttPublisher.publishVibrationSample(vib);
        }
    }

    // 2. Publicación de temperatura cruda DS18B20 (°C)
    if (nowMs - g_lastTempPubMs >= AppConfig::TEMP_PUBLISH_INTERVAL_MS) {
        g_lastTempPubMs = nowMs;
        const Ds18b20Reading temp = g_sensorNode.readTemperatureDs18b20();
        if (temp.valid) {
            g_mqttPublisher.publishTemperature(temp);
        }
    }

    // 3. Publicación de velocidad rotacional y pulsos Hall (RPM)
    if (nowMs - g_lastRpmPubMs >= AppConfig::RPM_PUBLISH_INTERVAL_MS) {
        g_lastRpmPubMs = nowMs;
        const HallRpmReading hall = g_sensorNode.readHallRpmWindow();
        if (hall.valid) {
            g_mqttPublisher.publishHallRpm(hall);
        }
    }

    // 4. Publicación de bloque temporizado ADXL345 para análisis de frecuencia (FFT) en la aplicación
    const VibrationSamplingConfig& cfg = g_mqttPublisher.samplingConfig();
    if (cfg.block_enabled &&
        g_mqttPublisher.isMqttConnected() &&
        (nowMs - g_lastVibBlockPubMs >= AppConfig::VIB_BLOCK_PUBLISH_MS)) {
        g_lastVibBlockPubMs = millis();
        const size_t n = g_sensorNode.captureVibrationBlock(g_vibBlockBuffer, cfg.block_size, cfg.fs_hz);
        if (n >= 16) {
            g_mqttPublisher.publishVibrationBlock(g_vibBlockBuffer, n, cfg.fs_hz);
        }
    }
}
