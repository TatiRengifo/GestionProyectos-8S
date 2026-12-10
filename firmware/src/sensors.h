#ifndef SENSORS_H
#define SENSORS_H

#include <Arduino.h>
#include <Wire.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <Adafruit_ADXL345_U.h>
#include <Adafruit_Sensor.h>

#include "pins.h"
#include "config.h"

// =============================================================================
// Estructuras de Medición Cruda — WeMos D1 R32 (3 Sensores Reales -> MQTT)
// Regla Sección 1: La ESP32 adquiere y publica mediciones crudas sin inventar
// valores ni restar gravedad localmente (la aplicación compensa gravedad y FFT).
// =============================================================================

struct Ds18b20Reading {
    float temperatura_c = 0.0f;
    bool  valid         = false;
};

struct Adxl345Sample {
    uint32_t t_ms  = 0;      // Tiempo relativo dentro de un bloque (ms)
    float    x_g   = 0.0f;   // Aceleración cruda eje X en g (incluye componente estática)
    float    y_g   = 0.0f;   // Aceleración cruda eje Y en g
    float    z_g   = 0.0f;   // Aceleración cruda eje Z en g (en reposo horizontal ~0.998 g)
    bool     valid = false;
};

struct HallRpmReading {
    uint32_t rpm    = 0;     // Velocidad rotacional entera en RPM (0 cuando el eje está detenido)
    uint32_t pulsos = 0;     // Conteo exacto de pulsos Hall en la ventana de medición
    bool     valid  = false;
};

// Estructura legada mantenida para compatibilidad de compilación con módulos auxiliares
struct SensorReadings {
    float temperature_c          = 25.0f;
    float vibration_mms          = 0.0f;
    float vibration_g            = 0.0f;
    float vibration_peak_g       = 0.0f;
    float vibration_crest_factor = 1.41f;
    float vibration_kurtosis     = 3.00f;
    float vib_x_g                = 0.0f;
    float vib_y_g                = 0.0f;
    float vib_z_g                = 1.0f;
    float current_a              = 0.0f;
    float rpm                    = 0.0f;
    bool  temp_sensor_ok         = false;
    bool  imu_sensor_ok          = false;
    bool  valid                  = false;
};

// =============================================================================
// Adquisición Cruda de Hardware Real en WeMos D1 R32:
//   - DS18B20 (GPIO 4 / A1)
//   - ADXL345 I2C 0x53 (SDA=GPIO 21, SCL=GPIO 22, ±4g Full-Res 3.9 mg/LSB, 200-400 Hz)
//   - HALL SS49E / A3144 (GPIO 27 / D6, interrupción IRAM_ATTR con antirrebote)
// =============================================================================
class RawSensorNode {
public:
    RawSensorNode();

    // Inicializa bus 1-Wire (DS18B20), I2C 400 kHz (ADXL345 0x53) e interrupción Hall (GPIO 27)
    bool begin();

    // Ajusta tasa ODR del ADXL345 según la frecuencia de muestreo solicitada (50..400 Hz)
    void configureAdxlOutputDataRate(float fsHz);

    // 1. Lee temperatura cruda desde sonda DS18B20 (°C); retorna valid=false si está desconectada
    Ds18b20Reading readTemperatureDs18b20();

    // 2. Lee muestra puntual triaxial cruda (x, y, z en g) desde registros 0x32..0x37 del ADXL345
    Adxl345Sample readVibrationAdxl345();

    // 3. Captura bloque temporizado de `blockSize` muestras a `fsHz` para análisis espectral FFT
    size_t captureVibrationBlock(Adxl345Sample* outSamples, size_t blockSize, float fsHz);

    // 4. Calcula RPM y conteo de pulsos Hall acumulados en la ventana actual (0 RPM si eje detenido)
    HallRpmReading readHallRpmWindow();

    bool isDs18b20Ready() const { return ds18b20Ready_; }
    bool isAdxl345Ready() const { return adxlReady_; }
    uint8_t adxlAddress() const { return adxlAddr_; }

private:
    bool initAdxl345Registers(uint8_t i2cAddr);
    bool writeAdxlRegister(uint8_t reg, uint8_t value);
    bool readAdxlRegisters(uint8_t startReg, uint8_t* buffer, size_t len);

    OneWire                   oneWire_;
    DallasTemperature         ds18b20_;
    Adafruit_ADXL345_Unified  adxlDriver_;

    bool     ds18b20Ready_      = false;
    bool     adxlReady_         = false;
    uint8_t  adxlAddr_          = AppConfig::ADXL345_ADDR_PRIMARY;

    uint32_t lastTempReqMs_     = 0;
    float    cachedTempC_       = NAN;
    bool     hasValidTemp_      = false;

    uint32_t lastHallWindowMs_  = 0;
    uint32_t prevHallPulses_    = 0;
};

#endif  // SENSORS_H
