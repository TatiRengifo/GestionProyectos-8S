#ifndef LOCAL_ALERTS_H
#define LOCAL_ALERTS_H

#include <Arduino.h>
#include "pins.h"
#include "config.h"
#include "sensors.h"

// =============================================================================
// Niveles y Umbrales Operativos (contracts/schemas.md §3.2 y §5.1)
// =============================================================================
enum class AlertLevel : uint8_t {
    NORMAL   = 0,
    WARNING  = 1,
    CRITICAL = 2
};

struct ThresholdPair {
    float warning;
    float critical;
};

struct MotorThresholds {
    ThresholdPair temperature_c = {AppConfig::TEMP_DEFAULT_WARNING_C,  AppConfig::TEMP_DEFAULT_CRITICAL_C};
    ThresholdPair vibration_mms = {AppConfig::VIB_DEFAULT_WARNING_MMS, AppConfig::VIB_DEFAULT_CRITICAL_MMS};
    ThresholdPair current_a     = {AppConfig::CURR_DEFAULT_WARNING_A,  AppConfig::CURR_DEFAULT_CRITICAL_A};
    ThresholdPair rpm           = {AppConfig::RPM_DEFAULT_WARNING,     AppConfig::RPM_DEFAULT_CRITICAL};
    uint32_t      version       = 1;
};

struct LocalAlertStatus {
    AlertLevel  level              = AlertLevel::NORMAL;
    const char* alert_level_str    = "normal";  // "normal" | "warning" | "critical"
    const char* led_color          = "verde";   // "verde"  | "amarillo"| "rojo"
    bool        buzzer_active      = false;
    bool        relay_cutoff       = false;
    uint32_t    thresholds_version = 1;
};

// =============================================================================
// Máquina de Estados Local Autónoma (< 100 ms, 100% Independiente de Wi-Fi)
// Cumple HU-02, EDT 1.4, MQ-02 (< 2.0 s) y CP-03
// =============================================================================
class LocalAlertController {
public:
    LocalAlertController() = default;

    // Configura GPIOs de LEDs, Buzzer (vía NPN) y Relé optoacoplado en estado seguro inicial
    void begin();

    // Valida rangos físicos y regla warning < critical (CP-09) antes de aplicar
    static bool validateThresholds(const MotorThresholds& candidate, String* errorDetail = nullptr);

    // Aplica nuevos umbrales dinámicamente en RAM sin reiniciar el ESP32 (HU-05)
    bool applyThresholds(const MotorThresholds& candidate, String* errorDetail = nullptr);

    // Evalúa las 4 variables y conmuta salidas físicas en microsegundos (sin red)
    const LocalAlertStatus& evaluateAndDrive(const SensorReadings& sensors);

    const MotorThresholds&  thresholds() const { return thresholds_; }
    const LocalAlertStatus& status() const { return status_; }

private:
    void driveHardwareOutputs(AlertLevel level);
    static AlertLevel checkVariable(float value, const ThresholdPair& limits);

    MotorThresholds  thresholds_;
    LocalAlertStatus status_;
};

#endif  // LOCAL_ALERTS_H
