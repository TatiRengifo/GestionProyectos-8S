import React, { useCallback, useEffect, useState } from 'react';
import {
  Area,
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  Activity,
  Calendar,
  Clock,
  HeartPulse,
  Hourglass,
  RefreshCw,
  Wrench,
} from 'lucide-react';
import { fetchHealthScoreHistory } from '../services/api';
import type { HealthScoreHistoryResponse, PredictionResult } from '../types/telemetry';
import { formatNumber } from '../utils/formatters';
import { HealthGauge, resolveHealthBand } from '../components/HealthGauge';

interface HealthScoreViewProps {
  motorId: string;
  livePrediction: PredictionResult | null;
  dataAvailable: boolean;
  liveOperatingHours: number;
}

export const HealthScoreView: React.FC<HealthScoreViewProps> = ({
  motorId,
  livePrediction,
  dataAvailable,
  liveOperatingHours,
}) => {
  const [historyData, setHistoryData] = useState<HealthScoreHistoryResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const loadHealthHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchHealthScoreHistory(motorId, 7);
      setHistoryData(res);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'No fue posible consultar el historial de salud de 7 días.'
      );
    } finally {
      setLoading(false);
    }
  }, [motorId]);

  useEffect(() => {
    loadHealthHistory();
  }, [loadHealthHistory]);

  const isLiveModelValid =
    dataAvailable &&
    livePrediction?.status === 'ok' &&
    livePrediction?.model_validated !== false;

  const effectiveScore =
    isLiveModelValid && typeof livePrediction?.health_score === 'number'
      ? livePrediction.health_score
      : typeof historyData?.current_health_score === 'number'
      ? historyData.current_health_score
      : null;

  const effectiveRul =
    isLiveModelValid && typeof livePrediction?.rul_hours_estimate === 'number'
      ? livePrediction.rul_hours_estimate
      : typeof historyData?.rul_hours_estimate === 'number'
      ? historyData.rul_hours_estimate
      : null;

  const effectiveHours =
    historyData?.operating_hours_total ?? liveOperatingHours ?? 0;

  const effectiveRecommendation =
    (isLiveModelValid && livePrediction?.recommendation) ||
    historyData?.recommendation ||
    'Esperando lecturas completas de los 3 sensores MQTT y modelo predictivo validado.';

  const series = historyData?.series_7d ?? [];
  const totalAnomalies7d = series.reduce((acc, p) => acc + (p.anomaly_count || 0), 0);

  return (
    <div className="space-y-5">
      {/* Top Grid: Semicircular Speedometer + Key Health & RUL Metrics */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Left: Radial Speedometer Gauge */}
        <section className="lg:col-span-5 rounded-2xl border border-slate-800 bg-slate-900/90 p-5 flex flex-col items-center justify-between shadow-xl">
          <div className="w-full flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="p-2 rounded-xl bg-emerald-500/15 border border-emerald-500/30 text-emerald-300">
                <HeartPulse className="w-5 h-5" />
              </div>
              <div>
                <h2 className="text-base font-bold text-slate-100">
                  Velocímetro de Salud del Activo
                </h2>
                <p className="text-xs text-slate-400">Activo monitoreado: {motorId}</p>
              </div>
            </div>

            <button
              type="button"
              onClick={loadHealthHistory}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs text-slate-200 transition-colors cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
              <span>Actualizar</span>
            </button>
          </div>

          <div className="my-4">
            <HealthGauge
              score={effectiveScore}
              dataAvailable={effectiveScore !== null}
            />
          </div>

          {/* Explicit Traffic-Light Legend (HU-07) */}
          <div className="w-full grid grid-cols-1 sm:grid-cols-3 gap-2 text-[11px]">
            <div className="rounded-lg bg-emerald-950/40 border border-emerald-500/30 px-2.5 py-2 text-emerald-200">
              <strong className="block font-bold">Verde: 80–100 %</strong>
              <span>Óptimo</span>
            </div>
            <div className="rounded-lg bg-amber-950/40 border border-amber-500/30 px-2.5 py-2 text-amber-200">
              <strong className="block font-bold">Amarillo: 50–79 %</strong>
              <span>Atención Preventiva</span>
            </div>
            <div className="rounded-lg bg-rose-950/40 border border-rose-500/30 px-2.5 py-2 text-rose-200">
              <strong className="block font-bold">Rojo: &lt; 50 %</strong>
              <span>Intervención Urgente</span>
            </div>
          </div>
        </section>

        {/* Right: Operating Hours, RUL, Anomaly Summary & Recommendation */}
        <section className="lg:col-span-7 rounded-2xl border border-slate-800 bg-slate-900/90 p-5 flex flex-col justify-between shadow-xl">
          <div>
            <h2 className="text-base font-bold text-slate-100">
              Indicadores de Confiabilidad y Vida Útil Remanente (RUL)
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Estimación continua a partir de severidad vibratoria, estrés térmico, carga eléctrica e historial reciente
            </p>

            <div className="mt-4 grid grid-cols-1 sm:grid-cols-3 gap-3.5">
              <div className="rounded-xl bg-slate-950/75 border border-slate-800 p-4">
                <div className="flex items-center gap-2 text-xs text-slate-400">
                  <Clock className="w-4 h-4 text-sky-400" />
                  <span>Horas Operativas Totales</span>
                </div>
                <div className="mt-2 text-2xl font-extrabold font-mono text-slate-50">
                  {formatNumber(effectiveHours, 1)}{' '}
                  <span className="text-sm font-sans font-semibold text-slate-400">h</span>
                </div>
                <p className="mt-1 text-[11px] text-slate-400">
                  Tiempo acumulado de marcha registrado
                </p>
              </div>

              <div className="rounded-xl bg-slate-950/75 border border-slate-800 p-4">
                <div className="flex items-center gap-2 text-xs text-slate-400">
                  <Hourglass className="w-4 h-4 text-amber-400" />
                  <span>Vida Útil Remanente (RUL)</span>
                </div>
                <div className="mt-2 text-2xl font-extrabold font-mono text-slate-50">
                  {effectiveRul !== null ? (
                    <>
                      {formatNumber(effectiveRul, 0)}{' '}
                      <span className="text-sm font-sans font-semibold text-slate-400">h</span>
                    </>
                  ) : (
                    '—'
                  )}
                </div>
                <p className="mt-1 text-[11px] text-slate-400">
                  {effectiveRul !== null
                    ? `Equivalente aprox. a ${Math.max(1, Math.round(effectiveRul / 24))} días continuos`
                    : 'Sin proyección disponible'}
                </p>
              </div>

              <div className="rounded-xl bg-slate-950/75 border border-slate-800 p-4">
                <div className="flex items-center gap-2 text-xs text-slate-400">
                  <Activity className="w-4 h-4 text-rose-400" />
                  <span>Anomalías (Últimos 7 Días)</span>
                </div>
                <div className="mt-2 text-2xl font-extrabold font-mono text-slate-50">
                  {totalAnomalies7d}
                </div>
                <p className="mt-1 text-[11px] text-slate-400">
                  Episodios fuera de banda nominal en 7 días
                </p>
              </div>
            </div>
          </div>

          <div className="mt-5 rounded-xl bg-sky-950/40 border border-sky-500/35 p-4">
            <div className="flex items-start gap-3">
              <Wrench className="w-5 h-5 text-sky-300 shrink-0 mt-0.5" />
              <div>
                <span className="block text-xs font-bold uppercase tracking-wider text-sky-300">
                  Plan de Acción Preventivo Sugerido
                </span>
                <p className="mt-1 text-sm text-slate-200 leading-relaxed">
                  {effectiveRecommendation}
                </p>
              </div>
            </div>
          </div>
        </section>
      </div>

      {/* 7-Day Health Evolution Curve (CP-11) */}
      <section className="rounded-2xl border border-slate-800 bg-slate-900/90 p-5 shadow-xl">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-4">
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded-xl bg-sky-500/15 border border-sky-500/30 text-sky-300">
              <Calendar className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-100">
                Curva de Evolución de Salud — Últimos 7 Días
              </h2>
              <p className="text-xs text-slate-400">
                Bandas de referencia en 80 % (Óptimo) y 50 % (Crítico) junto con conteo diario de anomalías
              </p>
            </div>
          </div>
        </div>

        {error ? (
          <div className="rounded-xl bg-rose-950/50 border border-rose-500/40 p-4 text-sm text-rose-200">
            {error}
          </div>
        ) : series.length === 0 && !loading ? (
          <div className="h-64 flex items-center justify-center rounded-xl border border-dashed border-slate-800 text-sm text-slate-400">
            No se encontraron puntos históricos de los últimos 7 días.
          </div>
        ) : (
          <>
            <div className="h-80 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart
                  data={series}
                  margin={{ top: 12, right: 16, left: -8, bottom: 6 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="date_label" stroke="#94a3b8" tick={{ fontSize: 12 }} />
                  <YAxis
                    yAxisId="health"
                    domain={[0, 100]}
                    stroke="#10b981"
                    tick={{ fontSize: 12 }}
                    unit="%"
                  />
                  <YAxis
                    yAxisId="anom"
                    orientation="right"
                    allowDecimals={false}
                    stroke="#f43f5e"
                    tick={{ fontSize: 12 }}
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

                  {/* Reference Traffic-Light Bands */}
                  <ReferenceArea
                    yAxisId="health"
                    y1={80}
                    y2={100}
                    fill="#10b981"
                    fillOpacity={0.07}
                  />
                  <ReferenceArea
                    yAxisId="health"
                    y1={50}
                    y2={80}
                    fill="#f59e0b"
                    fillOpacity={0.06}
                  />
                  <ReferenceArea
                    yAxisId="health"
                    y1={0}
                    y2={50}
                    fill="#f43f5e"
                    fillOpacity={0.07}
                  />

                  <ReferenceLine
                    yAxisId="health"
                    y={80}
                    stroke="#10b981"
                    strokeDasharray="5 5"
                    label={{
                      value: 'Óptimo (80%)',
                      fill: '#34d399',
                      fontSize: 11,
                      position: 'insideTopLeft',
                    }}
                  />
                  <ReferenceLine
                    yAxisId="health"
                    y={50}
                    stroke="#f43f5e"
                    strokeDasharray="5 5"
                    label={{
                      value: 'Crítico (50%)',
                      fill: '#fb7185',
                      fontSize: 11,
                      position: 'insideTopLeft',
                    }}
                  />

                  <Bar
                    yAxisId="anom"
                    dataKey="anomaly_count"
                    name="Anomalías Registradas"
                    barSize={22}
                    fill="#f43f5e"
                    fillOpacity={0.45}
                    radius={[4, 4, 0, 0]}
                    isAnimationActive={false}
                  />
                  <Area
                    yAxisId="health"
                    type="monotone"
                    dataKey="avg_health_score"
                    name="Salud Promedio (%)"
                    stroke="#10b981"
                    strokeWidth={2.8}
                    fill="#10b981"
                    fillOpacity={0.16}
                    isAnimationActive={false}
                  />
                  <Line
                    yAxisId="health"
                    type="monotone"
                    dataKey="min_health_score"
                    name="Salud Mínima (%)"
                    stroke="#f59e0b"
                    strokeWidth={2}
                    strokeDasharray="4 4"
                    dot={{ r: 3 }}
                    isAnimationActive={false}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>

            {/* Daily Breakdown Table */}
            <div className="mt-5 overflow-x-auto rounded-xl border border-slate-800">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-950/80 text-slate-400 uppercase tracking-wider">
                  <tr>
                    <th className="px-3.5 py-2.5">Fecha</th>
                    <th className="px-3.5 py-2.5">Salud Promedio</th>
                    <th className="px-3.5 py-2.5">Salud Mínima</th>
                    <th className="px-3.5 py-2.5">Temp. Media</th>
                    <th className="px-3.5 py-2.5">Vibración Media</th>
                    <th className="px-3.5 py-2.5">Corriente Media</th>
                    <th className="px-3.5 py-2.5">Anomalías</th>
                    <th className="px-3.5 py-2.5">Estado Semafórico</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/80 bg-slate-900/50">
                  {series.map((row, idx) => {
                    const b = resolveHealthBand(row.avg_health_score);
                    return (
                      <tr key={`${row.timestamp}-${idx}`} className="hover:bg-slate-800/40">
                        <td className="px-3.5 py-2.5 font-semibold text-slate-200">
                          {row.date_label}
                        </td>
                        <td className="px-3.5 py-2.5 font-mono font-bold text-slate-100">
                          {formatNumber(row.avg_health_score, 1)} %
                        </td>
                        <td className="px-3.5 py-2.5 font-mono text-slate-300">
                          {formatNumber(row.min_health_score, 1)} %
                        </td>
                        <td className="px-3.5 py-2.5 font-mono text-slate-300">
                          {row.avg_temperature_c !== null &&
                          row.avg_temperature_c !== undefined
                            ? `${formatNumber(row.avg_temperature_c, 1)} °C`
                            : '—'}
                        </td>
                        <td className="px-3.5 py-2.5 font-mono text-slate-300">
                          {row.avg_vibration_mms !== null &&
                          row.avg_vibration_mms !== undefined
                            ? `${formatNumber(row.avg_vibration_mms, 2)} mm/s`
                            : '—'}
                        </td>
                        <td className="px-3.5 py-2.5 font-mono text-slate-300">
                          {row.avg_current_a !== null &&
                          row.avg_current_a !== undefined
                            ? `${formatNumber(row.avg_current_a, 2)} A`
                            : 'N/I'}
                        </td>
                        <td className="px-3.5 py-2.5 font-mono">
                          <span
                            className={
                              row.anomaly_count > 0
                                ? 'px-2 py-0.5 rounded bg-rose-500/20 text-rose-300 font-bold'
                                : 'text-slate-400'
                            }
                          >
                            {row.anomaly_count}
                          </span>
                        </td>
                        <td className="px-3.5 py-2.5">
                          <span
                            className={`inline-block px-2.5 py-0.5 rounded-full text-[11px] font-semibold border ${b.badgeClasses}`}
                          >
                            {b.ruleLabel}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>
    </div>
  );
};
