import React from 'react';
import { Area, AreaChart, ResponsiveContainer } from 'recharts';
import {
  Activity,
  Flame,
  Gauge,
  MinusCircle,
  OctagonPause,
  Radio,
  Thermometer,
  WifiOff,
  Zap,
} from 'lucide-react';
import {
  DEFAULT_RPM_MIN_OPERATING,
  evaluateVariableSeverity,
  PHYSICAL_VARIABLES,
} from '../constants/domain';
import type {
  LiveTrendPoint,
  RpmCorrelations,
  SensorReadings,
  ThresholdsMap,
  VariableKey,
} from '../types/telemetry';
import { formatNumber } from '../utils/formatters';

interface SensorVariableCardProps {
  variableKey: VariableKey;
  sensors: SensorReadings | undefined | null;
  framePulsos?: number | null;
  dataAvailable: boolean;
  thresholds: ThresholdsMap;
  trendPoints: LiveTrendPoint[];
  temperatureRateCPerMin?: number | null;
  abnormalTempRise?: boolean;
  rpmCorrelations?: RpmCorrelations;
}

export const SensorVariableCard: React.FC<SensorVariableCardProps> = ({
  variableKey,
  sensors,
  framePulsos,
  dataAvailable,
  thresholds,
  trendPoints,
  temperatureRateCPerMin,
  abnormalTempRise,
  rpmCorrelations,
}) => {
  const meta = PHYSICAL_VARIABLES[variableKey];
  const pair = thresholds[variableKey] ?? {
    warning: meta.defaultWarning,
    critical: meta.defaultCritical,
  };

  const rawCandidate = dataAvailable && sensors ? sensors[variableKey] : null;
  const rawValue =
    typeof rawCandidate === 'number' && Number.isFinite(rawCandidate)
      ? rawCandidate
      : null;

  // In 3-sensor real ESP32 MQTT mode, current_a is intentionally null (not instrumented)
  const isNotInstrumented =
    variableKey === 'current_a' && dataAvailable && rawValue === null;

  const isMotorStoppedRpm =
    variableKey === 'rpm' && dataAvailable && rawValue === 0;

  const isRpmLowDeviation =
    variableKey === 'rpm' &&
    dataAvailable &&
    rawValue !== null &&
    rawValue > 0 &&
    (rawValue < (rpmCorrelations?.rpm_min_operating ?? DEFAULT_RPM_MIN_OPERATING) ||
      Boolean(rpmCorrelations?.rpm_deviation));

  const baseSeverity =
    dataAvailable && rawValue !== null
      ? evaluateVariableSeverity(
          variableKey,
          rawValue,
          thresholds,
          sensors?.current_a
        )
      : 'normal';

  const severity =
    variableKey === 'temperature_c' &&
    dataAvailable &&
    (abnormalTempRise || rpmCorrelations?.heating_while_stopped) &&
    baseSeverity === 'normal'
      ? 'warning'
      : baseSeverity;

  const icon = (() => {
    switch (variableKey) {
      case 'temperature_c':
        return <Thermometer className="w-5 h-5" />;
      case 'vibration_mms':
        return <Activity className="w-5 h-5" />;
      case 'current_a':
        return <Zap className="w-5 h-5" />;
      case 'rpm':
        return <Gauge className="w-5 h-5" />;
    }
  })();

  const severityStyles = isNotInstrumented
    ? {
        border: 'border-slate-800/80 bg-slate-900/60',
        badge: 'bg-slate-800 text-slate-300 border-slate-700',
        badgeLabel: 'No instrumentado',
        stroke: '#64748b',
      }
    : !dataAvailable
    ? {
        border: 'border-slate-800 opacity-90',
        badge: 'bg-slate-800 text-rose-300 border-rose-500/40',
        badgeLabel: 'Sin comunicación',
        stroke: '#64748b',
      }
    : rawValue === null
    ? {
        border: 'border-slate-800',
        badge: 'bg-slate-800 text-amber-200 border-amber-500/40',
        badgeLabel: 'Esperando MQTT',
        stroke: '#64748b',
      }
    : isMotorStoppedRpm
    ? {
        border: 'border-amber-500/50',
        badge: 'bg-amber-500/20 text-amber-100 border-amber-400/50',
        badgeLabel: 'Motor Detenido (0 RPM)',
        stroke: '#f59e0b',
      }
    : severity === 'critical'
    ? {
        border: 'border-rose-500/60 shadow-[0_0_20px_rgba(244,63,94,0.16)]',
        badge: 'bg-rose-500/20 text-rose-200 border-rose-500/50',
        badgeLabel: 'Crítico',
        stroke: '#f43f5e',
      }
    : severity === 'warning' || isRpmLowDeviation
    ? {
        border: 'border-amber-500/60 shadow-[0_0_16px_rgba(245,158,11,0.14)]',
        badge: 'bg-amber-500/20 text-amber-200 border-amber-500/50',
        badgeLabel: isRpmLowDeviation ? 'Desviación RPM' : 'Advertencia',
        stroke: '#f59e0b',
      }
    : {
        border: 'border-slate-800 hover:border-slate-700',
        badge: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
        badgeLabel: 'Normal',
        stroke: meta.chartColor,
      };

  const progressPct =
    rawValue !== null
      ? Math.min(
          100,
          Math.max(
            0,
            ((rawValue - meta.minAllowed) / (meta.maxAllowed - meta.minAllowed)) *
              100
          )
        )
      : 0;

  const warningPct = Math.min(
    100,
    Math.max(
      0,
      ((pair.warning - meta.minAllowed) / (meta.maxAllowed - meta.minAllowed)) * 100
    )
  );
  const criticalPct = Math.min(
    100,
    Math.max(
      0,
      ((pair.critical - meta.minAllowed) / (meta.maxAllowed - meta.minAllowed)) * 100
    )
  );

  // Vibration dynamic & triaxial fields
  const vibDynamicG =
    variableKey === 'vibration_mms' && dataAvailable && sensors
      ? typeof sensors.vibration_g === 'number'
        ? sensors.vibration_g
        : rawValue !== null
        ? Number((rawValue * 0.11).toFixed(3))
        : null
      : null;

  const vibStdG =
    variableKey === 'vibration_mms' && dataAvailable && sensors
      ? typeof sensors.vibration_std_g === 'number'
        ? sensors.vibration_std_g
        : null
      : null;

  const hallPulses =
    variableKey === 'rpm' && dataAvailable
      ? typeof sensors?.pulsos === 'number'
        ? sensors.pulsos
        : typeof framePulsos === 'number'
        ? framePulsos
        : null
      : null;

  const validSparkPoints = trendPoints.filter(
    (p) => typeof p[variableKey] === 'number'
  );

  return (
    <article
      className={`rounded-2xl border bg-slate-900/90 p-4 flex flex-col justify-between transition-all ${severityStyles.border}`}
    >
      {/* Top Row: Title & Severity Badge */}
      <div>
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <div
              className="p-2 rounded-xl bg-slate-800/90 border border-slate-700/80"
              style={{
                color:
                  dataAvailable && !isNotInstrumented ? meta.chartColor : '#94a3b8',
              }}
            >
              {icon}
            </div>
            <div>
              <h3 className="text-sm font-bold text-slate-100 leading-tight">
                {meta.label}
              </h3>
              <span className="text-[11px] text-slate-400">
                {meta.sensorRef} · <code className="font-mono">{meta.mqttTopicSuffix}</code>
              </span>
            </div>
          </div>

          <span
            className={`px-2.5 py-0.5 rounded-full text-[11px] font-semibold border whitespace-nowrap ${severityStyles.badge}`}
          >
            {severityStyles.badgeLabel}
          </span>
        </div>

        {/* Center: Live Value OR Honest Non-Instrumented / Disconnected Notice */}
        <div className="mt-3.5 min-h-[64px] flex flex-col justify-center">
          {isNotInstrumented ? (
            <div className="flex items-center gap-2.5 rounded-xl bg-slate-950/75 border border-slate-800 px-3 py-2.5 text-slate-300">
              <MinusCircle className="w-4 h-4 text-slate-400 shrink-0" />
              <div className="leading-tight">
                <span className="block text-xs font-bold text-slate-200">
                  No instrumentado en nodo actual
                </span>
                <span className="block text-[11px] text-slate-400 mt-0.5">
                  ESP32 opera con 3 sensores MQTT (DS18B20 · ADXL345 · HALL)
                </span>
              </div>
            </div>
          ) : !dataAvailable ? (
            <div className="flex items-center gap-2 rounded-xl bg-slate-950/80 border border-rose-500/30 px-3 py-2.5 text-rose-200">
              <WifiOff className="w-4 h-4 text-rose-400 shrink-0" />
              <div className="leading-tight">
                <span className="block text-xs font-bold">Lectura no vigente</span>
                <span className="block text-[11px] text-slate-400">
                  Pérdida de comunicación ESP32 (&gt; 5 s)
                </span>
              </div>
            </div>
          ) : rawValue === null ? (
            <div className="flex items-center gap-2 rounded-xl bg-slate-950/80 border border-amber-500/30 px-3 py-2.5 text-amber-200">
              <Radio className="w-4 h-4 text-amber-400 shrink-0 animate-pulse" />
              <div className="leading-tight">
                <span className="block text-xs font-bold">
                  Esperando tópico MQTT ({meta.mqttTopicSuffix})
                </span>
                <span className="block text-[11px] text-slate-400">
                  Sin paquete recibido aún para este sensor
                </span>
              </div>
            </div>
          ) : (
            <>
              <div className="flex items-baseline flex-wrap gap-x-2 gap-y-1">
                <span className="text-3xl font-extrabold font-mono tracking-tight text-slate-50">
                  {formatNumber(rawValue, meta.decimals)}
                </span>
                <span className="text-sm font-semibold text-slate-300">{meta.unit}</span>

                {variableKey === 'vibration_mms' && vibDynamicG !== null && (
                  <span
                    title="RMS dinámico 3D eliminando la componente estática de gravedad (~1,00 g)"
                    className="ml-auto text-xs font-mono px-2 py-0.5 rounded bg-slate-800 text-sky-300 border border-slate-700"
                  >
                    {formatNumber(vibDynamicG, 3)} g RMS din.
                  </span>
                )}

                {variableKey === 'rpm' && hallPulses !== null && (
                  <span
                    title="Conteo de pulsos reportado por el sensor Hall en la ventana de muestreo"
                    className="ml-auto text-xs font-mono px-2 py-0.5 rounded bg-slate-800 text-emerald-300 border border-slate-700"
                  >
                    Pulsos: {formatNumber(hallPulses, 0)}
                  </span>
                )}
              </div>

              {/* Sensor-specific Phase 3 physical diagnostics */}
              {variableKey === 'temperature_c' && (
                <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[11px] font-mono">
                  <span className="text-slate-400">
                    Tasa ΔT:{' '}
                    <strong className="text-slate-200">
                      {temperatureRateCPerMin !== null &&
                      temperatureRateCPerMin !== undefined
                        ? `${temperatureRateCPerMin >= 0 ? '+' : ''}${formatNumber(
                            temperatureRateCPerMin,
                            2
                          )} °C/min`
                        : 'Calculando...'}
                    </strong>
                  </span>
                  {abnormalTempRise && (
                    <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-200 border border-rose-500/40 font-sans font-semibold">
                      <Flame className="w-3 h-3 text-rose-400" /> Aumento rápido
                    </span>
                  )}
                  {rpmCorrelations?.heating_while_stopped && (
                    <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-200 border border-amber-500/40 font-sans font-semibold">
                      Calentamiento en parada
                    </span>
                  )}
                </div>
              )}

              {variableKey === 'vibration_mms' && sensors && (
                <div className="mt-2 space-y-1">
                  {/* Raw X, Y, Z axes in g */}
                  {(typeof sensors.vib_x_g === 'number' ||
                    typeof sensors.vib_y_g === 'number' ||
                    typeof sensors.vib_z_g === 'number') && (
                    <div className="rounded-lg bg-slate-950/80 border border-slate-800 px-2.5 py-1.5 text-[11px] font-mono">
                      <div className="flex items-center justify-between text-slate-200">
                        <span>X: {formatNumber(sensors.vib_x_g, 3)}g</span>
                        <span>Y: {formatNumber(sensors.vib_y_g, 3)}g</span>
                        <span>Z: {formatNumber(sensors.vib_z_g, 3)}g</span>
                      </div>
                      <span className="block text-[10px] font-sans text-slate-400 mt-0.5">
                        Gravedad estática (~1,00 g) compensada en RMS y σ
                      </span>
                    </div>
                  )}

                  {/* Dynamic std dev, peak & FFT dominant frequency */}
                  <div className="flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[11px] text-slate-400 font-mono">
                    {vibStdG !== null && (
                      <span>σ din.: {formatNumber(vibStdG, 3)} g</span>
                    )}
                    {typeof sensors.vibration_peak_g === 'number' && (
                      <span>Pico: {formatNumber(sensors.vibration_peak_g, 3)} g</span>
                    )}
                    {typeof sensors.vibration_dominant_freq_hz === 'number' &&
                      sensors.vibration_dominant_freq_hz > 0 && (
                        <span className="text-sky-300 font-semibold">
                          f dom.: {formatNumber(sensors.vibration_dominant_freq_hz, 1)} Hz
                        </span>
                      )}
                  </div>
                </div>
              )}

              {variableKey === 'rpm' && (
                <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[11px]">
                  {isMotorStoppedRpm ? (
                    <span className="inline-flex items-center gap-1 text-amber-300 font-semibold">
                      <OctagonPause className="w-3.5 h-3.5" /> Parada confirmada (0 RPM con ESP32 en línea)
                    </span>
                  ) : isRpmLowDeviation ? (
                    <span className="text-amber-300 font-semibold">
                      Velocidad inferior al mínimo operativo ({DEFAULT_RPM_MIN_OPERATING} RPM)
                    </span>
                  ) : (
                    <span className="text-slate-400 font-mono">
                      Régimen nominal: {meta.nominalText}
                    </span>
                  )}
                </div>
              )}
            </>
          )}
        </div>
      </div>

      {/* Sparkline + Thresholds Bar */}
      <div className="mt-3">
        <div className="h-11 w-full opacity-90">
          {!isNotInstrumented && validSparkPoints.length > 1 ? (
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={validSparkPoints.slice(-25)}>
                <defs>
                  <linearGradient id={`grad-${variableKey}`} x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor={severityStyles.stroke} stopOpacity={0.35} />
                    <stop offset="95%" stopColor={severityStyles.stroke} stopOpacity={0.0} />
                  </linearGradient>
                </defs>
                <Area
                  type="monotone"
                  dataKey={variableKey}
                  stroke={severityStyles.stroke}
                  strokeWidth={2}
                  fill={`url(#grad-${variableKey})`}
                  isAnimationActive={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-full flex items-center justify-center text-[11px] text-slate-500 border border-dashed border-slate-800 rounded-lg">
              {isNotInstrumented
                ? 'Canal opcional sin transductor conectado'
                : 'Esperando serie temporal...'}
            </div>
          )}
        </div>

        {/* Relative gauge bar with warning/critical ticks */}
        <div className="mt-2">
          <div className="relative h-2 w-full rounded-full bg-slate-800 overflow-hidden">
            <div
              className={`h-full rounded-full transition-all duration-300 ${
                !dataAvailable || isNotInstrumented || rawValue === null
                  ? 'bg-slate-600'
                  : severity === 'critical'
                  ? 'bg-rose-500'
                  : severity === 'warning' || isMotorStoppedRpm
                  ? 'bg-amber-400'
                  : 'bg-emerald-400'
              }`}
              style={{
                width: `${
                  dataAvailable && !isNotInstrumented && rawValue !== null
                    ? progressPct
                    : 0
                }%`,
              }}
            />
            <span
              title={`Advertencia: ${pair.warning} ${meta.unit}`}
              className="absolute top-0 bottom-0 w-0.5 bg-amber-300/90"
              style={{ left: `${warningPct}%` }}
            />
            <span
              title={`Crítico: ${pair.critical} ${meta.unit}`}
              className="absolute top-0 bottom-0 w-0.5 bg-rose-400"
              style={{ left: `${criticalPct}%` }}
            />
          </div>

          <div className="mt-1.5 flex items-center justify-between text-[11px] font-mono text-slate-400">
            <span>Nominal: {meta.nominalText}</span>
            <span>
              <span className="text-amber-300">Adv {formatNumber(pair.warning, 1)}</span>
              {' · '}
              <span className="text-rose-300">Crít {formatNumber(pair.critical, 1)}</span>
            </span>
          </div>
        </div>
      </div>
    </article>
  );
};
