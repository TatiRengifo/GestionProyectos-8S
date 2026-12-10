#ifndef OFFLINE_BUFFER_H
#define OFFLINE_BUFFER_H

#include <Arduino.h>
#include <LittleFS.h>
#include <ArduinoJson.h>

#include "config.h"
#include "sensors.h"
#include "local_alerts.h"

// =============================================================================
// Registro Compacto en Flash No Volátil LittleFS (~128 bytes/trama)
// 3,600 tramas * 128 B = ~460.8 KB (cabe holgadamente en partición LittleFS 1.5 MB)
// Garantiza >= 60 min @ 1 Hz (> 30 min mínimo requerido en HU-08 / CP-05 / MQ-03)
// =============================================================================
struct BufferedTelemetryRecord {
    uint32_t sequence_id;
    char     timestamp_iso[28];   // Marca temporal UTC ISO 8601 original ("2026-12-05T13:15:02.120Z")
    char     operating_mode[24];  // "normal", etc.
    float    temperature_c;
    float    vibration_mms;
    float    vibration_g;
    float    vibration_peak_g;
    float    vibration_crest_factor;
    float    vibration_kurtosis;
    float    vib_x_g;
    float    vib_y_g;
    float    vib_z_g;
    float    current_a;
    float    rpm;
    char     alert_level[10];     // "normal" | "warning" | "critical"
    char     led_color[10];       // "verde"  | "amarillo"| "rojo"
    bool     buzzer_active;
    bool     relay_cutoff;
    int16_t  wifi_rssi_dbm;
    uint32_t thresholds_version;
};

struct RingBufferMetadata {
    uint32_t magic;     // 0x4D4F5431 ("MOT1")
    uint32_t capacity;  // 3600
    uint32_t head;      // Índice de próxima escritura
    uint32_t tail;      // Índice del elemento más antiguo pendiente
    uint32_t count;     // Elementos actualmente almacenados (0..capacity)
    uint32_t checksum;  // XOR simple de integridad de metadatos
};

// =============================================================================
// Cola Circular Persistente en LittleFS con Reenvío Cronológico sin Duplicados
// =============================================================================
class OfflineCircularBuffer {
public:
    OfflineCircularBuffer() = default;

    // Monta LittleFS (formatea si es primer uso) y recupera punteros head/tail tras corte eléctrico
    bool begin();

    // Encola una trama con is_buffered=true preservando su timestamp UTC original
    bool push(uint32_t sequenceId,
              const char* timestampIso,
              const char* operatingMode,
              const SensorReadings& sensors,
              const LocalAlertStatus& localStatus,
              int16_t rssiDbm);

    // Lee hasta maxItems registros en estricto orden cronológico (tail -> head) SIN desencolar aún
    size_t peekChronologicalBatch(BufferedTelemetryRecord* outArray, size_t maxItems);

    // Confirma entrega exitosa al backend/broker y avanza tail de forma atómica (0% pérdida)
    bool commitDeliveredBatch(size_t deliveredCount);

    // Serializa un registro a un JsonObject compatible 100% con contracts/schemas.md §5.1
    static void populateJsonFrame(JsonObject obj,
                                  const BufferedTelemetryRecord& rec,
                                  bool isBufferedFlag);

    size_t count() const { return meta_.count; }
    size_t capacity() const { return meta_.capacity; }
    bool   isEmpty() const { return meta_.count == 0; }
    void   clear();

private:
    bool loadMetadata();
    bool saveMetadata();
    bool writeSlot(uint32_t slotIndex, const BufferedTelemetryRecord& rec);
    bool readSlot(uint32_t slotIndex, BufferedTelemetryRecord& outRec);
    static uint32_t computeChecksum(const RingBufferMetadata& m);

    bool               mounted_ = false;
    RingBufferMetadata meta_    = {0x4D4F5431UL, AppConfig::OFFLINE_RING_CAPACITY, 0, 0, 0, 0};
};

#endif  // OFFLINE_BUFFER_H
