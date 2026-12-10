import React from 'react';
import { Bell, BellOff, Lightbulb, ShieldCheck, ShieldOff } from 'lucide-react';
import type { LocalAlarmStatus } from '../types/telemetry';

interface LocalAlarmMirrorProps {
  localStatus?: LocalAlarmStatus;
  dataAvailable: boolean;
}

export const LocalAlarmMirror: React.FC<LocalAlarmMirrorProps> = ({
  localStatus,
  dataAvailable,
}) => {
  const led = dataAvailable ? localStatus?.led_color ?? 'verde' : null;
  const buzzerActive = dataAvailable ? Boolean(localStatus?.buzzer_active) : false;
  const relayCutoff = dataAvailable ? Boolean(localStatus?.relay_cutoff) : false;

  const ledLabel = !dataAvailable
    ? 'Sin lectura en vivo (Nodo autónomo en piso)'
    : led === 'rojo'
    ? 'Rojo — Crítico'
    : led === 'amarillo'
    ? 'Amarillo — Advertencia'
    : 'Verde — Normal';

  return (
    <section
      aria-label="Espejo de Alarma Física Local en Tablero ESP32"
      className="rounded-2xl border border-slate-800 bg-slate-900/85 p-4 shadow-lg"
    >
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3.5">
        <div className="flex items-center gap-2.5">
          <div className="p-2 rounded-lg bg-slate-800 border border-slate-700 text-amber-300">
            <Lightbulb className="w-4 h-4" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-slate-100 tracking-wide uppercase">
              Espejo de Alarma Física Local (Tablero Nodo ESP32)
            </h2>
            <p className="text-xs text-slate-400">
              Respuesta autónoma en planta &lt; 2 s independiente de la red Wi-Fi
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {/* 1. Baliza LED Física */}
          <div className="flex items-center justify-between gap-3 px-3.5 py-2.5 rounded-xl bg-slate-950/70 border border-slate-800">
            <div>
              <span className="block text-[11px] uppercase tracking-wider text-slate-400">
                Baliza Luminosa LED
              </span>
              <span
                className={`text-xs font-bold ${
                  !dataAvailable
                    ? 'text-slate-400'
                    : led === 'rojo'
                    ? 'text-rose-300'
                    : led === 'amarillo'
                    ? 'text-amber-300'
                    : 'text-emerald-300'
                }`}
              >
                {ledLabel}
              </span>
            </div>
            {/* 3-lamp industrial stack */}
            <div className="flex items-center gap-1.5 px-2 py-1 rounded-lg bg-slate-900 border border-slate-800">
              <span
                title="LED Verde — Normal"
                className={`w-3.5 h-3.5 rounded-full transition-all ${
                  led === 'verde'
                    ? 'bg-emerald-400 shadow-[0_0_12px_#10b981] ring-2 ring-emerald-300/60'
                    : 'bg-emerald-950/60 border border-emerald-900/50 opacity-35'
                }`}
              />
              <span
                title="LED Amarillo — Advertencia"
                className={`w-3.5 h-3.5 rounded-full transition-all ${
                  led === 'amarillo'
                    ? 'bg-amber-400 shadow-[0_0_12px_#f59e0b] ring-2 ring-amber-200/60 animate-pulse'
                    : 'bg-amber-950/60 border border-amber-900/50 opacity-35'
                }`}
              />
              <span
                title="LED Rojo — Crítico"
                className={`w-3.5 h-3.5 rounded-full transition-all ${
                  led === 'rojo'
                    ? 'bg-rose-500 shadow-[0_0_14px_#f43f5e] ring-2 ring-rose-300/70 animate-pulse-fast'
                    : 'bg-rose-950/60 border border-rose-900/50 opacity-35'
                }`}
              />
            </div>
          </div>

          {/* 2. Buzzer Sonoro */}
          <div
            className={`flex items-center justify-between gap-3 px-3.5 py-2.5 rounded-xl border transition-colors ${
              buzzerActive
                ? 'bg-rose-950/50 border-rose-500/50 text-rose-200'
                : 'bg-slate-950/70 border-slate-800 text-slate-300'
            }`}
          >
            <div>
              <span className="block text-[11px] uppercase tracking-wider text-slate-400">
                Buzzer Sonoro Local
              </span>
              <span className="text-xs font-bold">
                {!dataAvailable
                  ? 'Dato no disponible'
                  : buzzerActive
                  ? 'Buzzer Sonoro Activo (85 dB)'
                  : 'Buzzer Sonoro Inactivo'}
              </span>
            </div>
            {buzzerActive ? (
              <Bell className="w-5 h-5 text-rose-400 animate-bounce shrink-0" />
            ) : (
              <BellOff className="w-5 h-5 text-slate-500 shrink-0" />
            )}
          </div>

          {/* 3. Relé de Protección */}
          <div
            className={`flex items-center justify-between gap-3 px-3.5 py-2.5 rounded-xl border transition-colors ${
              relayCutoff
                ? 'bg-rose-950/50 border-rose-500/50 text-rose-200'
                : 'bg-slate-950/70 border-slate-800 text-slate-300'
            }`}
          >
            <div>
              <span className="block text-[11px] uppercase tracking-wider text-slate-400">
                Relé de Protección
              </span>
              <span className="text-xs font-bold">
                {!dataAvailable
                  ? 'Dato no disponible'
                  : relayCutoff
                  ? 'Disparo de Corte Activo'
                  : 'Contacto Cerrado — Normal'}
              </span>
            </div>
            {relayCutoff ? (
              <ShieldOff className="w-5 h-5 text-rose-400 animate-pulse shrink-0" />
            ) : (
              <ShieldCheck className="w-5 h-5 text-emerald-400 shrink-0" />
            )}
          </div>
        </div>
      </div>
    </section>
  );
};
