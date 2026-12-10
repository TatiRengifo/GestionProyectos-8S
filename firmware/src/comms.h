#ifndef COMMS_H
#define COMMS_H

#include <Arduino.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include <Preferences.h>
#include <ArduinoJson.h>

#include "config.h"
#include "sensors.h"

// =============================================================================
// Configuración Dinámica de Muestreo para Bloques FFT de Vibración
// Recibida desde `motores/motor_01/config/muestreo`: {"fs_hz":200,"block_size":64}
// =============================================================================
struct VibrationSamplingConfig {
    bool   block_enabled = true;
    float  fs_hz         = AppConfig::ADXL345_DEFAULT_FS_HZ;
    size_t block_size    = AppConfig::ADXL345_DEFAULT_BLOCK_SIZE;
};

// =============================================================================
// Publicador Puro Mosquitto MQTT — WeMos D1 R32 (Sección 1 y 2)
// Publica exclusivamente mediciones reales de sensores en:
//   - motores/motor_01/temperatura
//   - motores/motor_01/vibracion
//   - motores/motor_01/vibracion/bloque
//   - motores/motor_01/rpm
// =============================================================================
class MqttRawSensorPublisher {
public:
    explicit MqttRawSensorPublisher(RawSensorNode& sensorNode);

    // Carga parámetros Wi-Fi/MQTT desde NVS (con valores por defecto) e inicia conexión
    void begin();

    // Mantiene conexión persistente Wi-Fi y Mosquitto con reconexión automática y backoff
    void loop();

    // Publicadores JSON exactos por sensor hacia Mosquitto MQTT
    bool publishTemperature(const Ds18b20Reading& reading);
    bool publishVibrationSample(const Adxl345Sample& sample);
    bool publishVibrationBlock(const Adxl345Sample* samples, size_t count, float fsHz);
    bool publishHallRpm(const HallRpmReading& reading);

    bool isWifiConnected() const { return WiFi.status() == WL_CONNECTED; }
    bool isMqttConnected() { return mqttClient_.connected(); }
    const VibrationSamplingConfig& samplingConfig() const { return samplingCfg_; }

private:
    void maintainWifiConnection();
    void maintainMqttConnection();
    void handleSamplingConfigPayload(const uint8_t* payload, unsigned int length);
    static void onMqttMessageStatic(char* topic, byte* payload, unsigned int length);

    RawSensorNode&          sensorNode_;
    WiFiClient              wifiClient_;
    PubSubClient            mqttClient_;
    Preferences             prefs_;

    String                  wifiSsid_;
    String                  wifiPass_;
    String                  mqttHost_;
    uint16_t                mqttPort_            = AppConfig::DEFAULT_MQTT_PORT;
    String                  mqttUser_;
    String                  mqttPass_;

    uint32_t                lastWifiRetryMs_     = 0;
    uint32_t                lastMqttRetryMs_     = 0;
    uint32_t                mqttBackoffMs_       = AppConfig::MQTT_RETRY_MIN_MS;

    VibrationSamplingConfig samplingCfg_;

    static MqttRawSensorPublisher* activeInstance_;
};

#endif  // COMMS_H
