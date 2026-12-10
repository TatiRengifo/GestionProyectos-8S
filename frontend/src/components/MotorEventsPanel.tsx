import React, { useMemo, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  BrainCircuit,
  ClipboardList,
  Flame,
  OctagonPause,
  RefreshCw,
  WifiOff,
} from 'lucide-react';
import type { MotorEventRecord } from '../types/telemetry';
import { formatIsoDateTime, formatNumber } from '../utils/formatters';

interface MotorEventsPanelProps {
  events: MotorEventRecord[];
  compact?: boolean;
  onRefresh?: () => Promise<void>;
  onViewAll?: () => void;
}

type EventFilterCategory =
  | 'all'
  | 'parada'
  | 'temperatura'
  | 'vibracion'
  | 'ia'
  | 'comunicacion';

function classifyEventCategory(ev: MotorEventRecord): EventFilterCategory {
  const t = `${ev.event_type} ${ev.sensor ?? ''} ${ev.title}`.toLowerCase();
  if (t.includes('parada') || t.includes('stop') || t.includes('0 rpm') || t.includes('rpm')) {
    return 'parada';
  }
  if (t.includes('temp') || t.includes('termic') || t.includes('térmic') || t.includes('ds18b20')) {
    return 'temperatura';
  }
  if (t.includes('vib') || t.includes('adxl')) {
    return 'vibracion';
  }
  if (t.includes('ia') || t.includes('ai') || t.includes('anomal') || t.includes('predic')) {
    return 'ia';
  }
  if (t.includes('comm') || t.includes('desconex') || t.includes('conect') || t.includes('esp32') || t.includes('mqtt')) {
    return 'comunicacion';
  }
  return 'all';
}

function eventIconAndBadge(ev: MotorEventRecord) {
  const cat = classifyEventCategory(ev);
  const sev = ev.severity.toLowerCase();

  const badge =
    sev === 'critical' || sev === 'critico' || sev === 'crítico'
      ? 'bg-rose-500/20 text-rose-200 border-rose-500/50'
      : sev === 'warning' || sev === 'advertencia'
      ? 'bg-amber-500/20 text-amber-200 border-amber-500/50'
      : 'bg-sky-500/15 text-sky-200 border-sky-500/40';

  const sevText =
    sev === 'critical' || sev === 'critico' || sev === 'crítico'
      ? 'Crítico'
      : sev === 'warning' || sev === 'advertencia'
      ? 'Advertencia'
      : 'Evento';

  const icon =
    cat === 'parada' ? (
      <OctagonPause className="w-4 h-4 text-amber-300 shrink-0" />
    ) : cat === 'temperatura' ? (
      <Flame className="w-4 h-4 text-orange-400 shrink-0" />
    ) : cat === 'vibracion' ? (
      <Activity className="w-4 h-4 text-sky-300 shrink-0" />
    ) : cat === 'ia' ? (
      <BrainCircuit className="w-4 h-4 text-indigo-300 shrink-0" />
    ) : cat === 'comunicacion' ? (
      <WifiOff className="w-4 h-4 text-rose-300 shrink-0" />
    ) : (
      <AlertTriangle className="w-4 h-4 text-amber-300 shrink-0" />
    );

  return { badge, sevText, icon };
}

export const MotorEventsPanel: React.FC<MotorEventsPanelProps> = ({
  events,
  compact = false,
  onRefresh,
  onViewAll,
}) => {
  const [filterCat, setFilterCat] = useState<EventFilterCategory>('all');
  const [refreshing, setRefreshing] = useState(false);

  const filtered = useMemo(() => {
    const base =
      filterCat === 'all'
        ? events
        : events.filter((e) => classifyEventCategory(e) === filterCat);
    return compact ? base.slice(0, 6) : base;
  }, [compact, events, filterCat]);

  const handleRefresh = async () => {
    if (!onRefresh) return;
    setRefreshing(true);
    try {
      await onRefresh();
    } finally {
      setRefreshing(false);
    }
  };

  return (
    <section
      aria-label="Historial de Eventos Operativos del Motor"
      className="rounded-2xl border border-slate-800 bg-slate-900/90 p-5 shadow-xl space-y-4"
    >
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="p-2 rounded-xl bg-amber-500/15 border border-amber-500/30 text-amber-300">
            <ClipboardList className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base font-bold text-slate-100">
              Historial de Eventos Operativos del Motor (`motor_events`)
            </h2>
            <p className="text-xs text-slate-400">
              Registro automático de paradas (0 RPM), aumentos térmicos, alertas de vibración, anomalías IA y desconexiones ESP32
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          {!compact && (
            <>
              {(
                [
                  { id: 'all', label: 'Todos' },
                  { id: 'parada', label: 'Paradas / RPM' },
                  { id: 'temperatura', label: 'Térmicos' },
                  { id: 'vibracion', label: 'Vibración' },
                  { id: 'ia', label: 'Anomalías IA' },
                  { id: 'comunicacion', label: 'ESP32 / Red' },
                ] as { id: EventFilterCategory; label: string }[]
              ).map((cat) => (
                <button
                  key={cat.id}
                  type="button"
                  onClick={() => setFilterCat(cat.id)}
                  className={`px-2.5 py-1.5 rounded-lg border font-semibold cursor-pointer ${
                    filterCat === cat.id
                      ? 'bg-sky-500/20 text-sky-200 border-sky-500/50'
                      : 'bg-slate-800 text-slate-300 border-slate-700 hover:bg-slate-700'
                  }`}
                >
                  {cat.label}
                </button>
              ))}
            </>
          )}

          {onRefresh && (
            <button
              type="button"
              onClick={handleRefresh}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
              <span>Actualizar</span>
            </button>
          )}

          {compact && onViewAll && (
            <button
              type="button"
              onClick={onViewAll}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-sky-300 font-semibold cursor-pointer"
            >
              <span>Ver bitácora completa ({events.length})</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          )}
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="py-8 text-center rounded-xl border border-dashed border-slate-800 text-xs sm:text-sm text-slate-400">
          Sin eventos operativos anómalos registrados en la ventana actual.
        </div>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-800">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-950/85 text-slate-400 uppercase tracking-wider">
              <tr>
                <th className="px-3.5 py-2.5">Fecha / Hora</th>
                <th className="px-3.5 py-2.5">Severidad</th>
                <th className="px-3.5 py-2.5">Sensor / Origen</th>
                <th className="px-3.5 py-2.5">Evento</th>
                <th className="px-3.5 py-2.5">Valor</th>
                <th className="px-3.5 py-2.5">Detalle Técnico</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80 bg-slate-900/45">
              {filtered.map((ev) => {
                const { badge, sevText, icon } = eventIconAndBadge(ev);
                return (
                  <tr key={String(ev.id)} className="hover:bg-slate-800/45">
                    <td className="px-3.5 py-2.5 font-mono text-slate-200 whitespace-nowrap">
                      {formatIsoDateTime(ev.timestamp)}
                    </td>
                    <td className="px-3.5 py-2.5">
                      <span
                        className={`inline-block px-2 py-0.5 rounded-full text-[11px] font-semibold border ${badge}`}
                      >
                        {sevText}
                      </span>
                    </td>
                    <td className="px-3.5 py-2.5 font-mono text-slate-300">
                      {ev.sensor || 'ESP32'}
                    </td>
                    <td className="px-3.5 py-2.5">
                      <div className="flex items-center gap-2 font-semibold text-slate-100">
                        {icon}
                        <span>{ev.title}</span>
                      </div>
                    </td>
                    <td className="px-3.5 py-2.5 font-mono text-slate-200 whitespace-nowrap">
                      {typeof ev.measured_value === 'number'
                        ? `${formatNumber(ev.measured_value, 2)}${
                            ev.unit ? ` ${ev.unit}` : ''
                          }`
                        : ev.measured_value
                        ? `${ev.measured_value}${ev.unit ? ` ${ev.unit}` : ''}`
                        : '—'}
                    </td>
                    <td className="px-3.5 py-2.5 text-slate-300 max-w-md">
                      {ev.description}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
};
