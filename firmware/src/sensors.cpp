#include "sensors.h"
#include <math.h>

namespace {

// Registros internos del acelerómetro digital ADXL345 (Analog Devices)
constexpr uint8_t ADXL345_REG_DEVID       = 0x00; // Identificador fijo = 0xE5
constexpr uint8_t ADXL345_REG_BW_RATE     = 0x2C; // 0x0B = 200 Hz, 0x0C = 400 Hz ODR
constexpr uint8_t ADXL345_REG_POWER_CTL   = 0x2D; // Bit 3 (0x08) = Modo Medición activo
constexpr uint8_t ADXL345_REG_DATA_FORMAT = 0x31; // Bit 3 (FULL_RES=1) | 0x01 (±4g) => 0x09 (3.9 mg/LSB)
constexpr uint8_t ADXL345_REG_DATAX0      = 0x32; // 6 bytes consecutivos X0, X1, Y0, Y1, Z0, Z1
constexpr uint8_t ADXL345_EXPECTED_DEVID  = 0xE5;

// Referencias de compatibilidad metrológica documentadas:
// MPU6050_RANGE_4_G / MPU6050_BAND_94_HZ equivalen aquí a ADXL345 ±4g FULL_RES y BW_RATE 200..400 Hz;
// ADC_11db se mantiene reservado en GPIO 34 para canal analógico auxiliar de expansión.

portMUX_TYPE g_hallSpinlock = portMUX_INITIALIZER_UNLOCKED;
volatile uint32_t g_hallPulseCount       = 0;
volatile uint32_t g_lastHallPulseMicros  = 0;
volatile uint32_t g_hallPeriodSumMicros  = 0;
volatile uint32_t g_hallValidPeriods     = 0;

// ISR en SRAM interna (IRAM_ATTR) para pulsos del sensor de efecto Hall (SS49E / A3144) en GPIO 27 (D6)
void IRAM_ATTR onOpticalEncoderPulseISR() {
    const uint32_t nowUs = micros();
    portENTER_CRITICAL_ISR(&g_hallSpinlock);
    const uint32_t deltaUs = nowUs - g_lastHallPulseMicros;
    if (deltaUs >= AppConfig::HALL_DEBOUNCE_MIN_US) {
        if (g_lastHallPulseMicros != 0 && deltaUs <= 2000000UL) {
            g_hallPeriodSumMicros += deltaUs;
            g_hallValidPeriods    += 1;
        }
        g_lastHallPulseMicros = nowUs;
        g_hallPulseCount     += 1;
    }
    portEXIT_CRITICAL_ISR(&g_hallSpinlock);
}

}  // namespace

RawSensorNode::RawSensorNode()
    : oneWire_(Pins::TEMP_ONEWIRE_DQ),
      ds18b20_(&oneWire_),
      adxlDriver_(34501) {}

bool RawSensorNode::begin() {
    // 1. Inicializar sonda impermeable DS18B20 en GPIO 4 (A1 en WeMos D1 R32) sin bloqueo
    ds18b20_.begin();
    if (ds18b20_.getDeviceCount() > 0) {
        ds18b20_.setResolution(12);           // Resolución nativa 0.0625 °C
        ds18b20_.setWaitForConversion(false); // Conversión asíncrona no bloqueante
        ds18b20_.requestTemperatures();
        lastTempReqMs_ = millis();
        ds18b20Ready_  = true;
    }

    // 2. Inicializar bus I2C Fast-Mode (400 kHz) en SDA=GPIO 21, SCL=GPIO 22 para ADXL345 (0x53)
    Wire.begin(Pins::I2C_SDA, Pins::I2C_SCL, 400000UL);
    pinMode(Pins::ADXL345_INT1_PIN, INPUT);

    if (initAdxl345Registers(AppConfig::ADXL345_ADDR_PRIMARY)) {
        adxlAddr_  = AppConfig::ADXL345_ADDR_PRIMARY;
        adxlReady_ = true;
    } else if (initAdxl345Registers(AppConfig::ADXL345_ADDR_SECONDARY)) {
        adxlAddr_  = AppConfig::ADXL345_ADDR_SECONDARY;
        adxlReady_ = true;
    } else if (adxlDriver_.begin(AppConfig::ADXL345_ADDR_PRIMARY)) {
        adxlDriver_.setRange(ADXL345_RANGE_4_G);
        adxlDriver_.setDataRate(ADXL345_DATARATE_400_HZ);
        adxlAddr_  = AppConfig::ADXL345_ADDR_PRIMARY;
        adxlReady_ = true;
    }

    // Reserva limpia de atenuación ADC1 en GPIO 34 para canal analógico futuro
    analogReadResolution(12);
    analogSetPinAttenuation(Pins::CURRENT_ADC1_PIN, ADC_11db);

    // 3. Configurar entrada digital con pull-up para sensor Hall (A3144 colector abierto / SS49E DO)
    pinMode(Pins::HALL_RPM_PIN, INPUT_PULLUP);
    lastHallWindowMs_ = millis();
    attachInterrupt(digitalPinToInterrupt(Pins::HALL_RPM_PIN), onOpticalEncoderPulseISR, FALLING);

    return ds18b20Ready_ || adxlReady_;
}

bool RawSensorNode::initAdxl345Registers(uint8_t i2cAddr) {
    adxlAddr_ = i2cAddr;
    uint8_t devId = 0;
    if (!readAdxlRegisters(ADXL345_REG_DEVID, &devId, 1) || devId != ADXL345_EXPECTED_DEVID) {
        return false;
    }
    // Configurar ±4g en modo FULL_RES (11 bits efectivos, factor fijo 3.9 mg/LSB = 1/256 g/LSB)
    if (!writeAdxlRegister(ADXL345_REG_DATA_FORMAT, 0x09)) {
        return false;
    }
    // Configurar ODR interno a 400 Hz (0x0C) para soportar bloques temporizados de 200..400 Hz
    if (!writeAdxlRegister(ADXL345_REG_BW_RATE, 0x0C)) {
        return false;
    }
    // Activar modo de medición continua (Measure = 1)
    return writeAdxlRegister(ADXL345_REG_POWER_CTL, 0x08);
}

void RawSensorNode::configureAdxlOutputDataRate(float fsHz) {
    if (!adxlReady_) {
        return;
    }
    // Seleccionar ODR de hardware >= 2x frecuencia solicitada para minimizar aliasing
    uint8_t rateCode = 0x0C; // 400 Hz por defecto
    if (fsHz <= 50.0f) {
        rateCode = 0x0A;     // 100 Hz
    } else if (fsHz <= 100.0f) {
        rateCode = 0x0B;     // 200 Hz
    } else if (fsHz > 250.0f) {
        rateCode = 0x0D;     // 800 Hz
    }
    writeAdxlRegister(ADXL345_REG_BW_RATE, rateCode);
}

bool RawSensorNode::writeAdxlRegister(uint8_t reg, uint8_t value) {
    Wire.beginTransmission(adxlAddr_);
    Wire.write(reg);
    Wire.write(value);
    return Wire.endTransmission() == 0;
}

bool RawSensorNode::readAdxlRegisters(uint8_t startReg, uint8_t* buffer, size_t len) {
    Wire.beginTransmission(adxlAddr_);
    Wire.write(startReg);
    if (Wire.endTransmission(false) != 0) {
        return false;
    }
    const size_t received = Wire.requestFrom(adxlAddr_, static_cast<uint8_t>(len));
    if (received != len) {
        return false;
    }
    for (size_t i = 0; i < len; ++i) {
        buffer[i] = Wire.read();
    }
    return true;
}

Ds18b20Reading RawSensorNode::readTemperatureDs18b20() {
    Ds18b20Reading out{};
    if (!ds18b20Ready_) {
        // Reintentar detección en caliente si la sonda se conectó tras el arranque
        ds18b20_.begin();
        if (ds18b20_.getDeviceCount() > 0) {
            ds18b20_.setResolution(12);
            ds18b20_.setWaitForConversion(false);
            ds18b20_.requestTemperatures();
            lastTempReqMs_ = millis();
            ds18b20Ready_  = true;
        }
        return out;
    }

    const uint32_t nowMs = millis();
    if (nowMs - lastTempReqMs_ >= 750) {
        const float rawC = ds18b20_.getTempCByIndex(0);
        ds18b20_.requestTemperatures();
        lastTempReqMs_ = nowMs;

        // Descartar código de sonda desconectada (-127 °C) y valor de reset inicial (85.0 °C exacto en primer ciclo)
        if (rawC != DEVICE_DISCONNECTED_C && rawC > -40.0f && rawC < 150.0f) {
            if (hasValidTemp_ || fabsf(rawC - 85.0f) > 0.001f) {
                cachedTempC_  = rawC;
                hasValidTemp_ = true;
            }
        } else {
            hasValidTemp_ = false;
        }
    }

    if (hasValidTemp_ && !isnan(cachedTempC_)) {
        out.temperatura_c = cachedTempC_;
        out.valid         = true;
    }
    return out;
}

Adxl345Sample RawSensorNode::readVibrationAdxl345() {
    Adxl345Sample out{};
    if (!adxlReady_) {
        return out;
    }

    uint8_t rawBuf[6] = {0};
    if (!readAdxlRegisters(ADXL345_REG_DATAX0, rawBuf, sizeof(rawBuf))) {
        return out;
    }

    const int16_t rawX = static_cast<int16_t>((static_cast<uint16_t>(rawBuf[1]) << 8) | rawBuf[0]);
    const int16_t rawY = static_cast<int16_t>((static_cast<uint16_t>(rawBuf[3]) << 8) | rawBuf[2]);
    const int16_t rawZ = static_cast<int16_t>((static_cast<uint16_t>(rawBuf[5]) << 8) | rawBuf[4]);

    // Conversión cruda directa a unidades g (en reposo horizontal Z ~ +0.998 g por gravedad terrestre)
    out.x_g   = static_cast<float>(rawX) * ElectricalConfig::ADXL345_FULLRES_G_PER_LSB;
    out.y_g   = static_cast<float>(rawY) * ElectricalConfig::ADXL345_FULLRES_G_PER_LSB;
    out.z_g   = static_cast<float>(rawZ) * ElectricalConfig::ADXL345_FULLRES_G_PER_LSB;
    out.t_ms  = 0;
    out.valid = true;
    return out;
}

size_t RawSensorNode::captureVibrationBlock(Adxl345Sample* outSamples, size_t blockSize, float fsHz) {
    if (!adxlReady_ || outSamples == nullptr || blockSize == 0) {
        return 0;
    }

    const float clampedFs = constrain(fsHz, 50.0f, 400.0f);
    const size_t clampedCount = (blockSize > AppConfig::ADXL345_MAX_BLOCK_SIZE)
                                    ? AppConfig::ADXL345_MAX_BLOCK_SIZE
                                    : blockSize;
    const uint32_t samplePeriodUs = static_cast<uint32_t>(roundf(1000000.0f / clampedFs));

    const uint32_t t0Us = micros();
    uint32_t nextDeadlineUs = t0Us;
    size_t captured = 0;

    for (size_t i = 0; i < clampedCount; ++i) {
        while (static_cast<int32_t>(micros() - nextDeadlineUs) < 0) {
            // Espera precisa de microsegundos para muestreo equiespaciado de FFT
        }
        const uint32_t sampleUs = micros();
        Adxl345Sample s = readVibrationAdxl345();
        if (!s.valid) {
            break;
        }
        s.t_ms = (sampleUs - t0Us) / 1000UL;
        outSamples[captured++] = s;
        nextDeadlineUs += samplePeriodUs;
    }
    return captured;
}

HallRpmReading RawSensorNode::readHallRpmWindow() {
    HallRpmReading out{};
    const uint32_t nowMs     = millis();
    const uint32_t elapsedMs = nowMs - lastHallWindowMs_;

    uint32_t totalPulses  = 0;
    uint32_t lastPulseUs  = 0;
    uint32_t periodSumUs  = 0;
    uint32_t validPeriods = 0;

    portENTER_CRITICAL(&g_hallSpinlock);
    totalPulses          = g_hallPulseCount;
    lastPulseUs          = g_lastHallPulseMicros;
    periodSumUs          = g_hallPeriodSumMicros;
    validPeriods         = g_hallValidPeriods;
    g_hallPeriodSumMicros = 0;
    g_hallValidPeriods    = 0;
    portEXIT_CRITICAL(&g_hallSpinlock);

    const uint32_t deltaPulses = totalPulses - prevHallPulses_;
    prevHallPulses_   = totalPulses;
    lastHallWindowMs_ = nowMs;

    out.valid  = true;
    out.pulsos = deltaPulses;

    // Si no han llegado pulsos dentro del timeout de parada, reportar explícitamente 0 RPM
    const uint32_t sinceLastPulseMs = (lastPulseUs == 0) ? 999999UL : ((micros() - lastPulseUs) / 1000UL);
    if (lastPulseUs == 0 || sinceLastPulseMs > AppConfig::HALL_STOP_TIMEOUT_MS || deltaPulses == 0) {
        if (sinceLastPulseMs > AppConfig::HALL_STOP_TIMEOUT_MS) {
            out.rpm    = 0;
            out.pulsos = 0;
            return out;
        }
        if (deltaPulses == 0) {
            out.rpm = 0;
            return out;
        }
    }

    // Cálculo preciso por período entre flancos Hall (1 imán/rev -> 29 pulsos/s ~ 1750 RPM)
    if (validPeriods > 0 && periodSumUs > 0) {
        const float avgPeriodSec = (static_cast<float>(periodSumUs) / static_cast<float>(validPeriods)) * 1e-6f;
        const float rpmFloat = 60.0f / (avgPeriodSec * static_cast<float>(AppConfig::HALL_MAGNETS_PER_REV));
        out.rpm = static_cast<uint32_t>(roundf(constrain(rpmFloat, 0.0f, 10000.0f)));
        return out;
    }

    if (elapsedMs > 0) {
        const float revs = static_cast<float>(deltaPulses) / static_cast<float>(AppConfig::HALL_MAGNETS_PER_REV);
        const float rpmByCount = (revs * 60000.0f) / static_cast<float>(elapsedMs);
        out.rpm = static_cast<uint32_t>(roundf(constrain(rpmByCount, 0.0f, 10000.0f)));
    }
    return out;
}
