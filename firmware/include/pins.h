#ifndef PINS_H
#define PINS_H

#include <Arduino.h>

// =============================================================================
// Mapa Oficial de Pines GPIO — WeMos D1 R32 (Based ESP32 V1.0.0)
// Arquitectura Fase 3: Adquisición Pura de 3 Sensores Reales -> Mosquitto MQTT
//
// Sensores activos instrumentados en WeMos D1 R32:
//   1. DS18B20 (Temperatura)     -> GPIO 4  (Serigrafía A1 / IO4, pull-up 4.7 kOhm a 3.3V)
//   2. ADXL345 (Vibración XYZ)   -> GPIO 21 (SDA) y GPIO 22 (SCL) @ 3.3V, I2C 0x53 (400 kHz)
//   3. HALL SS49E / A3144 (RPM)  -> GPIO 27 (Serigrafía D6 / IO27, ISR IRAM_ATTR @ 3.3V)
//
// Reglas eléctricas verificadas (Mitigación R01 / R13 / CP-01):
// - SE EVITAN pines de boot-strapping (GPIO 0, 2, 5, 12, 15) y flash SPI (6..11).
// - SE EVITAN canales ADC2 cuando la radio Wi-Fi está activa.
// - SE EVITA GPIO 14 por tren PWM transitorio durante el bootloader ROM.
// =============================================================================

namespace Pins {

// --- 1. Sensor Real Activo: Temperatura DS18B20 (OneWire @ 3.3V) ---
constexpr uint8_t TEMP_ONEWIRE_DQ   = 4;   // WeMos D1 R32 pin A1 (IO4) + pull-up 4.7 kOhm a 3.3V

// --- 2. Sensor Real Activo: Acelerómetro Triaxial ADXL345 (I2C 0x53 @ 3.3V) ---
constexpr uint8_t I2C_SDA           = 21;  // WeMos D1 R32 pin dedicado SDA (IO21)
constexpr uint8_t I2C_SCL           = 22;  // WeMos D1 R32 pin dedicado SCL (IO22)
constexpr uint8_t ADXL345_INT1_PIN  = 35;  // WeMos D1 R32 pin A2 (GPI35, entrada pura Data-Ready opc.)

// --- 3. Sensor Real Activo: Sensor Efecto Hall SS49E / A3144 (Pulsos RPM @ 3.3V) ---
constexpr uint8_t HALL_RPM_PIN      = 27;  // WeMos D1 R32 pin D6 (IO27) con interrupción IRAM_ATTR

// --- Pines de Expansión / Reserva Documentados (libres de colisión boot/ADC2) ---
constexpr uint8_t MAX6675_SCK       = 18;  // Reserva VSPI SCK (D13)
constexpr uint8_t MAX6675_MISO      = 19;  // Reserva VSPI MISO (D12)
constexpr uint8_t MAX6675_CS        = 23;  // Reserva VSPI CS (D11)
constexpr uint8_t CURRENT_ADC1_PIN  = 34;  // Reserva ADC1_CH6 entrada pura (si se acopla ACS712 futuro)
constexpr uint8_t LED_GREEN_NORMAL  = 25;  // Reserva indicador estado local
constexpr uint8_t LED_YELLOW_WARN   = 26;  // Reserva indicador advertencia
constexpr uint8_t LED_RED_CRITICAL  = 33;  // Reserva indicador crítico
constexpr uint8_t BUZZER_ACTIVE_PIN = 32;  // Reserva salida transistor NPN
constexpr uint8_t RELAY_CUTOFF_PIN  = 16;  // Reserva salida optoacoplada libre de glitch de arranque
constexpr uint8_t LOCAL_TEST_BTN    = 39;  // Reserva entrada pura GPI39 (VN)

}  // namespace Pins

// Alias de compatibilidad semántica para rutinas compartidas
namespace PinAliases {
constexpr uint8_t RPM_OPTICAL_PIN = Pins::HALL_RPM_PIN;
constexpr uint8_t MPU_INT_PIN     = Pins::ADXL345_INT1_PIN;
}

// =============================================================================
// Parámetros Eléctricos de Referencia (Compatibilidad 3.3V / 5V — Mitigación R01)
// - ADXL345, DS18B20 y salida digital del sensor Hall operan estrictamente a 3.3V.
// - Si en una expansión futura se conecta un transductor analógico de 5V (p.ej. ACS712)
//   sobre GPIO 34 (ADC1_CH6), se emplea el divisor R1=10.0 kOhm / R2=20.0 kOhm + C_f=100 nF.
// =============================================================================
namespace ElectricalConfig {

constexpr float LOGIC_RAIL_VOLTS           = 3.3f;
constexpr float ADXL345_FULLRES_G_PER_LSB  = 0.00390625f; // 1/256 g/LSB (~3.9 mg/LSB en FULL_RES ±4g)

constexpr float ACS712_R1_KOHM             = 10.0f;
constexpr float ACS712_R2_KOHM             = 20.0f;
constexpr float ACS712_DIVIDER_GAIN        = ACS712_R2_KOHM / (ACS712_R1_KOHM + ACS712_R2_KOHM);
constexpr float ACS712_INV_DIVIDER_RATIO   = (ACS712_R1_KOHM + ACS712_R2_KOHM) / ACS712_R2_KOHM;
constexpr float ACS712_ZERO_MV_AT_5V       = 2500.0f;
constexpr float ACS712_SENSITIVITY_MV_A    = 100.0f;
constexpr float CURRENT_NOISE_FLOOR_A      = 0.08f;

}  // namespace ElectricalConfig

#endif  // PINS_H
