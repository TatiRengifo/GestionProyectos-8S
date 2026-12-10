#include "offline_buffer.h"
#include <string.h>

namespace {
constexpr uint32_t kRingMagic = 0x4D4F5431UL;
}

uint32_t OfflineCircularBuffer::computeChecksum(const RingBufferMetadata& m) {
    return m.magic ^ m.capacity ^ (m.head << 1) ^ (m.tail << 2) ^ (m.count << 3) ^ 0xA55AA55AUL;
}

bool OfflineCircularBuffer::begin() {
    if (!LittleFS.begin(true)) {
        return false;
    }
    mounted_ = true;

    if (!loadMetadata()) {
        meta_.magic    = kRingMagic;
        meta_.capacity = AppConfig::OFFLINE_RING_CAPACITY;
        meta_.head     = 0;
        meta_.tail     = 0;
        meta_.count    = 0;
        saveMetadata();
    }

    // Asegurar archivo contenedor en LittleFS
    if (!LittleFS.exists(AppConfig::LITTLEFS_RING_DATA)) {
        File f = LittleFS.open(AppConfig::LITTLEFS_RING_DATA, "w");
        if (!f) {
            return false;
        }
        f.close();
    }
    return true;
}

bool OfflineCircularBuffer::loadMetadata() {
    if (!LittleFS.exists(AppConfig::LITTLEFS_RING_META)) {
        return false;
    }
    File f = LittleFS.open(AppConfig::LITTLEFS_RING_META, "r");
    if (!f || f.size() != sizeof(RingBufferMetadata)) {
        if (f) f.close();
        return false;
    }
    RingBufferMetadata loaded{};
    const size_t n = f.read(reinterpret_cast<uint8_t*>(&loaded), sizeof(RingBufferMetadata));
    f.close();

    if (n != sizeof(RingBufferMetadata) ||
        loaded.magic != kRingMagic ||
        loaded.capacity != AppConfig::OFFLINE_RING_CAPACITY ||
        loaded.count > loaded.capacity ||
        loaded.checksum != computeChecksum(loaded)) {
        return false;
    }
    meta_ = loaded;
    return true;
}

bool OfflineCircularBuffer::saveMetadata() {
    if (!mounted_) {
        return false;
    }
    meta_.checksum = computeChecksum(meta_);
    File f = LittleFS.open(AppConfig::LITTLEFS_RING_META, "w");
    if (!f) {
        return false;
    }
    const size_t n = f.write(reinterpret_cast<const uint8_t*>(&meta_), sizeof(RingBufferMetadata));
    f.flush();
    f.close();
    return n == sizeof(RingBufferMetadata);
}

bool OfflineCircularBuffer::writeSlot(uint32_t slotIndex, const BufferedTelemetryRecord& rec) {
    File f = LittleFS.open(AppConfig::LITTLEFS_RING_DATA, "r+");
    if (!f) {
        f = LittleFS.open(AppConfig::LITTLEFS_RING_DATA, "w+");
        if (!f) return false;
    }
    const size_t offset = static_cast<size_t>(slotIndex) * sizeof(BufferedTelemetryRecord);
    if (!f.seek(offset, SeekSet)) {
        f.close();
        return false;
    }
    const size_t written = f.write(reinterpret_cast<const uint8_t*>(&rec), sizeof(BufferedTelemetryRecord));
    f.flush();
    f.close();
    return written == sizeof(BufferedTelemetryRecord);
}

bool OfflineCircularBuffer::readSlot(uint32_t slotIndex, BufferedTelemetryRecord& outRec) {
    File f = LittleFS.open(AppConfig::LITTLEFS_RING_DATA, "r");
    if (!f) {
        return false;
    }
    const size_t offset = static_cast<size_t>(slotIndex) * sizeof(BufferedTelemetryRecord);
    if (!f.seek(offset, SeekSet)) {
        f.close();
        return false;
    }
    const size_t n = f.read(reinterpret_cast<uint8_t*>(&outRec), sizeof(BufferedTelemetryRecord));
    f.close();
    return n == sizeof(BufferedTelemetryRecord);
}

bool OfflineCircularBuffer::push(uint32_t sequenceId,
                                 const char* timestampIso,
                                 const char* operatingMode,
                                 const SensorReadings& sensors,
                                 const LocalAlertStatus& localStatus,
                                 int16_t rssiDbm) {
    if (!mounted_) {
        return false;
    }

    BufferedTelemetryRecord rec{};
    rec.sequence_id = sequenceId;
    strncpy(rec.timestamp_iso, timestampIso, sizeof(rec.timestamp_iso) - 1);
    strncpy(rec.operating_mode, operatingMode, sizeof(rec.operating_mode) - 1);

    rec.temperature_c          = sensors.temperature_c;
    rec.vibration_mms          = sensors.vibration_mms;
    rec.vibration_g            = sensors.vibration_g;
    rec.vibration_peak_g       = sensors.vibration_peak_g;
    rec.vibration_crest_factor = sensors.vibration_crest_factor;
    rec.vibration_kurtosis     = sensors.vibration_kurtosis;
    rec.vib_x_g                = sensors.vib_x_g;
    rec.vib_y_g                = sensors.vib_y_g;
    rec.vib_z_g                = sensors.vib_z_g;
    rec.current_a              = sensors.current_a;
    rec.rpm                    = sensors.rpm;

    strncpy(rec.alert_level, localStatus.alert_level_str, sizeof(rec.alert_level) - 1);
    strncpy(rec.led_color, localStatus.led_color, sizeof(rec.led_color) - 1);
    rec.buzzer_active      = localStatus.buzzer_active;
    rec.relay_cutoff       = localStatus.relay_cutoff;
    rec.wifi_rssi_dbm      = rssiDbm;
    rec.thresholds_version = localStatus.thresholds_version;

    if (!writeSlot(meta_.head, rec)) {
        return false;
    }

    meta_.head = (meta_.head + 1) % meta_.capacity;
    if (meta_.count == meta_.capacity) {
        // Sobreescritura circular controlada si el corte supera 60 minutos (preserva orden tail->head)
        meta_.tail = (meta_.tail + 1) % meta_.capacity;
    } else {
        meta_.count += 1;
    }

    return saveMetadata();
}

size_t OfflineCircularBuffer::peekChronologicalBatch(BufferedTelemetryRecord* outArray, size_t maxItems) {
    if (!mounted_ || meta_.count == 0 || outArray == nullptr || maxItems == 0) {
        return 0;
    }

    const size_t toRead = (meta_.count < maxItems) ? meta_.count : maxItems;
    size_t readOk = 0;

    for (size_t i = 0; i < toRead; ++i) {
        const uint32_t idx = (meta_.tail + i) % meta_.capacity;
        if (!readSlot(idx, outArray[readOk])) {
            break;
        }
        ++readOk;
    }
    return readOk;
}

bool OfflineCircularBuffer::commitDeliveredBatch(size_t deliveredCount) {
    if (!mounted_ || deliveredCount == 0) {
        return true;
    }
    if (deliveredCount >= meta_.count) {
        meta_.tail  = meta_.head;
        meta_.count = 0;
    } else {
        meta_.tail   = (meta_.tail + deliveredCount) % meta_.capacity;
        meta_.count -= deliveredCount;
    }
    return saveMetadata();
}

void OfflineCircularBuffer::clear() {
    meta_.head  = 0;
    meta_.tail  = 0;
    meta_.count = 0;
    saveMetadata();
}

void OfflineCircularBuffer::populateJsonFrame(JsonObject obj,
                                              const BufferedTelemetryRecord& rec,
                                              bool isBufferedFlag) {
    obj["schema_version"] = AppConfig::SCHEMA_VERSION;
    obj["sequence_id"]    = rec.sequence_id;
    obj["motor_id"]       = AppConfig::MOTOR_ID;
    obj["timestamp"]      = rec.timestamp_iso;
    obj["is_buffered"]    = isBufferedFlag;
    obj["operating_mode"] = rec.operating_mode;

    JsonObject s = obj["sensors"].to<JsonObject>();
    s["temperature_c"]          = serialized(String(rec.temperature_c, 2));
    s["vibration_mms"]          = serialized(String(rec.vibration_mms, 2));
    s["vibration_g"]            = serialized(String(rec.vibration_g, 3));
    s["vibration_peak_g"]       = serialized(String(rec.vibration_peak_g, 3));
    s["vibration_crest_factor"] = serialized(String(rec.vibration_crest_factor, 2));
    s["vibration_kurtosis"]     = serialized(String(rec.vibration_kurtosis, 2));
    s["vib_x_g"]                = serialized(String(rec.vib_x_g, 3));
    s["vib_y_g"]                = serialized(String(rec.vib_y_g, 3));
    s["vib_z_g"]                = serialized(String(rec.vib_z_g, 3));
    s["current_a"]              = serialized(String(rec.current_a, 2));
    s["rpm"]                    = serialized(String(rec.rpm, 1));

    JsonObject ls = obj["local_status"].to<JsonObject>();
    ls["alert_level"]        = rec.alert_level;
    ls["led_color"]          = rec.led_color;
    ls["buzzer_active"]      = rec.buzzer_active;
    ls["relay_cutoff"]       = rec.relay_cutoff;
    ls["wifi_rssi_dbm"]      = rec.wifi_rssi_dbm;
    ls["thresholds_version"] = rec.thresholds_version;
}
