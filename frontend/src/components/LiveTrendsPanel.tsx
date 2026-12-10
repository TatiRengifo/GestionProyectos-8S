import React from 'react';
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Activity, GitCompare, TrendingUp } from 'lucide-react';
import { PHYSICAL_VARIABLES } from '../constants/domain';
import type {
  LiveTrendPoint,
  RpmCorrelations,
  ThresholdsMap,
} from '../types/telemetry';
import { formatNumber } from '../utils/formatters';

interface LiveTrendsPanelProps {
  trendPoints: LiveTrendPoint[];
  thresholds: ThresholdsMap;
  dataAvailable: boolean;
  rpmCorrelations: RpmCorrelations;
  temperatureRateCPerMin: number | null;
}

export const LiveTrendsPanel: React.FC<LiveTrendsPanelProps> = ({
  trendPoints,
  thresholds,
  dataAvailable,
  rpmCorrelations,
  temperatureRateCPerMin,
}) => {
  const hasCurrentData = trendPoints.some(
    (p) => typeof p.current_a === 'number' && Number.isFinite(p.current_a)
  );
  const hasTriaxialData = trendPoints.some(
    (p) =>
      typeof p.vib_x_g === 'number' ||
      typeof p.vib_y_g === 'number' ||
      typeof p.vib_z_g === 'number'
  );

  return (
    <section
      aria-label="Curvas Multivariables, Vibración Triaxial y Correlación RPM en Tiempo Real"
      className="rounded-2xl border border-slate-800 bg-slate-900/90 p-5 shadow-xl space-y-5"
    >
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="p-2 rounded-xl bg-emerald-500/15 border border-emerald-500/30 text-emerald-300">
            <TrendingUp className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base font-bold text-slate-100">
              Evolución Temporal Sincronizada y Análisis Triaxial ADXL345 / Hall / DS18B20
            </h2>
            <p className="text-xs text-slate-400">
              Actualización continua vía WebSocket sin recargar la página ({trendPoints.length} muestras en ventana)
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400">
          <span className="inline-flex items-center gap-1.5">
            <span className="w-3 h-0.5 bg-amber-400 inline-block" /> Umbral Advertencia
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-3 h-0.5 bg-rose-500 inline-block" /> Umbral Crítico
          </span>
          {!dataAvailable && (
            <span className="px-2 py-0.5 rounded bg-rose-500/20 text-rose-300 border border-rose-500/40 font-semibold">
              Sin comunicación ESP32 (&gt; 5 s)
            </span>
          )}
        </div>
      </div>

      {trendPoints.length === 0 ? (
        <div className="h-64 flex items-center justify-center rounded-xl border border-dashed border-slate-800 text-sm text-slate-400">
          Esperando publicación de mensajes MQTT del ESP32 (`motores/motor_01/#`) para graficar series en vivo...
        </div>
      ) : (
        <>
          {/* Row 1: Thermal Evolution + Dynamic Vibration & Rotational Speed */}
          <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
            {/* Chart 1: Temperature DS18B20 (°C) (+ optional Current if instrumented) */}
            <div className="rounded-xl bg-slate-950/60 border border-slate-800/90 p-3.5">
              <div className="mb-2 flex items-center justify-between text-xs">
                <span className="font-semibold text-slate-200">
                  Evolución Térmica DS18B20 (°C)
                  {hasCurrentData ? ' y Corriente (A RMS)' : ''}
                </span>
                <span className="font-mono text-slate-400">
                  {temperatureRateCPerMin !== null
                    ? `ΔT: ${temperatureRateCPerMin >= 0 ? '+' : ''}${formatNumber(
                        temperatureRateCPerMin,
                        2
                      )} °C/min`
                    : `Ventana: ${trendPoints.length} pts`}
                </span>
              </div>
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={trendPoints}
                    syncId="motor-live-sync"
                    margin={{ top: 8, right: 12, left: -12, bottom: 4 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis
                      dataKey="timeLabel"
                      stroke="#64748b"
                      tick={{ fontSize: 11 }}
                      minTickGap={24}
                    />
                    <YAxis
                      yAxisId="temp"
                      stroke={PHYSICAL_VARIABLES.temperature_c.chartColor}
                      tick={{ fontSize: 11 }}
                      domain={[15, 90]}
                      unit="°"
                    />
                    {hasCurrentData && (
                      <YAxis
                        yAxisId="curr"
                        orientation="right"
                        stroke={PHYSICAL_VARIABLES.current_a.chartColor}
                        tick={{ fontSize: 11 }}
                        domain={[0, 11]}
                        unit="A"
                      />
                    )}
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#0f172a',
                        borderColor: '#334155',
                        borderRadius: '0.75rem',
                        fontSize: '12px',
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: '12px' }} />
                    <ReferenceLine
                      yAxisId="temp"
                      y={thresholds.temperature_c.warning}
                      stroke="#f59e0b"
                      strokeDasharray="4 4"
                    />
                    <ReferenceLine
                      yAxisId="temp"
                      y={thresholds.temperature_c.critical}
                      stroke="#f43f5e"
                      strokeDasharray="4 4"
                    />
                    <Line
                      yAxisId="temp"
                      type="monotone"
                      dataKey="temperature_c"
                      name="Temperatura DS18B20 (°C)"
                      stroke={PHYSICAL_VARIABLES.temperature_c.chartColor}
                      strokeWidth={2.3}
                      dot={false}
                      connectNulls
                      isAnimationActive={false}
                    />
                    {hasCurrentData && (
                      <Line
                        yAxisId="curr"
                        type="monotone"
                        dataKey="current_a"
                        name="Corriente (A RMS)"
                        stroke={PHYSICAL_VARIABLES.current_a.chartColor}
                        strokeWidth={2}
                        dot={false}
                        connectNulls
                        isAnimationActive={false}
                      />
                    )}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Chart 2: Dynamic Mechanical Vibration (mm/s RMS) & Rotational Speed Hall (RPM) */}
            <div className="rounded-xl bg-slate-950/60 border border-slate-800/90 p-3.5">
              <div className="mb-2 flex items-center justify-between text-xs">
                <span className="font-semibold text-slate-200">
                  Severidad Vibratoria Dinámica (mm/s) y Velocidad Hall (RPM)
                </span>
                <span className="font-mono text-slate-400">Sincronizado</span>
              </div>
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={trendPoints}
                    syncId="motor-live-sync"
                    margin={{ top: 8, right: 12, left: -12, bottom: 4 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis
                      dataKey="timeLabel"
                      stroke="#64748b"
                      tick={{ fontSize: 11 }}
                      minTickGap={24}
                    />
                    <YAxis
                      yAxisId="vib"
                      stroke={PHYSICAL_VARIABLES.vibration_mms.chartColor}
                      tick={{ fontSize: 11 }}
                      domain={[0, 'auto']}
                    />
                    <YAxis
                      yAxisId="rpm"
                      orientation="right"
                      stroke={PHYSICAL_VARIABLES.rpm.chartColor}
                      tick={{ fontSize: 11 }}
                      domain={[0, 2600]}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#0f172a',
                        borderColor: '#334155',
                        borderRadius: '0.75rem',
                        fontSize: '12px',
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: '12px' }} />
                    <ReferenceLine
                      yAxisId="vib"
                      y={thresholds.vibration_mms.warning}
                      stroke="#f59e0b"
                      strokeDasharray="4 4"
                    />
                    <ReferenceLine
                      yAxisId="vib"
                      y={thresholds.vibration_mms.critical}
                      stroke="#f43f5e"
                      strokeDasharray="4 4"
                    />
                    <Line
                      yAxisId="vib"
                      type="monotone"
                      dataKey="vibration_mms"
                      name="Vibración Dinámica (mm/s)"
                      stroke={PHYSICAL_VARIABLES.vibration_mms.chartColor}
                      strokeWidth={2.3}
                      dot={false}
                      connectNulls
                      isAnimationActive={false}
                    />
                    <Line
                      yAxisId="rpm"
                      type="monotone"
                      dataKey="rpm"
                      name="Velocidad Hall (RPM)"
                      stroke={PHYSICAL_VARIABLES.rpm.chartColor}
                      strokeWidth={2.2}
                      dot={false}
                      connectNulls
                      isAnimationActive={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Row 2: Triaxial ADXL345 (X/Y/Z raw in g + Dynamic RMS g) & RPM vs Temp/Vib Correlation */}
          <div className="grid grid-cols-1 xl:grid-cols-2 gap-5">
            {/* Chart 3: Triaxial ADXL345 X / Y / Z (g) + Dynamic RMS (g) */}
            <div className="rounded-xl bg-slate-950/60 border border-slate-800/90 p-3.5">
              <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs">
                <div className="flex items-center gap-1.5">
                  <Activity className="w-4 h-4 text-sky-400" />
                  <span className="font-semibold text-slate-200">
                    Acelerómetro ADXL345: Ejes X / Y / Z (g) vs RMS Dinámico (g)
                  </span>
                </div>
                <span className="text-[11px] text-slate-400">
                  {hasTriaxialData
                    ? 'Eje Z incluye gravedad estática (~1,00 g); RMS dinámico la elimina'
                    : 'Mostrando RMS dinámico en g'}
                </span>
              </div>
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={trendPoints}
                    syncId="motor-live-sync"
                    margin={{ top: 8, right: 12, left: -12, bottom: 4 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis
                      dataKey="timeLabel"
                      stroke="#64748b"
                      tick={{ fontSize: 11 }}
                      minTickGap={24}
                    />
                    <YAxis
                      stroke="#94a3b8"
                      tick={{ fontSize: 11 }}
                      domain={['auto', 'auto']}
                      unit="g"
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#0f172a',
                        borderColor: '#334155',
                        borderRadius: '0.75rem',
                        fontSize: '12px',
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: '12px' }} />
                    {hasTriaxialData && (
                      <>
                        <Line
                          type="monotone"
                          dataKey="vib_x_g"
                          name="Eje X (g)"
                          stroke="#f472b6"
                          strokeWidth={1.8}
                          dot={false}
                          connectNulls
                          isAnimationActive={false}
                        />
                        <Line
                          type="monotone"
                          dataKey="vib_y_g"
                          name="Eje Y (g)"
                          stroke="#a78bfa"
                          strokeWidth={1.8}
                          dot={false}
                          connectNulls
                          isAnimationActive={false}
                        />
                        <Line
                          type="monotone"
                          dataKey="vib_z_g"
                          name="Eje Z (g, incl. ~1g)"
                          stroke="#fbbf24"
                          strokeWidth={1.8}
                          strokeDasharray="4 3"
                          dot={false}
                          connectNulls
                          isAnimationActive={false}
                        />
                      </>
                    )}
                    <Line
                      type="monotone"
                      dataKey="vibration_g"
                      name="RMS Dinámico sin gravedad (g)"
                      stroke="#38bdf8"
                      strokeWidth={2.5}
                      dot={false}
                      connectNulls
                      isAnimationActive={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Chart 4: Relación Cruzada RPM vs Temperatura y Vibración */}
            <div className="rounded-xl bg-slate-950/60 border border-slate-800/90 p-3.5 flex flex-col justify-between">
              <div>
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-xs">
                  <div className="flex items-center gap-1.5">
                    <GitCompare className="w-4 h-4 text-emerald-400" />
                    <span className="font-semibold text-slate-200">
                      Relación Operativa: RPM vs Temperatura y Vibración Dinámica
                    </span>
                  </div>
                </div>

                {/* Cross-variable KPI strip */}
                <div className="grid grid-cols-3 gap-2 mb-2.5 text-[11px] font-mono">
                  <div className="rounded-lg bg-slate-900/90 border border-slate-800 px-2.5 py-1.5">
                    <span className="block text-[10px] font-sans text-slate-400">
                      Índice Térmico / Giro
                    </span>
                    <strong className="text-orange-300">
                      {rpmCorrelations.temp_per_1000_rpm !== null &&
                      rpmCorrelations.temp_per_1000_rpm !== undefined
                        ? `${formatNumber(rpmCorrelations.temp_per_1000_rpm, 1)} °C/kRPM`
                        : '0 RPM (Parado)'}
                    </strong>
                  </div>
                  <div className="rounded-lg bg-slate-900/90 border border-slate-800 px-2.5 py-1.5">
                    <span className="block text-[10px] font-sans text-slate-400">
                      Severidad Vib. / Giro
                    </span>
                    <strong className="text-sky-300">
                      {rpmCorrelations.vib_mms_per_1000_rpm !== null &&
                      rpmCorrelations.vib_mms_per_1000_rpm !== undefined
                        ? `${formatNumber(rpmCorrelations.vib_mms_per_1000_rpm, 2)} mm/s/kRPM`
                        : '0 RPM (Parado)'}
                    </strong>
                  </div>
                  <div className="rounded-lg bg-slate-900/90 border border-slate-800 px-2.5 py-1.5">
                    <span className="block text-[10px] font-sans text-slate-400">
                      Térmica en Parada
                    </span>
                    <strong
                      className={
                        rpmCorrelations.heating_while_stopped
                          ? 'text-rose-300'
                          : 'text-emerald-300'
                      }
                    >
                      {rpmCorrelations.heating_while_stopped
                        ? 'ALERTA CALOR'
                        : 'Normal'}
                    </strong>
                  </div>
                </div>
              </div>

              <div className="h-44 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart
                    data={trendPoints}
                    syncId="motor-live-sync"
                    margin={{ top: 6, right: 12, left: -12, bottom: 2 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis
                      dataKey="timeLabel"
                      stroke="#64748b"
                      tick={{ fontSize: 11 }}
                      minTickGap={24}
                    />
                    <YAxis
                      yAxisId="rpmCorr"
                      stroke="#10b981"
                      tick={{ fontSize: 10 }}
                      domain={[0, 2500]}
                    />
                    <YAxis
                      yAxisId="tvCorr"
                      orientation="right"
                      stroke="#f97316"
                      tick={{ fontSize: 10 }}
                      domain={[0, 'auto']}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#0f172a',
                        borderColor: '#334155',
                        borderRadius: '0.75rem',
                        fontSize: '12px',
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: '11px' }} />
                    <Area
                      yAxisId="rpmCorr"
                      type="monotone"
                      dataKey="rpm"
                      name="RPM (Hall)"
                      stroke="#10b981"
                      fill="#10b981"
                      fillOpacity={0.12}
                      strokeWidth={1.8}
                      connectNulls
                      isAnimationActive={false}
                    />
                    <Line
                      yAxisId="tvCorr"
                      type="monotone"
                      dataKey="temperature_c"
                      name="Temp (°C)"
                      stroke="#f97316"
                      strokeWidth={2}
                      dot={false}
                      connectNulls
                      isAnimationActive={false}
                    />
                    <Line
                      yAxisId="tvCorr"
                      type="monotone"
                      dataKey="vibration_mms"
                      name="Vib. Din. (mm/s)"
                      stroke="#38bdf8"
                      strokeWidth={2}
                      dot={false}
                      connectNulls
                      isAnimationActive={false}
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </>
      )}
    </section>
  );
};
