import { DEFAULT_MOTOR_ID, DEFAULT_THRESHOLDS } from '../constants/domain';
import type {
  BackendHealthStatus,
  FaultClassId,
  HealthScoreHistoryResponse,
  HistoryItem,
  HistoryQueryFilters,
  HistoryResponse,
  LiveMotorSnapshot,
  MotorEventRecord,
  MqttBrokerStatus,
  MqttSamplingConfig,
  NotificationRecord,
  SimulatorStatus,
  ThresholdsPayload,
} from '../types/telemetry';

const rawApiUrl = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/+$/, '');
const rawSimulatorUrl = (import.meta.env.VITE_SIMULATOR_URL || 'http://localhost:8002').replace(/\/+$/, '');

export const API_BASE_URL = rawApiUrl;
export const SIMULATOR_BASE_URL = rawSimulatorUrl;
export const WS_TELEMETRY_URL =
  import.meta.env.VITE_WS_URL ||
  `${rawApiUrl.replace(/^http/, 'ws')}/ws/telemetry`;

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
  }
}

async function parseErrorDetail(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body?.detail === 'string') return body.detail;
    if (Array.isArray(body?.detail)) {
      return body.detail
        .map((item: { msg?: string; loc?: (string | number)[] }) => {
          const field = item.loc ? item.loc.slice(-1)[0] : '';
          return field ? `${field}: ${item.msg ?? 'valor inválido'}` : item.msg ?? 'Valor inválido';
        })
        .join(' | ');
    }
    if (typeof body?.message === 'string') return body.message;
  } catch {
    // ignore JSON parse failure
  }
  return `Error HTTP ${res.status}: ${res.statusText || 'Solicitud rechazada por el servidor'}`;
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    ...init,
    headers: {
      Accept: 'application/json',
      ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
      ...(init?.headers ?? {}),
    },
  });

  if (!res.ok) {
    const detail = await parseErrorDetail(res);
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as T;
}

const numOrNull = (v: unknown): number | null => {
  if (v === null || v === undefined || v === '') return null;
  const parsed = Number(v);
  return Number.isFinite(parsed) ? parsed : null;
};

// ---------------------------------------------------------------------------
// Backend Core REST Client (Port 8000)
// ---------------------------------------------------------------------------

export async function fetchBackendHealth(): Promise<BackendHealthStatus> {
  return requestJson<BackendHealthStatus>(`${API_BASE_URL}/health`);
}

export async function fetchLiveSnapshot(motorId = DEFAULT_MOTOR_ID): Promise<LiveMotorSnapshot> {
  try {
    return await requestJson<LiveMotorSnapshot>(
      `${API_BASE_URL}/api/v1/motors/${encodeURIComponent(motorId)}/live`
    );
  } catch {
    return requestJson<LiveMotorSnapshot>(`${API_BASE_URL}/api/v1/live`);
  }
}

export async function fetchMqttStatus(): Promise<MqttBrokerStatus> {
  const raw = await requestJson<Record<string, unknown>>(
    `${API_BASE_URL}/api/v1/mqtt/status`
  );
  const topicCountsRaw =
    (raw.topic_counts as Record<string, number> | undefined) ??
    (raw.per_topic_counts as Record<string, number> | undefined) ??
    (raw.messages_by_topic as Record<string, number> | undefined) ??
    {};

  const computedTotal = Object.values(topicCountsRaw).reduce(
    (acc, val) => acc + (typeof val === 'number' ? val : 0),
    0
  );

  return {
    connected: Boolean(raw.connected ?? raw.mqtt_connected ?? false),
    broker_host: String(raw.broker_host ?? raw.host ?? raw.broker_ip ?? 'localhost'),
    broker_port: Number(raw.broker_port ?? raw.port ?? 1883),
    subscribed_topics: Array.isArray(raw.subscribed_topics)
      ? (raw.subscribed_topics as string[])
      : Array.isArray(raw.topics)
      ? (raw.topics as string[])
      : ['motores/+/#'],
    last_message_iso:
      (raw.last_message_iso as string | null | undefined) ??
      (raw.last_message_timestamp as string | null | undefined) ??
      (raw.last_message_at as string | null | undefined) ??
      null,
    topic_counts: topicCountsRaw,
    total_messages:
      typeof raw.total_messages === 'number' ? raw.total_messages : computedTotal,
    duplicates_ignored: Number(raw.duplicates_ignored ?? 0),
    invalid_json_count: Number(
      raw.invalid_json_count ?? raw.rejected_corrupt_frames ?? 0
    ),
    real_data_active:
      typeof raw.real_data_active === 'boolean' ? raw.real_data_active : undefined,
  };
}

export async function fetchMqttSamplingConfig(
  motorId = DEFAULT_MOTOR_ID
): Promise<MqttSamplingConfig> {
  return requestJson<MqttSamplingConfig>(
    `${API_BASE_URL}/api/v1/mqtt/sampling-config?motor_id=${encodeURIComponent(motorId)}`
  );
}

export async function updateMqttSamplingConfig(
  payload: MqttSamplingConfig
): Promise<MqttSamplingConfig> {
  return requestJson<MqttSamplingConfig>(
    `${API_BASE_URL}/api/v1/mqtt/sampling-config`,
    {
      method: 'PUT',
      body: JSON.stringify(payload),
    }
  );
}

function normalizeMotorEvent(raw: Record<string, unknown>, idx: number): MotorEventRecord {
  const ts = String(
    raw.timestamp ?? raw.created_at ?? raw.timestamp_iso ?? new Date().toISOString()
  );
  const evType = String(raw.event_type ?? raw.type ?? raw.category ?? 'evento_operativo');
  const title = String(
    raw.title ??
      raw.summary ??
      raw.variable_or_fault ??
      evType.replace(/_/g, ' ')
  );
  const description = String(
    raw.description ?? raw.message ?? raw.detail ?? title
  );

  return {
    id: (raw.id as string | number | undefined) ?? `${ts}-${idx}`,
    motor_id: String(raw.motor_id ?? DEFAULT_MOTOR_ID),
    event_type: evType,
    severity: String(raw.severity ?? raw.level ?? 'info'),
    title,
    description,
    sensor: (raw.sensor as string | null | undefined) ?? (raw.source as string | null | undefined) ?? null,
    measured_value:
      (raw.measured_value as number | string | null | undefined) ??
      (raw.value as number | string | null | undefined) ??
      null,
    unit: (raw.unit as string | null | undefined) ?? null,
    timestamp: ts,
  };
}

export async function fetchMotorEvents(
  motorId = DEFAULT_MOTOR_ID,
  limit = 100
): Promise<MotorEventRecord[]> {
  const raw = await requestJson<
    | Record<string, unknown>[]
    | { items?: Record<string, unknown>[]; events?: Record<string, unknown>[] }
  >(
    `${API_BASE_URL}/api/v1/events?motor_id=${encodeURIComponent(motorId)}&limit=${limit}`
  );

  const list = Array.isArray(raw)
    ? raw
    : Array.isArray(raw?.items)
    ? raw.items
    : Array.isArray(raw?.events)
    ? raw.events
    : [];

  return list.map(normalizeMotorEvent);
}

export async function fetchThresholds(motorId = DEFAULT_MOTOR_ID): Promise<ThresholdsPayload> {
  const data = await requestJson<Partial<ThresholdsPayload>>(
    `${API_BASE_URL}/api/v1/thresholds?motor_id=${encodeURIComponent(motorId)}`
  );
  return {
    motor_id: data.motor_id ?? motorId,
    version: data.version ?? 1,
    updated_at: data.updated_at,
    rpm_min_operating: data.rpm_min_operating,
    thresholds: {
      temperature_c: data.thresholds?.temperature_c ?? DEFAULT_THRESHOLDS.temperature_c,
      vibration_mms: data.thresholds?.vibration_mms ?? DEFAULT_THRESHOLDS.vibration_mms,
      current_a: data.thresholds?.current_a ?? DEFAULT_THRESHOLDS.current_a,
      rpm: data.thresholds?.rpm ?? DEFAULT_THRESHOLDS.rpm,
    },
    notification_config: data.notification_config ?? {
      recipient_email: 'mantenimiento@planta.local',
      cooldown_seconds: 300,
      smtp_enabled: true,
    },
  };
}

export async function updateThresholds(payload: {
  motor_id: string;
  thresholds: ThresholdsPayload['thresholds'];
  notification_config: ThresholdsPayload['notification_config'];
}): Promise<ThresholdsPayload> {
  return requestJson<ThresholdsPayload>(`${API_BASE_URL}/api/v1/thresholds`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  });
}

function normalizeHistoryItem(raw: Record<string, unknown>): HistoryItem {
  const sensors = (raw.sensors as Record<string, unknown> | undefined) ?? {};
  const localStatus = (raw.local_status as Record<string, unknown> | undefined) ?? {};
  const prediction = (raw.prediction as Record<string, unknown> | undefined) ?? {};

  const vibrationMms = numOrNull(raw.vibration_mms ?? sensors.vibration_mms);
  const vibrationG =
    numOrNull(raw.vibration_g ?? sensors.vibration_g) ??
    (vibrationMms !== null ? Number((vibrationMms * 0.11).toFixed(3)) : null);

  return {
    id: (raw.id as number | string | undefined) ?? undefined,
    timestamp: String(raw.timestamp ?? raw.timestamp_iso ?? new Date().toISOString()),
    motor_id: String(raw.motor_id ?? DEFAULT_MOTOR_ID),
    source: (raw.source as string | undefined) ?? undefined,
    temperature_c: numOrNull(raw.temperature_c ?? sensors.temperature_c),
    vibration_mms: vibrationMms,
    vibration_g: vibrationG,
    vibration_std_g: numOrNull(raw.vibration_std_g ?? sensors.vibration_std_g),
    vib_x_g: numOrNull(raw.vib_x_g ?? sensors.vib_x_g),
    vib_y_g: numOrNull(raw.vib_y_g ?? sensors.vib_y_g),
    vib_z_g: numOrNull(raw.vib_z_g ?? sensors.vib_z_g),
    // CRITICAL: Keep null when current_a is not measured (3-sensor ESP32 MQTT mode)
    current_a: numOrNull(raw.current_a ?? sensors.current_a),
    rpm: numOrNull(raw.rpm ?? sensors.rpm),
    pulsos: numOrNull(raw.pulsos ?? sensors.pulsos),
    alert_level: String(raw.alert_level ?? localStatus.alert_level ?? 'normal'),
    predicted_class:
      (raw.predicted_class as string | null | undefined) ??
      (prediction.predicted_class as string | null | undefined) ??
      null,
    predicted_label:
      (raw.predicted_label as string | null | undefined) ??
      (prediction.predicted_label as string | null | undefined) ??
      null,
    confidence: numOrNull(raw.confidence ?? raw.confidence_pct ?? prediction.confidence),
    health_score: numOrNull(raw.health_score ?? raw.health_score_pct ?? prediction.health_score),
    is_buffered: Boolean(raw.is_buffered ?? false),
  };
}

export function buildHistoryQueryString(
  filters: HistoryQueryFilters,
  includePagination = true
): string {
  const params = new URLSearchParams();
  params.set('motor_id', filters.motor_id || DEFAULT_MOTOR_ID);
  if (filters.start_date) params.set('start_date', filters.start_date);
  if (filters.end_date) params.set('end_date', filters.end_date);
  if (filters.variable) params.set('variable', filters.variable);
  if (filters.event_type) params.set('event_type', filters.event_type);
  if (includePagination) {
    params.set('page', String(filters.page));
    params.set('page_size', String(filters.page_size));
  }
  return params.toString();
}

export async function fetchHistory(filters: HistoryQueryFilters): Promise<HistoryResponse> {
  const qs = buildHistoryQueryString(filters, true);
  const raw = await requestJson<{
    items?: Record<string, unknown>[];
    total?: number;
    page?: number;
    page_size?: number;
    empty_message?: string | null;
  }>(`${API_BASE_URL}/api/v1/history?${qs}`);

  const items = Array.isArray(raw.items) ? raw.items.map(normalizeHistoryItem) : [];
  const total = typeof raw.total === 'number' ? raw.total : items.length;

  return {
    items,
    total,
    page: raw.page ?? filters.page,
    page_size: raw.page_size ?? filters.page_size,
    empty_message:
      items.length === 0
        ? raw.empty_message || 'Sin registros para los criterios seleccionados'
        : null,
  };
}

export function getHistoryCsvExportUrl(filters: HistoryQueryFilters): string {
  const qs = buildHistoryQueryString(filters, false);
  return `${API_BASE_URL}/api/v1/history/export.csv?${qs}`;
}

export async function downloadHistoryCsv(filters: HistoryQueryFilters): Promise<void> {
  const url = getHistoryCsvExportUrl(filters);
  const res = await fetch(url);
  if (!res.ok) {
    const detail = await parseErrorDetail(res);
    throw new ApiError(res.status, detail);
  }
  const blob = await res.blob();
  const blobUrl = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = blobUrl;
  const dateStamp = new Date().toISOString().slice(0, 10);
  a.download = `historial_${filters.motor_id || DEFAULT_MOTOR_ID}_${dateStamp}.csv`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(blobUrl);
}

export async function fetchHealthScoreHistory(
  motorId = DEFAULT_MOTOR_ID,
  days = 7
): Promise<HealthScoreHistoryResponse> {
  return requestJson<HealthScoreHistoryResponse>(
    `${API_BASE_URL}/api/v1/health-score/history?motor_id=${encodeURIComponent(motorId)}&days=${days}`
  );
}

export async function fetchNotifications(
  motorId = DEFAULT_MOTOR_ID,
  limit = 50
): Promise<NotificationRecord[]> {
  const raw = await requestJson<
    | NotificationRecord[]
    | { items?: NotificationRecord[]; notifications?: NotificationRecord[] }
  >(`${API_BASE_URL}/api/v1/notifications?motor_id=${encodeURIComponent(motorId)}&limit=${limit}`);

  if (Array.isArray(raw)) return raw;
  if (Array.isArray(raw?.items)) return raw.items;
  if (Array.isArray(raw?.notifications)) return raw.notifications;
  return [];
}

// ---------------------------------------------------------------------------
// Simulator / Digital Twin Client (Port 8002 with Backend Proxy Fallback)
// ---------------------------------------------------------------------------

async function simulatorGetStatus(): Promise<SimulatorStatus> {
  try {
    return await requestJson<SimulatorStatus>(`${SIMULATOR_BASE_URL}/status`);
  } catch {
    return await requestJson<SimulatorStatus>(`${API_BASE_URL}/api/v1/simulator/status`);
  }
}

async function simulatorPostControl<T = Record<string, unknown>>(
  actionPath: string,
  body: Record<string, unknown>
): Promise<T> {
  try {
    return await requestJson<T>(`${SIMULATOR_BASE_URL}/control/${actionPath}`, {
      method: 'POST',
      body: JSON.stringify(body),
    });
  } catch {
    try {
      return await requestJson<T>(`${API_BASE_URL}/api/v1/simulator/control/${actionPath}`, {
        method: 'POST',
        body: JSON.stringify(body),
      });
    } catch {
      return await requestJson<T>(`${API_BASE_URL}/api/v1/simulator/control`, {
        method: 'POST',
        body: JSON.stringify({ action: actionPath, ...body }),
      });
    }
  }
}

export const simulatorApi = {
  getStatus: simulatorGetStatus,
  setMode: (mode: FaultClassId) =>
    simulatorPostControl('mode', { mode }),
  setWifi: (connected: boolean) =>
    simulatorPostControl('wifi', { connected }),
  setPower: (powered: boolean) =>
    simulatorPostControl('power', { powered }),
  injectCorruptFrames: (count = 10) =>
    simulatorPostControl('inject-corrupt', { count }),
  simulateOfflineBurst: (params: {
    duration_minutes?: number;
    sample_every_sec?: number;
    mode?: FaultClassId;
    auto_flush?: boolean;
  }) =>
    simulatorPostControl('simulate-offline-burst', {
      duration_minutes: params.duration_minutes ?? 32,
      sample_every_sec: params.sample_every_sec ?? 1,
      mode: params.mode ?? 'sobrecalentamiento',
      auto_flush: params.auto_flush ?? true,
    }),
};
