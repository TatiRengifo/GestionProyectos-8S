export type FaultClassId =
  | 'normal'
  | 'desbalance'
  | 'sobrecalentamiento'
  | 'sobrecarga'
  | 'desgaste_rodamiento';

export type AlertLevel = 'normal' | 'warning' | 'critical';
export type LedColor = 'verde' | 'amarillo' | 'rojo';
export type HealthBand = 'verde' | 'amarillo' | 'rojo';
export type VariableKey = 'temperature_c' | 'vibration_mms' | 'current_a' | 'rpm';
export type ConnectionStatus = 'online' | 'disconnected';
export type MotorOperationalState =
  | 'encendido'
  | 'detenido'
  | 'apagado'
  | 'sin_comunicacion'
  | 'desconectado';

export type SensorFreshnessState = 'online' | 'stale' | 'missing';

export interface IndividualSensorStatus {
  status: SensorFreshnessState;
  sensor_name: string;
  last_seen_iso?: string | null;
  age_seconds?: number | null;
  topic?: string;
}

export interface SensorStatusMap {
  temperatura: IndividualSensorStatus;
  vibracion: IndividualSensorStatus;
  rpm: IndividualSensorStatus;
  corriente?: IndividualSensorStatus;
}

export interface RpmCorrelations {
  temp_per_1000_rpm?: number | null;
  vib_mms_per_1000_rpm?: number | null;
  heating_while_stopped?: boolean;
  rpm_min_operating?: number;
  rpm_deviation?: boolean;
}

export interface SensorReadings {
  temperature_c: number | null;
  temperature_rate_c_per_min?: number | null;
  abnormal_temp_rise?: boolean;
  vibration_mms: number | null;
  vibration_g?: number | null;
  vibration_std_g?: number | null;
  vibration_peak_g?: number | null;
  vibration_crest_factor?: number | null;
  vibration_kurtosis?: number | null;
  vibration_dominant_freq_hz?: number | null;
  vibration_window_samples?: number | null;
  vib_x_g?: number | null;
  vib_y_g?: number | null;
  vib_z_g?: number | null;
  vib_dynamic_x_g?: number | null;
  vib_dynamic_y_g?: number | null;
  vib_dynamic_z_g?: number | null;
  current_a: number | null;
  rpm: number | null;
  pulsos?: number | null;
}

export interface LocalAlarmStatus {
  alert_level: AlertLevel;
  led_color: LedColor;
  buzzer_active: boolean;
  relay_cutoff: boolean;
  wifi_rssi_dbm?: number;
  thresholds_version?: number;
}

export interface TelemetryFrame {
  schema_version?: string;
  sequence_id?: number;
  motor_id: string;
  timestamp: string;
  source?: 'mqtt_real' | 'http' | 'simulator' | 'seed' | string;
  is_buffered?: boolean;
  operating_mode?: FaultClassId | string;
  pulsos?: number | null;
  sensors: SensorReadings;
  local_status?: LocalAlarmStatus;
}

export interface PredictionResult {
  motor_id?: string;
  timestamp?: string;
  status?:
    | 'ok'
    | 'unavailable'
    | 'model_not_ready'
    | 'insufficient_data'
    | 'error'
    | string;
  model_validated?: boolean;
  model_mode?: string;
  diagnostic_status?: string;
  detail?: string;
  is_anomaly?: boolean | null;
  anomaly_score?: number | null;
  condition?: string | null;
  predicted_class?: FaultClassId | 'motor_detenido' | string | null;
  predicted_label?: string | null;
  confidence?: number | null;
  probabilities?: Partial<Record<FaultClassId, number>> | null;
  health_score?: number | null;
  health_status?: HealthBand | null;
  health_Band?: HealthBand | null;
  rul_hours_estimate?: number | null;
  trend?: string | null;
  recommendation?: string | null;
  inference_latency_ms?: number | null;
}

export interface VariableThresholdPair {
  warning: number;
  critical: number;
}

export type ThresholdsMap = Record<VariableKey, VariableThresholdPair>;

export interface NotificationConfig {
  recipient_email: string;
  cooldown_seconds: number;
  smtp_enabled: boolean;
}

export interface ThresholdsPayload {
  motor_id: string;
  version: number;
  updated_at?: string;
  rpm_min_operating?: number;
  thresholds: ThresholdsMap;
  notification_config: NotificationConfig;
}

export interface MqttBrokerStatus {
  connected: boolean;
  broker_host: string;
  broker_port: number;
  subscribed_topics: string[];
  last_message_iso: string | null;
  topic_counts: Record<string, number>;
  total_messages: number;
  duplicates_ignored: number;
  invalid_json_count: number;
  real_data_active?: boolean;
}

export interface MqttSamplingConfig {
  motor_id?: string;
  fs_hz: number;
  block_size: number;
}

export interface MotorEventRecord {
  id: string | number;
  motor_id: string;
  event_type: string;
  severity: 'normal' | 'info' | 'warning' | 'critical' | string;
  title: string;
  description: string;
  sensor?: string | null;
  measured_value?: number | string | null;
  unit?: string | null;
  timestamp: string;
}

export interface LiveMotorSnapshot {
  motor_id: string;
  connection_status: ConnectionStatus;
  motor_state: MotorOperationalState;
  is_stopped?: boolean;
  real_data_active?: boolean;
  data_available: boolean;
  seconds_since_last_frame?: number | null;
  status_message: string;
  sensor_status?: Partial<SensorStatusMap>;
  rpm_correlations?: RpmCorrelations;
  temperature_rate_c_per_min?: number | null;
  abnormal_temp_rise?: boolean;
  latest_telemetry: TelemetryFrame | null;
  latest_prediction: PredictionResult | null;
  active_thresholds?: ThresholdsMap;
  operating_hours_total?: number;
  recent_alert?: NotificationRecord | null;
  recent_event?: MotorEventRecord | null;
}

export interface LiveTrendPoint {
  timeLabel: string;
  timestamp: string;
  temperature_c: number | null;
  temperature_rate_c_per_min?: number | null;
  vibration_mms: number | null;
  vibration_g: number | null;
  vibration_std_g: number | null;
  vib_x_g: number | null;
  vib_y_g: number | null;
  vib_z_g: number | null;
  vib_dynamic_x_g?: number | null;
  vib_dynamic_y_g?: number | null;
  vib_dynamic_z_g?: number | null;
  current_a: number | null;
  rpm: number | null;
  pulsos: number | null;
  health_score?: number;
  alert_level: AlertLevel;
}

export interface HistoryQueryFilters {
  motor_id: string;
  start_date?: string;
  end_date?: string;
  variable: 'all' | VariableKey;
  event_type:
    | 'all'
    | 'normal'
    | 'warning'
    | 'critical'
    | FaultClassId;
  page: number;
  page_size: number;
}

export interface HistoryItem {
  id?: number | string;
  timestamp: string;
  motor_id: string;
  source?: string;
  temperature_c: number | null;
  vibration_mms: number | null;
  vibration_g: number | null;
  vibration_std_g: number | null;
  vib_x_g: number | null;
  vib_y_g: number | null;
  vib_z_g: number | null;
  current_a: number | null;
  rpm: number | null;
  pulsos: number | null;
  alert_level: AlertLevel | string;
  predicted_class: FaultClassId | string | null;
  predicted_label?: string | null;
  confidence: number | null;
  health_score: number | null;
  is_buffered: boolean;
}

export interface HistoryResponse {
  items: HistoryItem[];
  total: number;
  page: number;
  page_size: number;
  empty_message: string | null;
}

export interface HealthHistoryPoint {
  timestamp: string;
  date_label: string;
  avg_health_score: number;
  min_health_score: number;
  band: HealthBand;
  avg_temperature_c: number | null;
  avg_vibration_mms: number | null;
  avg_current_a: number | null;
  anomaly_count: number;
}

export interface HealthScoreHistoryResponse {
  motor_id: string;
  current_health_score: number | null;
  current_band: HealthBand;
  operating_hours_total: number;
  rul_hours_estimate: number | null;
  recommendation: string;
  series_7d: HealthHistoryPoint[];
}

export interface NotificationRecord {
  id?: number | string;
  motor_id: string;
  status: 'sent_smtp' | 'logged_local_outbox' | 'suppressed_cooldown' | string;
  trigger_source: string;
  variable_or_fault: string;
  measured_value: number | string | null;
  severity: AlertLevel | string;
  recipient: string;
  cooldown_seconds: number;
  created_at: string;
  dispatch_latency_ms?: number | null;
  message?: string;
}

export interface BackendHealthStatus {
  status: string;
  mqtt_connected?: boolean;
  ai_service_reachable?: boolean;
  db_status?: string;
  rejected_corrupt_frames?: number;
  real_data_active?: boolean;
}

export interface SimulatorStatus {
  motor_id: string;
  running: boolean;
  node_powered: boolean;
  wifi_connected: boolean;
  operating_mode: FaultClassId;
  publish_interval_sec: number;
  sequence_id: number;
  buffered_frames_count: number;
  buffer_capacity_frames: number;
  batches_flushed: number;
  last_telemetry?: TelemetryFrame | null;
  local_status?: LocalAlarmStatus;
  active_thresholds?: ThresholdsMap;
}
