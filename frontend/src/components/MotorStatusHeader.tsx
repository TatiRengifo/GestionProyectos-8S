import React from 'react';
import {
  Activity,
  AlertTriangle,
  Clock,
  Cpu,
  Gauge,
  OctagonPause,
  Radio,
  Server,
  ShieldAlert,
  Thermometer,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { TELEMETRY_TTL_SECONDS } from '../constants/domain';
import type {
  BackendHealthStatus,
  IndividualSensorStatus,
  MotorOperationalState,
  MqttBrokerStatus,
  SensorStatusMap,
  TelemetryFrame,
} from '../types/telemetry';
import { formatNumber, formatTimeOnly } from '../utils/formatters';

interface MotorStatusHeaderProps {
  motorId: string;
  motorState: MotorOperationalState;
  isDisconnected: boolean;
  statusMessage: string;
  elapsedSecondsSinceFrame: number | null;
  wsConnected: boolean;
  backendReachable: boolean;
  backendHealth: BackendHealthStatus | null;
  mqttStatus: MqttBrokerStatus | null;
  sensorStatus: SensorStatusMap;
  realDataActive: boolean;
  latestTelemetry: TelemetryFrame | null;
  thresholdsVersion: number;
  operatingHoursTotal: number;
  onOpenTestbench: () => void;
}

function renderSensorPill(
  label: string,
  info: IndividualSensorStatus,
  icon: React.ReactNode
) {
  const styles =
    info.status === 'online'
      ? {
          box: 'bg-emerald-950/50 border-emerald-500/40 text-emerald-200',
          dot: 'bg-emerald-400',
          stateLabel: 'En línea',
        }
      : info.status === 'stale'
      ? {
          box: 'bg-amber-950/50 border-amber-500/40 text-amber-200',
          dot: 'bg-amber-400',
          stateLabel: 'Obsoleto',
        }
      : {
          box: 'bg-slate-900 border-slate-700 text-slate-400',
          dot: 'bg-slate-500',
          stateLabel: 'Sin señal',
        };

  return (
    <div
      key={label}
      className={`inline-flex items-center gap-2 px-2.5 py-1.5 rounded-lg border text-xs transition-colors ${styles.box}`}
      title={`Sensor ${info.sensor_name}: ${styles.stateLabel}${
        typeof info.age_seconds === 'number'
          ? ` (hace ${info.age_seconds.toFixed(1)} s)`
          : ''
      }`}
    >
      <span className={`w-2 h-2 rounded-full ${styles.dot}`} />
      {icon}
      <span className="font-semibold">{label}</span>
      <span className="text-[11px] opacity-85 font-mono">· {styles.stateLabel}</span>
    </div>
  );
}

export const MotorStatusHeader: React.FC<MotorStatusHeaderProps> = ({
  motorId,
  motorState,
  isDisconnected,
  statusMessage,
  elapsedSecondsSinceFrame,
  wsConnected,
  backendReachable,
  backendHealth,
  mqttStatus,
  sensorStatus,
  realDataActive,
  latestTelemetry,
  thresholdsVersion,
  operatingHoursTotal,
  onOpenTestbench,
}) => {
  // CRITICAL Section 6 distinction:
  // Never display "Motor Apagado" when ESP32 communication is lost!
  const operationalBadge = (() => {
    if (
      isDisconnected ||
      motorState === 'sin_comunicacion' ||
      motorState === 'desconectado'
    ) {
      return {
        text: 'Pérdida de comunicación ESP32 — Estado del motor desconocido',
        classes:
          'bg-rose-500/20 text-rose-200 border-rose-500/60 shadow-[0_0_20px_rgba(244,63,94,0.25)]',
        dot: 'bg-rose-400 animate-ping',
        dotSolid: 'bg-rose-500',
        icon: <WifiOff className="w-4 h-4 text-rose-300 shrink-0" />,
      };
    }
    if (motorState === 'detenido' || motorState === 'apagado') {
      return {
        text: 'Motor Detenido (0 RPM · ESP32 en línea)',
        classes:
          'bg-amber-500/20 text-amber-100 border-amber-400/60 shadow-[0_0_16px_rgba(245,158,11,0.18)]',
        dot: 'bg-amber-400',
        dotSolid: 'bg-amber-400',
        icon: <OctagonPause className="w-4 h-4 text-amber-300 shrink-0" />,
      };
    }
    return {
      text: 'Motor en Operación (ESP32 en línea)',
      classes:
        'bg-emerald-500/20 text-emerald-200 border-emerald-500/50 shadow-[0_0_18px_rgba(16,185,129,0.2)]',
      dot: 'bg-emerald-400 animate-ping',
      dotSolid: 'bg-emerald-400',
      icon: <Activity className="w-4 h-4 text-emerald-300 shrink-0" />,
    };
  })();

  const mqttConnected = Boolean(
    mqttStatus?.connected ?? backendHealth?.mqtt_connected ?? false
  );
  const brokerLabel = mqttStatus
    ? `${mqttStatus.broker_host}:${mqttStatus.broker_port}`
    : 'Mosquitto:1883';

  const invalidCount =
    mqttStatus?.invalid_json_count ?? backendHealth?.rejected_corrupt_frames ?? 0;
  const dedupCount = mqttStatus?.duplicates_ignored ?? 0;

  return (
    <header className="rounded-2xl border border-slate-800 bg-slate-900/90 backdrop-blur-md p-4 sm:p-5 shadow-xl space-y-3.5">
      <div className="flex flex-col xl:flex-row xl:items-center xl:justify-between gap-4">
        {/* Left: Asset Identification & Strict Operational Badge */}
        <div className="flex flex-col sm:flex-row sm:items-center gap-3.5 flex-wrap">
          <div className="flex items-center gap-3.5">
            <div
              className={`w-12 h-12 rounded-xl flex items-center justify-center border shrink-0 ${
                isDisconnected
                  ? 'bg-rose-950/60 border-rose-500/50 text-rose-300'
                  : motorState === 'detenido'
                  ? 'bg-amber-950/50 border-amber-500/40 text-amber-300'
                  : 'bg-emerald-950/50 border-emerald-500/40 text-emerald-300'
              }`}
            >
              <Cpu className="w-6 h-6" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-mono uppercase tracking-wider px-2 py-0.5 rounded bg-slate-800 text-sky-300 border border-slate-700">
                  Activo: {motorId}
                </span>
                <span className="text-xs text-slate-400">
                  Nodo WeMos D1 R32 (ESP32) · SCADA MQTT Industrial
                </span>
                {realDataActive && (
                  <span className="text-[11px] font-semibold px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/40">
                    Flujo Real MQTT Activo
                  </span>
                )}
              </div>
              <h1 className="text-lg sm:text-xl font-bold text-slate-100 tracking-tight mt-0.5">
                Supervisión Predictiva e Instrumentación Triaxial / Térmica / Hall
              </h1>
            </div>
          </div>

          {/* Primary Operational Status Badge */}
          <div
            data-testid="motor-operational-badge"
            className={`inline-flex items-center gap-2.5 px-3.5 py-2 rounded-xl border font-semibold text-xs sm:text-sm transition-all ${operationalBadge.classes}`}
          >
            <span className="relative flex h-2.5 w-2.5 shrink-0">
              <span
                className={`absolute inline-flex h-full w-full rounded-full opacity-75 ${operationalBadge.dot}`}
              />
              <span
                className={`relative inline-flex rounded-full h-2.5 w-2.5 ${operationalBadge.dotSolid}`}
              />
            </span>
            {operationalBadge.icon}
            <span>{operationalBadge.text}</span>
          </div>
        </div>

        {/* Right: MQTT Broker, WebSocket, Watchdog TTL & Testbench */}
        <div className="flex flex-wrap items-center gap-2 text-xs">
          {/* Mosquitto MQTT Broker status */}
          <div
            data-testid="mqtt-broker-badge"
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg border font-mono ${
              mqttConnected
                ? 'bg-emerald-950/45 border-emerald-500/35 text-emerald-200'
                : 'bg-amber-950/45 border-amber-500/35 text-amber-200'
            }`}
            title={`Broker MQTT (${brokerLabel}) · Tópicos motores/motor_01/{temperatura,vibracion,rpm}`}
          >
            <Server className="w-3.5 h-3.5 text-sky-400" />
            <span>
              MQTT {brokerLabel}: {mqttConnected ? 'Conectado' : 'Desconectado'}
            </span>
            {mqttStatus && mqttStatus.total_messages > 0 && (
              <span className="text-slate-400">({mqttStatus.total_messages} msg)</span>
            )}
          </div>

          {/* Watchdog 5s TTL pill */}
          <div
            title="Temporizador de vigencia de comunicación ESP32 (timeout 5,0 s)"
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg border font-mono ${
              isDisconnected
                ? 'bg-rose-950/60 border-rose-500/50 text-rose-200'
                : 'bg-slate-800/90 border-slate-700 text-slate-200'
            }`}
          >
            <Clock className="w-3.5 h-3.5 text-sky-400" />
            <span>
              {elapsedSecondsSinceFrame !== null
                ? `Edad: ${formatNumber(elapsedSecondsSinceFrame, 1)} s / ${formatNumber(
                    TELEMETRY_TTL_SECONDS,
                    0
                  )} s`
                : 'Sin mensajes ESP32'}
            </span>
          </div>

          {/* WebSocket link badge */}
          <div
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg border ${
              wsConnected
                ? 'bg-emerald-950/40 border-emerald-500/30 text-emerald-300'
                : backendReachable
                ? 'bg-amber-950/40 border-amber-500/30 text-amber-300'
                : 'bg-rose-950/40 border-rose-500/40 text-rose-300'
            }`}
          >
            {wsConnected ? (
              <Radio className="w-3.5 h-3.5 animate-pulse" />
            ) : (
              <Wifi className="w-3.5 h-3.5" />
            )}
            <span>
              {wsConnected
                ? 'WS En Vivo'
                : backendReachable
                ? 'HTTP Activo'
                : 'Backend Offline'}
            </span>
          </div>

          {/* Testbench / MQTT Tools Trigger */}
          <button
            type="button"
            onClick={onOpenTestbench}
            className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-lg bg-sky-500/15 hover:bg-sky-500/25 text-sky-200 border border-sky-400/40 font-semibold transition-colors cursor-pointer"
          >
            <ShieldAlert className="w-4 h-4 text-sky-300" />
            <span>Banco de Pruebas</span>
          </button>
        </div>
      </div>

      {/* Individual Hardware Sensor Badges Bar (DS18B20 · ADXL345 · HALL) */}
      <div className="pt-2.5 border-t border-slate-800/80 flex flex-col lg:flex-row lg:items-center justify-between gap-2.5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[11px] uppercase tracking-wider font-semibold text-slate-400 mr-1">
            Sensores ESP32 (`motores/motor_01/#`):
          </span>
          {renderSensorPill(
            'DS18B20 · Temp',
            sensorStatus.temperatura,
            <Thermometer className="w-3.5 h-3.5 text-orange-300" />
          )}
          {renderSensorPill(
            'ADXL345 · Vib XYZ',
            sensorStatus.vibracion,
            <Activity className="w-3.5 h-3.5 text-sky-300" />
          )}
          {renderSensorPill(
            'HALL · RPM',
            sensorStatus.rpm,
            <Gauge className="w-3.5 h-3.5 text-emerald-300" />
          )}
        </div>

        <div className="flex flex-wrap items-center gap-3 text-xs font-mono text-slate-400">
          <span>
            Horas op.: <strong className="text-slate-200">{formatNumber(operatingHoursTotal, 1)} h</strong>
          </span>
          <span className="text-slate-700">|</span>
          <span>
            Umbrales: <strong className="text-sky-300">v{thresholdsVersion}</strong>
          </span>
          {dedupCount > 0 && (
            <>
              <span className="text-slate-700">|</span>
              <span className="text-slate-300">Duplicados filtrados: {dedupCount}</span>
            </>
          )}
          {invalidCount > 0 && (
            <>
              <span className="text-slate-700">|</span>
              <span className="text-amber-300">JSON inválidos rechazados: {invalidCount}</span>
            </>
          )}
        </div>
      </div>

      {/* Communication Loss Alert Banner (NEVER confuses comm loss with stopped motor!) */}
      {isDisconnected ? (
        <div
          role="alert"
          className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-xl bg-rose-950/70 border border-rose-500/50 px-4 py-2.5 text-xs sm:text-sm text-rose-100"
        >
          <div className="flex items-center gap-2.5">
            <AlertTriangle className="w-5 h-5 text-rose-400 shrink-0 animate-bounce" />
            <div>
              <strong className="font-bold">
                Pérdida de comunicación con ESP32 — Estado físico del motor desconocido:
              </strong>{' '}
              No se han recibido mensajes MQTT vigentes en los últimos {TELEMETRY_TTL_SECONDS} s para{' '}
              <code className="font-mono text-rose-200">{motorId}</code>. El sistema NO asume que el
              motor esté detenido y marca las lecturas como no vigentes.
            </div>
          </div>
          {latestTelemetry?.timestamp && (
            <span className="text-xs font-mono text-rose-300 shrink-0">
              Último paquete: {formatTimeOnly(latestTelemetry.timestamp)}
            </span>
          )}
        </div>
      ) : (
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
          <div className="flex items-center gap-2">
            <span
              className={`font-medium ${
                motorState === 'detenido' ? 'text-amber-300' : 'text-emerald-400'
              }`}
            >
              {statusMessage}
            </span>
            {Boolean(latestTelemetry?.is_buffered) && (
              <span className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/40 font-medium">
                Trama resincronizada desde búfer
              </span>
            )}
          </div>
          <div className="flex items-center gap-4 font-mono text-slate-400">
            {latestTelemetry?.sequence_id !== undefined && (
              <span>Secuencia #{latestTelemetry.sequence_id}</span>
            )}
            {latestTelemetry?.timestamp && (
              <span>Última actualización: {formatTimeOnly(latestTelemetry.timestamp)}</span>
            )}
          </div>
        </div>
      )}
    </header>
  );
};
