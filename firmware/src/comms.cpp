#include "comms.h"
#include <string.h>

MqttRawSensorPublisher* MqttRawSensorPublisher::activeInstance_ = nullptr;

MqttRawSensorPublisher::MqttRawSensorPublisher(RawSensorNode& sensorNode)
    : sensorNode_(sensorNode),
      mqttClient_(wifiClient_) {
    activeInstance_ = this;
}

void MqttRawSensorPublisher::begin() {
    prefs_.begin("esp32_mqtt", false);
    wifiSsid_ = prefs_.getString("wifi_ssid", AppConfig::DEFAULT_WIFI_SSID);
    wifiPass_ = prefs_.getString("wifi_pass", AppConfig::DEFAULT_WIFI_PASSWORD);
    mqttHost_ = prefs_.getString("mqtt_host", AppConfig::DEFAULT_MQTT_HOST);
    mqttPort_ = prefs_.getUShort("mqtt_port", AppConfig::DEFAULT_MQTT_PORT);
    mqttUser_ = prefs_.getString("mqtt_user", AppConfig::DEFAULT_MQTT_USERNAME);
    mqttPass_ = prefs_.getString("mqtt_pass", AppConfig::DEFAULT_MQTT_PASSWORD);

    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(true);
    WiFi.begin(wifiSsid_.c_str(), wifiPass_.c_str());
    lastWifiRetryMs_ = millis();

    mqttClient_.setServer(mqttHost_.c_str(), mqttPort_);
    mqttClient_.setBufferSize(AppConfig::MQTT_PACKET_BUFFER_BYTES);
    mqttClient_.setKeepAlive(AppConfig::MQTT_KEEPALIVE_SEC);
    mqttClient_.setSocketTimeout(3);
    mqttClient_.setCallback(MqttRawSensorPublisher::onMqttMessageStatic);
}

void MqttRawSensorPublisher::loop() {
    maintainWifiConnection();
    if (isWifiConnected()) {
        maintainMqttConnection();
        if (mqttClient_.connected()) {
            mqttClient_.loop();
        }
    }
}

void MqttRawSensorPublisher::maintainWifiConnection() {
    if (isWifiConnected()) {
        return;
    }
    const uint32_t nowMs = millis();
    if (nowMs - lastWifiRetryMs_ >= AppConfig::WIFI_RETRY_INTERVAL_MS) {
        lastWifiRetryMs_ = nowMs;
        Serial.printf("[WIFI] Reconectando a SSID '%s'...\n", wifiSsid_.c_str());
        WiFi.disconnect(false, false);
        WiFi.begin(wifiSsid_.c_str(), wifiPass_.c_str());
    }
}

void MqttRawSensorPublisher::maintainMqttConnection() {
    if (mqttClient_.connected()) {
        return;
    }
    const uint32_t nowMs = millis();
    if (nowMs - lastMqttRetryMs_ < mqttBackoffMs_) {
        return;
    }
    lastMqttRetryMs_ = nowMs;

    String clientId = String("wemos-r32-") + AppConfig::MOTOR_ID + "-" +
                      String(static_cast<uint32_t>(ESP.getEfuseMac()), HEX);

    bool connected = false;
    if (mqttUser_.length() > 0) {
        connected = mqttClient_.connect(clientId.c_str(), mqttUser_.c_str(), mqttPass_.c_str());
    } else {
        connected = mqttClient_.connect(clientId.c_str());
    }

    if (connected) {
        mqttBackoffMs_ = AppConfig::MQTT_RETRY_MIN_MS;
        mqttClient_.subscribe(AppConfig::MQTT_TOPIC_SAMPLING_CFG, 1);
        Serial.printf("[MQTT] Conectado a Mosquitto %s:%u como %s\n",
                      mqttHost_.c_str(), mqttPort_, clientId.c_str());
    } else {
        Serial.printf("[MQTT] Error conexion rc=%d; reintentando en %lu ms\n",
                      mqttClient_.state(), static_cast<unsigned long>(mqttBackoffMs_));
        mqttBackoffMs_ = min(mqttBackoffMs_ * 2UL, static_cast<unsigned long>(AppConfig::MQTT_RETRY_MAX_MS));
    }
}

void MqttRawSensorPublisher::onMqttMessageStatic(char* topic, byte* payload, unsigned int length) {
    if (activeInstance_ == nullptr || topic == nullptr || payload == nullptr) {
        return;
    }
    if (strcmp(topic, AppConfig::MQTT_TOPIC_SAMPLING_CFG) == 0) {
        activeInstance_->handleSamplingConfigPayload(payload, length);
    }
}

void MqttRawSensorPublisher::handleSamplingConfigPayload(const uint8_t* payload, unsigned int length) {
    JsonDocument doc;
    if (deserializeJson(doc, payload, length)) {
        return;
    }

    if (doc["enabled"].is<bool>()) {
        samplingCfg_.block_enabled = doc["enabled"].as<bool>();
    }
    if (doc["fs_hz"].is<float>() || doc["fs_hz"].is<int>()) {
        const float reqFs = doc["fs_hz"].as<float>();
        samplingCfg_.fs_hz = constrain(reqFs, 50.0f, 400.0f);
        sensorNode_.configureAdxlOutputDataRate(samplingCfg_.fs_hz);
    }
    if (doc["block_size"].is<size_t>() || doc["block_size"].is<int>()) {
        const size_t reqSize = doc["block_size"].as<size_t>();
        samplingCfg_.block_size = constrain(reqSize, static_cast<size_t>(16), AppConfig::ADXL345_MAX_BLOCK_SIZE);
    }

    Serial.printf("[MQTT-CFG] Muestreo vibracion actualizado: enabled=%s, fs_hz=%.1f, block_size=%u\n",
                  samplingCfg_.block_enabled ? "true" : "false",
                  samplingCfg_.fs_hz,
                  static_cast<unsigned>(samplingCfg_.block_size));
}

bool MqttRawSensorPublisher::publishTemperature(const Ds18b20Reading& reading) {
    if (!reading.valid || !mqttClient_.connected()) {
        return false;
    }

    // Formato exacto: {"sensor": "DS18B20", "temperatura": 28.5, "unidad": "C"}
    JsonDocument doc;
    doc["sensor"]      = "DS18B20";
    doc["temperatura"] = serialized(String(reading.temperatura_c, 2));
    doc["unidad"]      = "C";

    char payload[128];
    const size_t len = serializeJson(doc, payload, sizeof(payload));
    return mqttClient_.publish(AppConfig::MQTT_TOPIC_TEMPERATURA,
                               reinterpret_cast<const uint8_t*>(payload),
                               static_cast<unsigned int>(len),
                               false);
}

bool MqttRawSensorPublisher::publishVibrationSample(const Adxl345Sample& sample) {
    if (!sample.valid || !mqttClient_.connected()) {
        return false;
    }

    // Formato exacto: {"sensor": "ADXL345", "x": 0.015, "y": -0.020, "z": 0.998, "unidad": "g"}
    JsonDocument doc;
    doc["sensor"] = "ADXL345";
    doc["x"]      = serialized(String(sample.x_g, 3));
    doc["y"]      = serialized(String(sample.y_g, 3));
    doc["z"]      = serialized(String(sample.z_g, 3));
    doc["unidad"] = "g";

    char payload[160];
    const size_t len = serializeJson(doc, payload, sizeof(payload));
    return mqttClient_.publish(AppConfig::MQTT_TOPIC_VIBRACION,
                               reinterpret_cast<const uint8_t*>(payload),
                               static_cast<unsigned int>(len),
                               false);
}

bool MqttRawSensorPublisher::publishVibrationBlock(const Adxl345Sample* samples, size_t count, float fsHz) {
    if (samples == nullptr || count == 0 || !mqttClient_.connected()) {
        return false;
    }

    // Bloque temporizado para FFT en el backend:
    // {"sensor":"ADXL345","unidad":"g","fs_hz":200.0,"muestras":[{"t_ms":0,"x":0.015,"y":-0.020,"z":0.998},...]}
    JsonDocument doc;
    doc["sensor"] = "ADXL345";
    doc["unidad"] = "g";
    doc["fs_hz"]  = serialized(String(fsHz, 1));
    JsonArray arr = doc["muestras"].to<JsonArray>();

    for (size_t i = 0; i < count; ++i) {
        if (!samples[i].valid) {
            continue;
        }
        JsonObject item = arr.add<JsonObject>();
        item["t_ms"] = samples[i].t_ms;
        item["x"]    = serialized(String(samples[i].x_g, 3));
        item["y"]    = serialized(String(samples[i].y_g, 3));
        item["z"]    = serialized(String(samples[i].z_g, 3));
    }

    String payload;
    payload.reserve(count * 48 + 96);
    serializeJson(doc, payload);
    return mqttClient_.publish(AppConfig::MQTT_TOPIC_VIBRACION_BLOCK, payload.c_str(), false);
}

bool MqttRawSensorPublisher::publishHallRpm(const HallRpmReading& reading) {
    if (!reading.valid || !mqttClient_.connected()) {
        return false;
    }

    // Formato exacto: {"sensor": "HALL", "rpm": 1750, "pulsos": 29, "unidad": "RPM"}
    JsonDocument doc;
    doc["sensor"] = "HALL";
    doc["rpm"]    = reading.rpm;
    doc["pulsos"] = reading.pulsos;
    doc["unidad"] = "RPM";

    char payload[128];
    const size_t len = serializeJson(doc, payload, sizeof(payload));
    return mqttClient_.publish(AppConfig::MQTT_TOPIC_RPM,
                               reinterpret_cast<const uint8_t*>(payload),
                               static_cast<unsigned int>(len),
                               false);
}
