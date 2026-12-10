#include "local_alerts.h"
#include <math.h>

namespace {

bool validatePair(const char* name,
                  const ThresholdPair& pair,
                  float minAllowed,
                  float maxAllowed,
                  String* errorDetail) {
    if (isnan(pair.warning) || isinf(pair.warning) ||
        isnan(pair.critical) || isinf(pair.critical)) {
        if (errorDetail) {
            *errorDetail = String("Valor NaN/Inf no permitido en ") + name;
        }
        return false;
    }
    if (pair.warning < minAllowed || pair.critical > maxAllowed) {
        if (errorDetail) {
            *errorDetail = String("Umbral fuera de rango fisico permitido en ") + name;
        }
        return false;
    }
    if (pair.critical <= pair.warning) {
        if (errorDetail) {
            *errorDetail = String("El umbral critico debe ser estrictamente mayor al de advertencia en ") + name;
        }
        return false;
    }
    return true;
}

}  // namespace

void LocalAlertController::begin() {
    pinMode(Pins::LED_GREEN_NORMAL, OUTPUT);
    pinMode(Pins::LED_YELLOW_WARN, OUTPUT);
    pinMode(Pins::LED_RED_CRITICAL, OUTPUT);
    pinMode(Pins::BUZZER_ACTIVE_PIN, OUTPUT);
    pinMode(Pins::RELAY_CUTOFF_PIN, OUTPUT);

    // Estado inicial seguro: operación normal (LED verde activo, buzzer y corte desactivados)
    driveHardwareOutputs(AlertLevel::NORMAL);
}

bool LocalAlertController::validateThresholds(const MotorThresholds& candidate, String* errorDetail) {
    if (!validatePair("temperature_c", candidate.temperature_c,
                      AppConfig::TEMP_MIN_ALLOWED_C, AppConfig::TEMP_MAX_ALLOWED_C, errorDetail)) {
        return false;
    }
    if (!validatePair("vibration_mms", candidate.vibration_mms,
                      AppConfig::VIB_MIN_ALLOWED_MMS, AppConfig::VIB_MAX_ALLOWED_MMS, errorDetail)) {
        return false;
    }
    if (!validatePair("current_a", candidate.current_a,
                      AppConfig::CURR_MIN_ALLOWED_A, AppConfig::CURR_MAX_ALLOWED_A, errorDetail)) {
        return false;
    }
    if (!validatePair("rpm", candidate.rpm,
                      AppConfig::RPM_MIN_ALLOWED, AppConfig::RPM_MAX_ALLOWED, errorDetail)) {
        return false;
    }
    return true;
}

bool LocalAlertController::applyThresholds(const MotorThresholds& candidate, String* errorDetail) {
    if (!validateThresholds(candidate, errorDetail)) {
        return false;
    }
    thresholds_ = candidate;
    status_.thresholds_version = thresholds_.version;
    return true;
}

AlertLevel LocalAlertController::checkVariable(float value, const ThresholdPair& limits) {
    if (isnan(value) || isinf(value)) {
        return AlertLevel::WARNING;
    }
    if (value >= limits.critical) {
        return AlertLevel::CRITICAL;
    }
    if (value >= limits.warning) {
        return AlertLevel::WARNING;
    }
    return AlertLevel::NORMAL;
}

const LocalAlertStatus& LocalAlertController::evaluateAndDrive(const SensorReadings& sensors) {
    AlertLevel worst = AlertLevel::NORMAL;

    const AlertLevel levels[4] = {
        checkVariable(sensors.temperature_c, thresholds_.temperature_c),
        checkVariable(sensors.vibration_mms, thresholds_.vibration_mms),
        checkVariable(sensors.current_a,     thresholds_.current_a),
        checkVariable(sensors.rpm,           thresholds_.rpm)
    };

    for (const AlertLevel lv : levels) {
        if (static_cast<uint8_t>(lv) > static_cast<uint8_t>(worst)) {
            worst = lv;
        }
    }

    // Detección complementaria de caída severa de RPM bajo carga (sobrecarga mecánica, §3.2)
    if (sensors.current_a > AppConfig::CURRENT_ENERGIZED_MIN_A &&
        sensors.rpm > 50.0f &&
        sensors.rpm < AppConfig::RPM_UNDERLOAD_STALL_WARN) {
        if (worst == AlertLevel::NORMAL) {
            worst = AlertLevel::WARNING;
        }
    }

    driveHardwareOutputs(worst);
    return status_;
}

void LocalAlertController::driveHardwareOutputs(AlertLevel level) {
    status_.level              = level;
    status_.thresholds_version = thresholds_.version;

    switch (level) {
        case AlertLevel::NORMAL:
            status_.alert_level_str = "normal";
            status_.led_color       = "verde";
            status_.buzzer_active   = false;
            status_.relay_cutoff    = false;
            digitalWrite(Pins::LED_GREEN_NORMAL,  HIGH);
            digitalWrite(Pins::LED_YELLOW_WARN,   LOW);
            digitalWrite(Pins::LED_RED_CRITICAL,  LOW);
            digitalWrite(Pins::BUZZER_ACTIVE_PIN, LOW);
            digitalWrite(Pins::RELAY_CUTOFF_PIN,  LOW);
            break;

        case AlertLevel::WARNING:
            status_.alert_level_str = "warning";
            status_.led_color       = "amarillo";
            status_.buzzer_active   = false;
            status_.relay_cutoff    = false;
            digitalWrite(Pins::LED_GREEN_NORMAL,  LOW);
            digitalWrite(Pins::LED_YELLOW_WARN,   HIGH);
            digitalWrite(Pins::LED_RED_CRITICAL,  LOW);
            digitalWrite(Pins::BUZZER_ACTIVE_PIN, LOW);
            digitalWrite(Pins::RELAY_CUTOFF_PIN,  LOW);
            break;

        case AlertLevel::CRITICAL:
            status_.alert_level_str = "critical";
            status_.led_color       = "rojo";
            status_.buzzer_active   = true;
            status_.relay_cutoff    = true;
            digitalWrite(Pins::LED_GREEN_NORMAL,  LOW);
            digitalWrite(Pins::LED_YELLOW_WARN,   LOW);
            digitalWrite(Pins::LED_RED_CRITICAL,  HIGH);
            digitalWrite(Pins::BUZZER_ACTIVE_PIN, HIGH);
            digitalWrite(Pins::RELAY_CUTOFF_PIN,  HIGH);
            break;
    }
}
