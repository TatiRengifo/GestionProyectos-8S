import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ABNORMAL_TEMP_RISE_THRESHOLD_C_MIN,
  DEFAULT_MOTOR_ID,
  DEFAULT_THRESHOLDS,
  isSameMotorId,
  TELEMETRY_TTL_SECONDS,
} from '../constants/domain';
import {
  fetchBackendHealth,
  fetchHistory,
  fetchLiveSnapshot,
  fetchMotorEvents,
  fetchMqttStatus,
  WS_TELEMETRY_URL,
} from '../services/api';
import type {
  AlertLevel,
  BackendHealthStatus,
  LiveMotorSnapshot,
  LiveTrendPoint,
  MotorEventRecord,
  MotorOperationalState,
  MqttBrokerStatus,
  NotificationRecord,
  PredictionResult,
  RpmCorrelations,
  SensorStatusMap,
  TelemetryFrame,
  ThresholdsMap,
} from '../types/telemetry';

const MAX_TREND_POINTS = 80;

function formatTimeShort(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso.slice(11, 19);
  return d.toLocaleTimeString('es-CO', {
    hour12: false,
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

function finiteOrNull(val: unknown): number | null {
  if (val === null || val === undefined || val === '') return null;
  const n = Number(val);
  return Number.isFinite(n) ? n : null;
}

function frameToTrendPoint(
  frame: TelemetryFrame,
  prediction?: PredictionResult | null,
  tempRateFromSnap?: number | null
): LiveTrendPoint {
  const s = frame.sensors ?? ({} as TelemetryFrame['sensors']);
  const vibMms = finiteOrNull(s.vibration_mms);
  const vibG =
    finiteOrNull(s.vibration_g) ??
    (vibMms !== null ? Number((vibMms * 0.11).toFixed(4)) : null);

  return {
    timeLabel: formatTimeShort(frame.timestamp),
    timestamp: frame.timestamp,
    temperature_c: finiteOrNull(s.temperature_c),
    temperature_rate_c_per_min:
      finiteOrNull(s.temperature_rate_c_per_min) ?? finiteOrNull(tempRateFromSnap),
    vibration_mms: vibMms,
    vibration_g: vibG,
    vibration_std_g: finiteOrNull(s.vibration_std_g),
    vib_x_g: finiteOrNull(s.vib_x_g),
    vib_y_g: finiteOrNull(s.vib_y_g),
    vib_z_g: finiteOrNull(s.vib_z_g),
    vib_dynamic_x_g: finiteOrNull(s.vib_dynamic_x_g),
    vib_dynamic_y_g: finiteOrNull(s.vib_dynamic_y_g),
    vib_dynamic_z_g: finiteOrNull(s.vib_dynamic_z_g),
    // CRITICAL: Keep null when current sensor is not present on ESP32
    current_a: finiteOrNull(s.current_a),
    rpm: finiteOrNull(s.rpm),
    pulsos: finiteOrNull(s.pulsos ?? frame.pulsos),
    health_score:
      prediction?.status === 'ok' && typeof prediction?.health_score === 'number'
        ? prediction.health_score
        : undefined,
    alert_level: (frame.local_status?.alert_level as AlertLevel) ?? 'normal',
  };
}

function unwrapWsPayload(raw: Record<string, unknown>): Record<string, unknown> {
  if (raw.data && typeof raw.data === 'object' && !Array.isArray(raw.data)) {
    return raw.data as Record<string, unknown>;
  }
  if (raw.payload && typeof raw.payload === 'object' && !Array.isArray(raw.payload)) {
    return raw.payload as Record<string, unknown>;
  }
  if (raw.snapshot && typeof raw.snapshot === 'object' && !Array.isArray(raw.snapshot)) {
    return raw.snapshot as Record<string, unknown>;
  }
  return raw;
}

export interface MotorTelemetryState {
  motorId: string;
  wsConnected: boolean;
  backendReachable: boolean;
  backendHealth: BackendHealthStatus | null;
  mqttStatus: MqttBrokerStatus | null;
  sensorStatus: SensorStatusMap;
  realDataActive: boolean;
  isDisconnected: boolean;
  dataAvailable: boolean;
  motorState: MotorOperationalState;
  statusMessage: string;
  elapsedSecondsSinceFrame: number | null;
  temperatureRateCPerMin: number | null;
  abnormalTempRise: boolean;
  rpmCorrelations: RpmCorrelations;
  latestTelemetry: TelemetryFrame | null;
  latestPrediction: PredictionResult | null;
  activeThresholds: ThresholdsMap;
  thresholdsVersion: number;
  operatingHoursTotal: number;
  trendPoints: LiveTrendPoint[];
  motorEvents: MotorEventRecord[];
  latestAlertToast: NotificationRecord | null;
  dismissAlertToast: () => void;
  refreshSnapshot: () => Promise<void>;
  refreshEvents: () => Promise<void>;
}

export function useMotorTelemetry(motorId = DEFAULT_MOTOR_ID): MotorTelemetryState {
  const [wsConnected, setWsConnected] = useState(false);
  const [backendReachable, setBackendReachable] = useState(true);
  const [backendHealth, setBackendHealth] = useState<BackendHealthStatus | null>(null);
  const [mqttStatus, setMqttStatus] = useState<MqttBrokerStatus | null>(null);
  const [snapshot, setSnapshot] = useState<LiveMotorSnapshot | null>(null);
  const [activeThresholds, setActiveThresholds] = useState<ThresholdsMap>(DEFAULT_THRESHOLDS);
  const [thresholdsVersion, setThresholdsVersion] = useState<number>(1);
  const [trendPoints, setTrendPoints] = useState<LiveTrendPoint[]>([]);
  const [motorEvents, setMotorEvents] = useState<MotorEventRecord[]>([]);
  const [latestAlertToast, setLatestAlertToast] = useState<NotificationRecord | null>(null);
  const [nowMs, setNowMs] = useState<number>(() => Date.now());

  const lastFreshReceiptMsRef = useRef<number | null>(null);
  const lastSeenFrameKeyRef = useRef<string | null>(null);

  const appendTrendPoint = useCallback(
    (
      frame: TelemetryFrame,
      prediction?: PredictionResult | null,
      tempRate?: number | null
    ) => {
      const point = frameToTrendPoint(frame, prediction, tempRate);
      setTrendPoints((prev) => {
        if (prev.length > 0 && prev[prev.length - 1].timestamp === point.timestamp) {
          const copy = [...prev];
          copy[copy.length - 1] = point;
          return copy;
        }
        const next = [...prev, point];
        return next.length > MAX_TREND_POINTS
          ? next.slice(next.length - MAX_TREND_POINTS)
          : next;
      });
    },
    []
  );

  const prependEvent = useCallback((ev: MotorEventRecord) => {
    setMotorEvents((prev) => {
      if (prev.some((x) => x.id === ev.id)) return prev;
      return [ev, ...prev].slice(0, 100);
    });
  }, []);

  const applyIncomingSnapshot = useCallback(
    (incoming: Partial<LiveMotorSnapshot>) => {
      if (incoming.motor_id && !isSameMotorId(incoming.motor_id, motorId)) {
        // Ignore frames belonging to a completely different motor asset
        return;
      }

      const secSince =
        typeof incoming.seconds_since_last_frame === 'number'
          ? incoming.seconds_since_last_frame
          : null;

      const frame = incoming.latest_telemetry ?? null;
      const frameKey = frame
        ? `${frame.sequence_id ?? ''}_${frame.timestamp ?? ''}_${frame.sensors?.temperature_c ?? ''}_${frame.sensors?.vib_z_g ?? ''}_${frame.sensors?.rpm ?? ''}`
        : null;

      const backendSaysOnline =
        incoming.connection_status === 'online' &&
        incoming.motor_state !== 'sin_comunicacion' &&
        incoming.motor_state !== 'desconectado' &&
        incoming.data_available !== false &&
        (secSince === null || secSince <= TELEMETRY_TTL_SECONDS);

      if (backendSaysOnline && frame) {
        if (frameKey !== lastSeenFrameKeyRef.current) {
          lastSeenFrameKeyRef.current = frameKey;
          const offsetMs = secSince !== null && secSince >= 0 ? secSince * 1000 : 0;
          lastFreshReceiptMsRef.current = Date.now() - offsetMs;
          appendTrendPoint(
            frame,
            incoming.latest_prediction,
            incoming.temperature_rate_c_per_min
          );
        } else if (secSince !== null) {
          lastFreshReceiptMsRef.current = Date.now() - secSince * 1000;
        }
      } else if (
        incoming.connection_status === 'disconnected' ||
        incoming.motor_state === 'sin_comunicacion' ||
        incoming.motor_state === 'desconectado' ||
        incoming.data_available === false ||
        (secSince !== null && secSince > TELEMETRY_TTL_SECONDS)
      ) {
        lastFreshReceiptMsRef.current =
          Date.now() - (TELEMETRY_TTL_SECONDS + 1) * 1000;
      }

      if (incoming.active_thresholds) {
        setActiveThresholds((prev) => ({
          ...prev,
          ...incoming.active_thresholds,
        }));
      }
      if (typeof frame?.local_status?.thresholds_version === 'number') {
        setThresholdsVersion(frame.local_status.thresholds_version);
      }
      if (incoming.recent_event) {
        prependEvent(incoming.recent_event);
      }

      setSnapshot((prev) => ({
        motor_id: incoming.motor_id ?? prev?.motor_id ?? motorId,
        connection_status:
          incoming.connection_status ?? prev?.connection_status ?? 'disconnected',
        motor_state: incoming.motor_state ?? prev?.motor_state ?? 'sin_comunicacion',
        is_stopped:
          typeof incoming.is_stopped === 'boolean'
            ? incoming.is_stopped
            : prev?.is_stopped,
        real_data_active:
          typeof incoming.real_data_active === 'boolean'
            ? incoming.real_data_active
            : prev?.real_data_active,
        data_available:
          typeof incoming.data_available === 'boolean'
            ? incoming.data_available
            : prev?.data_available ?? false,
        seconds_since_last_frame:
          secSince !== null ? secSince : prev?.seconds_since_last_frame ?? null,
        status_message:
          incoming.status_message ??
          prev?.status_message ??
          'Pérdida de comunicación ESP32 — Estado del motor desconocido',
        sensor_status: incoming.sensor_status ?? prev?.sensor_status,
        rpm_correlations: incoming.rpm_correlations ?? prev?.rpm_correlations,
        temperature_rate_c_per_min:
          incoming.temperature_rate_c_per_min !== undefined
            ? incoming.temperature_rate_c_per_min
            : prev?.temperature_rate_c_per_min ?? null,
        abnormal_temp_rise:
          typeof incoming.abnormal_temp_rise === 'boolean'
            ? incoming.abnormal_temp_rise
            : prev?.abnormal_temp_rise,
        latest_telemetry:
          incoming.latest_telemetry !== undefined
            ? incoming.latest_telemetry
            : prev?.latest_telemetry ?? null,
        latest_prediction:
          incoming.latest_prediction !== undefined
            ? incoming.latest_prediction
            : prev?.latest_prediction ?? null,
        active_thresholds: incoming.active_thresholds ?? prev?.active_thresholds,
        operating_hours_total:
          typeof incoming.operating_hours_total === 'number'
            ? incoming.operating_hours_total
            : prev?.operating_hours_total ?? 0,
        recent_alert: incoming.recent_alert ?? prev?.recent_alert ?? null,
        recent_event: incoming.recent_event ?? prev?.recent_event ?? null,
      }));
    },
    [appendTrendPoint, motorId, prependEvent]
  );

  const refreshEvents = useCallback(async () => {
    try {
      const evs = await fetchMotorEvents(motorId, 80);
      setMotorEvents(evs);
    } catch {
      // Optional endpoint fallback if backend is restarting
    }
  }, [motorId]);

  const refreshSnapshot = useCallback(async () => {
    try {
      const [live, health, mqtt] = await Promise.all([
        fetchLiveSnapshot(motorId),
        fetchBackendHealth().catch(() => null),
        fetchMqttStatus().catch(() => null),
      ]);
      setBackendReachable(true);
      if (health) setBackendHealth(health);
      if (mqtt) setMqttStatus(mqtt);
      applyIncomingSnapshot(live);
    } catch {
      setBackendReachable(false);
    }
  }, [applyIncomingSnapshot, motorId]);

  // Initial load: live snapshot + events + recent history seed for charts
  useEffect(() => {
    let cancelled = false;
    refreshSnapshot();
    refreshEvents();

    fetchHistory({
      motor_id: motorId,
      variable: 'all',
      event_type: 'all',
      page: 1,
      page_size: 40,
    })
      .then((res) => {
        if (cancelled || res.items.length === 0) return;
        const chronological = [...res.items].sort(
          (a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime()
        );
        const seeded: LiveTrendPoint[] = chronological.map((it) => ({
          timeLabel: formatTimeShort(it.timestamp),
          timestamp: it.timestamp,
          temperature_c: it.temperature_c,
          vibration_mms: it.vibration_mms,
          vibration_g: it.vibration_g,
          vibration_std_g: it.vibration_std_g,
          vib_x_g: it.vib_x_g,
          vib_y_g: it.vib_y_g,
          vib_z_g: it.vib_z_g,
          current_a: it.current_a,
          rpm: it.rpm,
          pulsos: it.pulsos,
          health_score: it.health_score ?? undefined,
          alert_level: (it.alert_level as AlertLevel) || 'normal',
        }));
        setTrendPoints((prev) => (prev.length >= 5 ? prev : seeded));
      })
      .catch(() => {
        // Ignore initial history error while backend boots
      });

    return () => {
      cancelled = true;
    };
  }, [motorId, refreshEvents, refreshSnapshot]);

  // WebSocket real-time connection with automatic reconnect (no page reload needed)
  useEffect(() => {
    let ws: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let disposed = false;

    const connect = () => {
      if (disposed) return;
      try {
        ws = new WebSocket(WS_TELEMETRY_URL);
      } catch {
        setWsConnected(false);
        reconnectTimer = window.setTimeout(connect, 2500);
        return;
      }

      ws.onopen = () => {
        if (disposed) return;
        setWsConnected(true);
        setBackendReachable(true);
      };

      ws.onmessage = (event) => {
        if (disposed) return;
        try {
          const raw = JSON.parse(event.data) as Record<string, unknown>;
          const msgType = String(raw.type ?? 'telemetry_update');
          const body = unwrapWsPayload(raw);

          if (
            msgType === 'telemetry_update' ||
            msgType === 'initial_snapshot' ||
            msgType === 'snapshot'
          ) {
            applyIncomingSnapshot(body as Partial<LiveMotorSnapshot>);
          } else if (msgType === 'node_status') {
            applyIncomingSnapshot({
              motor_id: String(body.motor_id ?? motorId),
              connection_status:
                (body.connection_status as 'online' | 'disconnected') ??
                'disconnected',
              motor_state:
                (body.motor_state as MotorOperationalState) ?? 'sin_comunicacion',
              data_available: Boolean(body.data_available ?? false),
              seconds_since_last_frame:
                typeof body.seconds_since_last_frame === 'number'
                  ? body.seconds_since_last_frame
                  : null,
              status_message: String(
                body.status_message ??
                  'Pérdida de comunicación ESP32 — Estado del motor desconocido'
              ),
              sensor_status: body.sensor_status as
                | Partial<SensorStatusMap>
                | undefined,
            });
            refreshEvents();
          } else if (msgType === 'thresholds_updated') {
            const th = (body.thresholds ?? body.active_thresholds) as
              | ThresholdsMap
              | undefined;
            if (th) setActiveThresholds((prev) => ({ ...prev, ...th }));
            if (typeof body.version === 'number') setThresholdsVersion(body.version);
          } else if (msgType === 'event_created' || msgType === 'motor_event') {
            const evObj = (body.event ?? body) as Record<string, unknown>;
            if (evObj) {
              prependEvent({
                id:
                  (evObj.id as string | number | undefined) ??
                  `${Date.now()}-${Math.random()}`,
                motor_id: String(evObj.motor_id ?? motorId),
                event_type: String(evObj.event_type ?? evObj.type ?? 'evento'),
                severity: String(evObj.severity ?? 'warning'),
                title: String(
                  evObj.title ?? evObj.summary ?? evObj.event_type ?? 'Evento Motor'
                ),
                description: String(
                  evObj.description ?? evObj.message ?? evObj.title ?? ''
                ),
                sensor: (evObj.sensor as string | null | undefined) ?? null,
                measured_value:
                  (evObj.measured_value as number | string | null | undefined) ?? null,
                unit: (evObj.unit as string | null | undefined) ?? null,
                timestamp: String(
                  evObj.timestamp ??
                    evObj.timestamp_iso ??
                    evObj.created_at ??
                    new Date().toISOString()
                ),
              });
            }
          } else if (msgType === 'alert_created') {
            const alertObj = (body.alert ??
              body.notification ??
              body) as unknown as NotificationRecord;
            if (alertObj && alertObj.status !== 'suppressed_cooldown') {
              setLatestAlertToast(alertObj);
            }
            refreshEvents();
          }
        } catch {
          // Ignore malformed WS payload
        }
      };

      ws.onerror = () => {
        ws?.close();
      };

      ws.onclose = () => {
        if (disposed) return;
        setWsConnected(false);
        reconnectTimer = window.setTimeout(connect, 2000);
      };
    };

    connect();

    return () => {
      disposed = true;
      if (reconnectTimer !== null) window.clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, [applyIncomingSnapshot, motorId, prependEvent, refreshEvents]);

  // Client-side 1 s Watchdog Timer enforcing strict 5.0 s Telemetry TTL
  useEffect(() => {
    const id = window.setInterval(() => {
      setNowMs(Date.now());
    }, 1000);
    return () => window.clearInterval(id);
  }, []);

  // Periodic HTTP sync for MQTT broker stats, events, and fallback telemetry
  useEffect(() => {
    const intervalMs = wsConnected ? 4000 : 2000;
    const id = window.setInterval(() => {
      refreshSnapshot();
      refreshEvents();
    }, intervalMs);
    return () => window.clearInterval(id);
  }, [wsConnected, refreshEvents, refreshSnapshot]);

  const elapsedSecondsSinceFrame = useMemo(() => {
    if (lastFreshReceiptMsRef.current !== null) {
      return Math.max(0, (nowMs - lastFreshReceiptMsRef.current) / 1000);
    }
    if (typeof snapshot?.seconds_since_last_frame === 'number') {
      return snapshot.seconds_since_last_frame;
    }
    return null;
  }, [nowMs, snapshot?.seconds_since_last_frame]);

  const watchdogExpired =
    elapsedSecondsSinceFrame === null ||
    elapsedSecondsSinceFrame > TELEMETRY_TTL_SECONDS;

  const isDisconnected =
    !backendReachable ||
    snapshot === null ||
    snapshot.connection_status === 'disconnected' ||
    snapshot.motor_state === 'sin_comunicacion' ||
    snapshot.motor_state === 'desconectado' ||
    !snapshot.data_available ||
    watchdogExpired;

  const dataAvailable = !isDisconnected && snapshot?.latest_telemetry !== null;

  // CRITICAL Section 6 distinction:
  // - Communication lost -> 'sin_comunicacion' (motor physical state is UNKNOWN, NEVER assumed off!)
  // - ESP32 online & rpm === 0 -> 'detenido' (Motor Detenido 0 RPM · ESP32 en línea)
  // - ESP32 online & rpm > 0 -> 'encendido' (Motor en Operación · ESP32 en línea)
  const motorState: MotorOperationalState = useMemo(() => {
    if (isDisconnected) return 'sin_comunicacion';
    if (
      snapshot?.motor_state === 'detenido' ||
      snapshot?.motor_state === 'apagado' ||
      snapshot?.is_stopped === true
    ) {
      return 'detenido';
    }
    const rpmVal = snapshot?.latest_telemetry?.sensors?.rpm;
    if (typeof rpmVal === 'number' && rpmVal === 0) {
      return 'detenido';
    }
    return 'encendido';
  }, [isDisconnected, snapshot]);

  const statusMessage = useMemo(() => {
    if (isDisconnected) {
      return 'Pérdida de comunicación ESP32 — Estado del motor desconocido';
    }
    if (motorState === 'detenido') {
      return 'Motor Detenido (0 RPM confirmados por sensor Hall · ESP32 en línea)';
    }
    return (
      snapshot?.status_message ||
      'Motor en Operación — Telemetría MQTT ESP32 en tiempo real'
    );
  }, [isDisconnected, motorState, snapshot?.status_message]);

  // Individual 3-sensor MQTT freshness badges (DS18B20, ADXL345, HALL)
  const sensorStatus: SensorStatusMap = useMemo(() => {
    const rawMap = (snapshot?.sensor_status ?? {}) as Record<
      string,
      SensorStatusMap['temperatura'] | undefined
    >;
    const sensors = snapshot?.latest_telemetry?.sensors;

    const resolveOne = (
      rawEntry: SensorStatusMap['temperatura'] | undefined,
      defaultName: string,
      hasValue: boolean
    ): SensorStatusMap['temperatura'] => {
      if (rawEntry) {
        return {
          ...rawEntry,
          sensor_name: rawEntry.sensor_name || defaultName,
          status:
            isDisconnected && rawEntry.status === 'online'
              ? 'stale'
              : rawEntry.status,
        };
      }
      if (!hasValue) {
        return { status: 'missing', sensor_name: defaultName, age_seconds: null };
      }
      return {
        status: isDisconnected ? 'stale' : 'online',
        sensor_name: defaultName,
        age_seconds: elapsedSecondsSinceFrame,
      };
    };

    return {
      temperatura: resolveOne(
        rawMap.temperatura ?? rawMap.temperature,
        'DS18B20',
        typeof sensors?.temperature_c === 'number'
      ),
      vibracion: resolveOne(
        rawMap.vibracion ?? rawMap.vibration,
        'ADXL345',
        typeof sensors?.vibration_mms === 'number' ||
          typeof sensors?.vib_z_g === 'number' ||
          typeof sensors?.vibration_g === 'number'
      ),
      rpm: resolveOne(
        rawMap.rpm,
        'HALL',
        typeof sensors?.rpm === 'number'
      ),
    };
  }, [elapsedSecondsSinceFrame, isDisconnected, snapshot]);

  // Thermal rate of change (°C/min): use backend value or derive from live trend window
  const temperatureRateCPerMin = useMemo(() => {
    const fromBackend =
      finiteOrNull(snapshot?.temperature_rate_c_per_min) ??
      finiteOrNull(snapshot?.latest_telemetry?.sensors?.temperature_rate_c_per_min);
    if (fromBackend !== null) return fromBackend;

    const validPts = trendPoints.filter((p) => typeof p.temperature_c === 'number');
    if (validPts.length < 2) return null;
    const last = validPts[validPts.length - 1];
    const refIdx = Math.max(0, validPts.length - 12);
    const first = validPts[refIdx];
    const dtMin =
      (new Date(last.timestamp).getTime() - new Date(first.timestamp).getTime()) /
      60000;
    if (dtMin <= 0.01) return null;
    return Number(
      (((last.temperature_c as number) - (first.temperature_c as number)) / dtMin).toFixed(
        2
      )
    );
  }, [snapshot, trendPoints]);

  const abnormalTempRise = Boolean(
    snapshot?.abnormal_temp_rise ||
      snapshot?.latest_telemetry?.sensors?.abnormal_temp_rise ||
      (temperatureRateCPerMin !== null &&
        temperatureRateCPerMin >= ABNORMAL_TEMP_RISE_THRESHOLD_C_MIN)
  );

  // Cross-variable relations (RPM vs Temp & Vibration)
  const rpmCorrelations: RpmCorrelations = useMemo(() => {
    const rawCorr = snapshot?.rpm_correlations;
    const s = snapshot?.latest_telemetry?.sensors;
    const rpm = s?.rpm ?? null;
    const temp = s?.temperature_c ?? null;
    const vib = s?.vibration_mms ?? null;

    const computedTempPer1k =
      rpm !== null && rpm > 0 && temp !== null
        ? Number(((temp / rpm) * 1000).toFixed(2))
        : null;
    const computedVibPer1k =
      rpm !== null && rpm > 0 && vib !== null
        ? Number(((vib / rpm) * 1000).toFixed(3))
        : null;
    const heatingStopped =
      Boolean(rawCorr?.heating_while_stopped) ||
      (rpm === 0 &&
        ((temp !== null && temp >= activeThresholds.temperature_c.warning) ||
          abnormalTempRise));

    return {
      temp_per_1000_rpm:
        finiteOrNull(rawCorr?.temp_per_1000_rpm) ?? computedTempPer1k,
      vib_mms_per_1000_rpm:
        finiteOrNull(rawCorr?.vib_mms_per_1000_rpm) ?? computedVibPer1k,
      heating_while_stopped: heatingStopped,
      rpm_min_operating: rawCorr?.rpm_min_operating ?? 300,
      rpm_deviation: rawCorr?.rpm_deviation,
    };
  }, [abnormalTempRise, activeThresholds.temperature_c.warning, snapshot]);

  const realDataActive = Boolean(
    snapshot?.real_data_active ??
      mqttStatus?.real_data_active ??
      backendHealth?.real_data_active ??
      snapshot?.latest_telemetry?.source === 'mqtt_real'
  );

  const dismissAlertToast = useCallback(() => setLatestAlertToast(null), []);

  return {
    motorId: snapshot?.motor_id || motorId,
    wsConnected,
    backendReachable,
    backendHealth,
    mqttStatus,
    sensorStatus,
    realDataActive,
    isDisconnected,
    dataAvailable,
    motorState,
    statusMessage,
    elapsedSecondsSinceFrame,
    temperatureRateCPerMin,
    abnormalTempRise,
    rpmCorrelations,
    latestTelemetry: snapshot?.latest_telemetry ?? null,
    latestPrediction: snapshot?.latest_prediction ?? null,
    activeThresholds,
    thresholdsVersion,
    operatingHoursTotal: snapshot?.operating_hours_total ?? 0,
    trendPoints,
    motorEvents,
    latestAlertToast,
    dismissAlertToast,
    refreshSnapshot,
    refreshEvents,
  };
}
