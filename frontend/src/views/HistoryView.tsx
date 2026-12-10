import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import {
  ChevronLeft,
  ChevronRight,
  Database,
  Download,
  Filter,
  RotateCcw,
  SearchX,
} from 'lucide-react';
import { getFaultMeta, PHYSICAL_VARIABLES } from '../constants/domain';
import { MotorEventsPanel } from '../components/MotorEventsPanel';
import { downloadHistoryCsv, fetchHistory } from '../services/api';
import type {
  HistoryItem,
  HistoryQueryFilters,
  MotorEventRecord,
  ThresholdsMap,
  VariableKey,
} from '../types/telemetry';
import { formatIsoDateTime, formatNumber, formatTimeOnly } from '../utils/formatters';

interface HistoryViewProps {
  motorId: string;
  thresholds: ThresholdsMap;
  motorEvents: MotorEventRecord[];
  onRefreshEvents: () => Promise<void>;
}

const VARIABLE_OPTIONS: { value: 'all' | VariableKey; label: string }[] = [
  { value: 'all', label: 'Todas' },
  { value: 'temperature_c', label: 'Temperatura DS18B20 (°C)' },
  { value: 'vibration_mms', label: 'Vibración Dinámica ADXL345 (mm/s)' },
  { value: 'rpm', label: 'Velocidad Hall (RPM)' },
  { value: 'current_a', label: 'Corriente (A — opcional)' },
];

const EVENT_OPTIONS: {
  value: HistoryQueryFilters['event_type'];
  label: string;
}[] = [
  { value: 'all', label: 'Todos' },
  { value: 'normal', label: 'Normal' },
  { value: 'warning', label: 'Advertencia' },
  { value: 'critical', label: 'Crítico' },
  { value: 'desbalance', label: 'Desbalance' },
  { value: 'sobrecalentamiento', label: 'Sobrecalentamiento' },
  { value: 'sobrecarga', label: 'Sobrecarga' },
  { value: 'desgaste_rodamiento', label: 'Desgaste de rodamiento' },
];

function localDateTimeToIso(localVal: string): string | undefined {
  if (!localVal) return undefined;
  const parsed = new Date(localVal);
  if (Number.isNaN(parsed.getTime())) return undefined;
  return parsed.toISOString();
}

function toLocalInputString(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours()
  )}:${pad(date.getMinutes())}`;
}

export const HistoryView: React.FC<HistoryViewProps> = ({
  motorId,
  thresholds,
  motorEvents,
  onRefreshEvents,
}) => {
  const [startLocal, setStartLocal] = useState<string>('');
  const [endLocal, setEndLocal] = useState<string>('');
  const [variable, setVariable] = useState<'all' | VariableKey>('all');
  const [eventType, setEventType] = useState<HistoryQueryFilters['event_type']>('all');
  const [page, setPage] = useState<number>(1);
  const [pageSize, setPageSize] = useState<number>(25);

  const [items, setItems] = useState<HistoryItem[]>([]);
  const [total, setTotal] = useState<number>(0);
  const [emptyMessage, setEmptyMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [exporting, setExporting] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const activeFilters: HistoryQueryFilters = useMemo(
    () => ({
      motor_id: motorId,
      start_date: localDateTimeToIso(startLocal),
      end_date: localDateTimeToIso(endLocal),
      variable,
      event_type: eventType,
      page,
      page_size: pageSize,
    }),
    [motorId, startLocal, endLocal, variable, eventType, page, pageSize]
  );

  const runSearch = useCallback(async (query: HistoryQueryFilters) => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchHistory(query);
      setItems(res.items);
      setTotal(res.total);
      setEmptyMessage(
        res.items.length === 0
          ? res.empty_message || 'Sin registros para los criterios seleccionados'
          : null
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Error al consultar el historial de telemetría.'
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    runSearch(activeFilters);
  }, [activeFilters, runSearch]);

  const handleResetFilters = () => {
    setStartLocal('');
    setEndLocal('');
    setVariable('all');
    setEventType('all');
    setPage(1);
  };

  const applyQuickRangeHours = (hours: number) => {
    const end = new Date();
    const start = new Date(end.getTime() - hours * 3600 * 1000);
    setStartLocal(toLocalInputString(start));
    setEndLocal(toLocalInputString(end));
    setPage(1);
  };

  const handleExportCsv = async () => {
    setExporting(true);
    setError(null);
    try {
      await downloadHistoryCsv(activeFilters);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'No fue posible exportar el archivo CSV.'
      );
    } finally {
      setExporting(false);
    }
  };

  const chartData = useMemo(() => {
    return [...items]
      .sort((a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime())
      .map((item) => ({
        ...item,
        timeShort: formatTimeOnly(item.timestamp),
      }));
  }, [items]);

  const hasCurrentInHistory = useMemo(
    () => chartData.some((d) => typeof d.current_a === 'number'),
    [chartData]
  );

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div className="space-y-5">
      {/* Live Operational Events Log (paradas 0 RPM, aumentos térmicos, vibración, IA, desconexiones) */}
      <MotorEventsPanel events={motorEvents} onRefresh={onRefreshEvents} />

      {/* Combined Filter Bar (HU-06, CP-08) */}
      <section className="rounded-2xl border border-slate-800 bg-slate-900/90 p-5 shadow-xl">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 mb-4">
          <div className="flex items-center gap-2.5">
            <div className="p-2 rounded-xl bg-sky-500/15 border border-sky-500/30 text-sky-300">
              <Filter className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-100">
                Consulta Histórica Multivariable MQTT y Exportación CSV
              </h2>
              <p className="text-xs text-slate-400">
                Filtre registros cronológicos por ventana temporal ISO, variable física y severidad o modo de falla
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => applyQuickRangeHours(1)}
              className="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs text-slate-200 cursor-pointer"
            >
              Última 1 h
            </button>
            <button
              type="button"
              onClick={() => applyQuickRangeHours(24)}
              className="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs text-slate-200 cursor-pointer"
            >
              Últimas 24 h
            </button>
            <button
              type="button"
              onClick={() => applyQuickRangeHours(24 * 7)}
              className="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs text-slate-200 cursor-pointer"
            >
              Últimos 7 d
            </button>
            <button
              type="button"
              onClick={handleResetFilters}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs text-slate-300 cursor-pointer"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              Limpiar
            </button>
            <button
              type="button"
              onClick={handleExportCsv}
              disabled={exporting}
              className="inline-flex items-center gap-2 px-4 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white font-semibold text-xs shadow-sm transition-colors cursor-pointer"
            >
              <Download className="w-4 h-4" />
              <span>{exporting ? 'Generando CSV...' : 'Exportar CSV'}</span>
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
          <div>
            <label
              htmlFor="filter-start-date"
              className="block text-xs font-semibold text-slate-300 mb-1"
            >
              Fecha/Hora Inicio (ISO)
            </label>
            <input
              id="filter-start-date"
              type="datetime-local"
              value={startLocal}
              onChange={(e) => {
                setStartLocal(e.target.value);
                setPage(1);
              }}
              className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-sky-500"
            />
          </div>

          <div>
            <label
              htmlFor="filter-end-date"
              className="block text-xs font-semibold text-slate-300 mb-1"
            >
              Fecha/Hora Fin (ISO)
            </label>
            <input
              id="filter-end-date"
              type="datetime-local"
              value={endLocal}
              onChange={(e) => {
                setEndLocal(e.target.value);
                setPage(1);
              }}
              className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-sky-500"
            />
          </div>

          <div>
            <label
              htmlFor="filter-variable"
              className="block text-xs font-semibold text-slate-300 mb-1"
            >
              Variable Física
            </label>
            <select
              id="filter-variable"
              value={variable}
              onChange={(e) => {
                setVariable(e.target.value as 'all' | VariableKey);
                setPage(1);
              }}
              className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-sky-500"
            >
              {VARIABLE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="filter-event"
              className="block text-xs font-semibold text-slate-300 mb-1"
            >
              Severidad / Modo de Falla
            </label>
            <select
              id="filter-event"
              value={eventType}
              onChange={(e) => {
                setEventType(e.target.value as HistoryQueryFilters['event_type']);
                setPage(1);
              }}
              className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-sky-500"
            >
              {EVENT_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        {error && (
          <div className="mt-3 rounded-xl bg-rose-950/60 border border-rose-500/50 px-3.5 py-2.5 text-xs text-rose-200">
            {error}
          </div>
        )}
      </section>

      {/* Empty State OR Synchronized Historical Chart + Paginated Table */}
      {!loading && items.length === 0 ? (
        <section
          role="status"
          data-testid="history-empty-state"
          className="rounded-2xl border border-slate-800 bg-slate-900/90 p-12 text-center shadow-xl"
        >
          <div className="mx-auto w-14 h-14 rounded-2xl bg-slate-800/90 border border-slate-700 flex items-center justify-center text-amber-300 mb-3">
            <SearchX className="w-7 h-7" />
          </div>
          <h3 className="text-lg font-bold text-slate-100">
            {emptyMessage || 'Sin registros para los criterios seleccionados'}
          </h3>
          <p className="mt-1 text-xs sm:text-sm text-slate-400 max-w-md mx-auto">
            Ajuste el rango de fechas ISO, seleccione otra variable o restablezca los filtros para visualizar mediciones almacenadas.
          </p>
        </section>
      ) : (
        <>
          {/* Synchronized Historical Chart */}
          <section className="rounded-2xl border border-slate-800 bg-slate-900/90 p-5 shadow-xl">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm font-bold text-slate-100">
                Serie Temporal de la Página Consultada ({chartData.length} muestras)
              </h3>
              <span className="text-xs font-mono text-slate-400">
                Total coincidencias en BD: {total}
              </span>
            </div>

            {variable !== 'all' ? (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={chartData}
                    syncId="history-sync"
                    margin={{ top: 8, right: 16, left: -8, bottom: 4 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="timeShort" stroke="#94a3b8" tick={{ fontSize: 11 }} />
                    <YAxis stroke={PHYSICAL_VARIABLES[variable].chartColor} tick={{ fontSize: 11 }} />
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
                      y={thresholds[variable].warning}
                      stroke="#f59e0b"
                      strokeDasharray="4 4"
                      label={{ value: 'Advertencia', fill: '#fbbf24', fontSize: 11 }}
                    />
                    <ReferenceLine
                      y={thresholds[variable].critical}
                      stroke="#f43f5e"
                      strokeDasharray="4 4"
                      label={{ value: 'Crítico', fill: '#fb7185', fontSize: 11 }}
                    />
                    <Line
                      type="monotone"
                      dataKey={variable}
                      name={`${PHYSICAL_VARIABLES[variable].label} (${PHYSICAL_VARIABLES[variable].unit})`}
                      stroke={PHYSICAL_VARIABLES[variable].chartColor}
                      strokeWidth={2.5}
                      dot={{ r: 2 }}
                      connectNulls
                      isAnimationActive={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="h-56 w-full rounded-xl bg-slate-950/60 border border-slate-800 p-3">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={chartData} syncId="history-sync">
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="timeShort" stroke="#64748b" tick={{ fontSize: 11 }} />
                      <YAxis yAxisId="t" stroke="#f97316" tick={{ fontSize: 11 }} />
                      {hasCurrentInHistory && (
                        <YAxis
                          yAxisId="c"
                          orientation="right"
                          stroke="#a855f7"
                          tick={{ fontSize: 11 }}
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
                      <Line
                        yAxisId="t"
                        type="monotone"
                        dataKey="temperature_c"
                        name="Temperatura DS18B20 (°C)"
                        stroke="#f97316"
                        strokeWidth={2}
                        dot={false}
                        connectNulls
                        isAnimationActive={false}
                      />
                      {hasCurrentInHistory && (
                        <Line
                          yAxisId="c"
                          type="monotone"
                          dataKey="current_a"
                          name="Corriente (A)"
                          stroke="#a855f7"
                          strokeWidth={2}
                          dot={false}
                          connectNulls
                          isAnimationActive={false}
                        />
                      )}
                    </LineChart>
                  </ResponsiveContainer>
                </div>

                <div className="h-56 w-full rounded-xl bg-slate-950/60 border border-slate-800 p-3">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={chartData} syncId="history-sync">
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="timeShort" stroke="#64748b" tick={{ fontSize: 11 }} />
                      <YAxis yAxisId="v" stroke="#38bdf8" tick={{ fontSize: 11 }} />
                      <YAxis yAxisId="r" orientation="right" stroke="#10b981" tick={{ fontSize: 11 }} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: '#0f172a',
                          borderColor: '#334155',
                          borderRadius: '0.75rem',
                          fontSize: '12px',
                        }}
                      />
                      <Legend wrapperStyle={{ fontSize: '12px' }} />
                      <Line
                        yAxisId="v"
                        type="monotone"
                        dataKey="vibration_mms"
                        name="Vibración Dinámica (mm/s)"
                        stroke="#38bdf8"
                        strokeWidth={2}
                        dot={false}
                        connectNulls
                        isAnimationActive={false}
                      />
                      <Line
                        yAxisId="r"
                        type="monotone"
                        dataKey="rpm"
                        name="Velocidad Hall (RPM)"
                        stroke="#10b981"
                        strokeWidth={2}
                        dot={false}
                        connectNulls
                        isAnimationActive={false}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}
          </section>

          {/* Paginated Telemetry Table with Triaxial XYZ & Nullable Current */}
          <section className="rounded-2xl border border-slate-800 bg-slate-900/90 p-5 shadow-xl">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-3">
              <div className="flex items-center gap-2">
                <Database className="w-4 h-4 text-sky-400" />
                <h3 className="text-sm font-bold text-slate-100">
                  Registros de Telemetría y Diagnóstico ({total} registros totales)
                </h3>
              </div>

              <div className="flex items-center gap-2 text-xs">
                <label htmlFor="history-page-size" className="text-slate-400">
                  Filas por página:
                </label>
                <select
                  id="history-page-size"
                  value={pageSize}
                  onChange={(e) => {
                    setPageSize(Number(e.target.value));
                    setPage(1);
                  }}
                  className="rounded-lg bg-slate-950 border border-slate-700 px-2 py-1 text-slate-200"
                >
                  <option value={15}>15</option>
                  <option value={25}>25</option>
                  <option value={50}>50</option>
                </select>
              </div>
            </div>

            <div className="overflow-x-auto rounded-xl border border-slate-800">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-950/85 text-slate-400 uppercase tracking-wider">
                  <tr>
                    <th className="px-3 py-2.5">Fecha / Hora</th>
                    <th
                      className={`px-3 py-2.5 ${
                        variable === 'temperature_c'
                          ? 'text-orange-300 bg-orange-500/10'
                          : ''
                      }`}
                    >
                      Temp. (°C)
                    </th>
                    <th
                      className={`px-3 py-2.5 ${
                        variable === 'vibration_mms' ? 'text-sky-300 bg-sky-500/10' : ''
                      }`}
                    >
                      Vib. Dinámica (mm/s · g · σ)
                    </th>
                    <th className="px-3 py-2.5">ADXL345 X / Y / Z (g)</th>
                    <th
                      className={`px-3 py-2.5 ${
                        variable === 'rpm' ? 'text-emerald-300 bg-emerald-500/10' : ''
                      }`}
                    >
                      RPM (Pulsos)
                    </th>
                    <th
                      className={`px-3 py-2.5 ${
                        variable === 'current_a'
                          ? 'text-purple-300 bg-purple-500/10'
                          : ''
                      }`}
                    >
                      Corriente
                    </th>
                    <th className="px-3 py-2.5">Alerta</th>
                    <th className="px-3 py-2.5">Diagnóstico IA</th>
                    <th className="px-3 py-2.5">Salud</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/80 bg-slate-900/40">
                  {items.map((row, idx) => {
                    const fault = getFaultMeta(row.predicted_class);
                    const alertBadge =
                      row.alert_level === 'critical'
                        ? 'bg-rose-500/20 text-rose-200 border-rose-500/40'
                        : row.alert_level === 'warning'
                        ? 'bg-amber-500/20 text-amber-200 border-amber-500/40'
                        : 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30';
                    const alertText =
                      row.alert_level === 'critical'
                        ? 'Crítico'
                        : row.alert_level === 'warning'
                        ? 'Advertencia'
                        : 'Normal';

                    return (
                      <tr key={`${row.timestamp}-${idx}`} className="hover:bg-slate-800/45">
                        <td className="px-3 py-2.5 font-mono text-slate-200 whitespace-nowrap">
                          {formatIsoDateTime(row.timestamp)}
                        </td>
                        <td
                          className={`px-3 py-2.5 font-mono whitespace-nowrap ${
                            variable === 'temperature_c'
                              ? 'font-bold text-orange-200 bg-orange-500/5'
                              : 'text-slate-200'
                          }`}
                        >
                          {row.temperature_c !== null
                            ? `${formatNumber(row.temperature_c, 1)} °C`
                            : '—'}
                        </td>
                        <td
                          className={`px-3 py-2.5 font-mono whitespace-nowrap ${
                            variable === 'vibration_mms'
                              ? 'font-bold text-sky-200 bg-sky-500/5'
                              : 'text-slate-200'
                          }`}
                        >
                          {row.vibration_mms !== null
                            ? `${formatNumber(row.vibration_mms, 2)} mm/s`
                            : '—'}
                          {row.vibration_g !== null && (
                            <span className="text-slate-400">
                              {' '}
                              ({formatNumber(row.vibration_g, 3)} g
                              {row.vibration_std_g !== null
                                ? ` · σ=${formatNumber(row.vibration_std_g, 3)}`
                                : ''}
                              )
                            </span>
                          )}
                        </td>
                        <td className="px-3 py-2.5 font-mono text-[11px] text-slate-300 whitespace-nowrap">
                          {row.vib_x_g !== null ||
                          row.vib_y_g !== null ||
                          row.vib_z_g !== null
                            ? `${formatNumber(row.vib_x_g, 3)} / ${formatNumber(
                                row.vib_y_g,
                                3
                              )} / ${formatNumber(row.vib_z_g, 3)}`
                            : '—'}
                        </td>
                        <td
                          className={`px-3 py-2.5 font-mono whitespace-nowrap ${
                            variable === 'rpm'
                              ? 'font-bold text-emerald-200 bg-emerald-500/5'
                              : 'text-slate-200'
                          }`}
                        >
                          {row.rpm !== null ? `${formatNumber(row.rpm, 0)} RPM` : '—'}
                          {row.pulsos !== null && (
                            <span className="text-slate-400 text-[11px]">
                              {' '}
                              ({row.pulsos} p)
                            </span>
                          )}
                        </td>
                        <td
                          className={`px-3 py-2.5 font-mono whitespace-nowrap ${
                            variable === 'current_a'
                              ? 'font-bold text-purple-200 bg-purple-500/5'
                              : 'text-slate-300'
                          }`}
                        >
                          {row.current_a !== null ? (
                            `${formatNumber(row.current_a, 2)} A`
                          ) : (
                            <span
                              title="Canal no instrumentado en nodo ESP32 de 3 sensores"
                              className="text-slate-500"
                            >
                              N/I
                            </span>
                          )}
                        </td>
                        <td className="px-3 py-2.5">
                          <span
                            className={`inline-block px-2 py-0.5 rounded-full text-[11px] font-semibold border ${alertBadge}`}
                          >
                            {alertText}
                          </span>
                        </td>
                        <td className="px-3 py-2.5">
                          <span className="font-semibold text-slate-200">
                            {fault?.label ||
                              row.predicted_label ||
                              row.predicted_class ||
                              'En espera IA'}
                          </span>
                          {row.confidence !== null && (
                            <span className="ml-1.5 font-mono text-[11px] text-sky-300">
                              ({formatNumber(row.confidence, 0)}%)
                            </span>
                          )}
                        </td>
                        <td className="px-3 py-2.5 font-mono text-slate-200 whitespace-nowrap">
                          {row.health_score !== null
                            ? `${formatNumber(row.health_score, 1)} %`
                            : '—'}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {/* Pagination Footer */}
            <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-400">
              <span>
                Página <strong className="text-slate-200">{page}</strong> de{' '}
                <strong className="text-slate-200">{totalPages}</strong> ({total} registros)
              </span>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={page <= 1 || loading}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 disabled:opacity-40 border border-slate-700 text-slate-200 cursor-pointer"
                >
                  <ChevronLeft className="w-4 h-4" /> Anterior
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages || loading}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 disabled:opacity-40 border border-slate-700 text-slate-200 cursor-pointer"
                >
                  Siguiente <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          </section>
        </>
      )}
    </div>
  );
};
