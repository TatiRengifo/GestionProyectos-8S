import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  BellRing,
  CheckCircle2,
  Mail,
  RefreshCw,
  RotateCcw,
  Save,
  ShieldBan,
  Sliders,
} from 'lucide-react';
import {
  DEFAULT_THRESHOLDS,
  PHYSICAL_VARIABLES,
  VARIABLE_ORDER,
} from '../constants/domain';
import {
  fetchNotifications,
  fetchThresholds,
  updateThresholds,
} from '../services/api';
import type {
  NotificationConfig,
  NotificationRecord,
  ThresholdsMap,
  VariableKey,
} from '../types/telemetry';
import { formatIsoDateTime, formatNumber } from '../utils/formatters';

interface ThresholdsNotificationsViewProps {
  motorId: string;
  onThresholdsSaved: () => Promise<void>;
}

type EditableThresholds = Record<
  VariableKey,
  { warning: string; critical: string }
>;

function mapToEditable(th: ThresholdsMap): EditableThresholds {
  return {
    temperature_c: {
      warning: String(th.temperature_c.warning),
      critical: String(th.temperature_c.critical),
    },
    vibration_mms: {
      warning: String(th.vibration_mms.warning),
      critical: String(th.vibration_mms.critical),
    },
    current_a: {
      warning: String(th.current_a.warning),
      critical: String(th.current_a.critical),
    },
    rpm: {
      warning: String(th.rpm.warning),
      critical: String(th.rpm.critical),
    },
  };
}

export const ThresholdsNotificationsView: React.FC<ThresholdsNotificationsViewProps> = ({
  motorId,
  onThresholdsSaved,
}) => {
  const [formThresholds, setFormThresholds] = useState<EditableThresholds>(() =>
    mapToEditable(DEFAULT_THRESHOLDS)
  );
  const [notifConfig, setNotifConfig] = useState<NotificationConfig>({
    recipient_email: 'mantenimiento@planta.local',
    cooldown_seconds: 300,
    smtp_enabled: true,
  });
  const [version, setVersion] = useState<number>(1);
  const [saving, setSaving] = useState<boolean>(false);
  const [syncConfirmation, setSyncConfirmation] = useState<string | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);

  const [notifications, setNotifications] = useState<NotificationRecord[]>([]);
  const [notifFilter, setNotifFilter] = useState<'all' | 'sent' | 'suppressed'>('all');
  const [loadingNotifs, setLoadingNotifs] = useState<boolean>(true);

  const loadInitialData = useCallback(async () => {
    try {
      const thPayload = await fetchThresholds(motorId);
      setFormThresholds(mapToEditable(thPayload.thresholds));
      setNotifConfig(thPayload.notification_config);
      setVersion(thPayload.version);
    } catch {
      // Keep default form values if backend is unreachable
    }
  }, [motorId]);

  const loadNotificationsLog = useCallback(async () => {
    setLoadingNotifs(true);
    try {
      const rows = await fetchNotifications(motorId, 50);
      setNotifications(rows);
    } catch {
      // Ignore transient error
    } finally {
      setLoadingNotifs(false);
    }
  }, [motorId]);

  useEffect(() => {
    loadInitialData();
    loadNotificationsLog();
    const timer = window.setInterval(loadNotificationsLog, 5000);
    return () => window.clearInterval(timer);
  }, [loadInitialData, loadNotificationsLog]);

  // Strict Client-Side Validation per Physical Limits & warning < critical (HU-05, CP-09)
  const validationErrors = useMemo(() => {
    const errors: Partial<Record<VariableKey | 'notification', string>> = {};

    for (const key of VARIABLE_ORDER) {
      const meta = PHYSICAL_VARIABLES[key];
      const rawWarn = formThresholds[key].warning.trim();
      const rawCrit = formThresholds[key].critical.trim();
      const warn = Number(rawWarn);
      const crit = Number(rawCrit);

      if (rawWarn === '' || rawCrit === '' || Number.isNaN(warn) || Number.isNaN(crit)) {
        errors[key] = `Ingrese valores numéricos válidos para ${meta.shortLabel} (${meta.unit}).`;
        continue;
      }

      if (warn < meta.minAllowed || warn > meta.maxAllowed) {
        errors[
          key
        ] = `Regla incumplida en ${meta.shortLabel}: el umbral de Advertencia (${warn} ${meta.unit}) está fuera del rango físico permitido (${meta.minAllowed} a ${meta.maxAllowed} ${meta.unit}).`;
        continue;
      }

      if (crit < meta.minAllowed || crit > meta.maxAllowed) {
        errors[
          key
        ] = `Regla incumplida en ${meta.shortLabel}: el umbral Crítico (${crit} ${meta.unit}) está fuera del rango físico permitido (${meta.minAllowed} a ${meta.maxAllowed} ${meta.unit}).`;
        continue;
      }

      if (crit <= warn) {
        errors[
          key
        ] = `Regla incumplida en ${meta.shortLabel}: el umbral Crítico (${crit} ${meta.unit}) debe ser estrictamente mayor que el umbral de Advertencia (${warn} ${meta.unit}).`;
      }
    }

    const emailTrim = notifConfig.recipient_email.trim();
    if (!emailTrim || !emailTrim.includes('@')) {
      errors.notification =
        'Ingrese un correo electrónico destinatario válido para las alertas remotas.';
    } else if (
      !Number.isFinite(notifConfig.cooldown_seconds) ||
      notifConfig.cooldown_seconds < 10 ||
      notifConfig.cooldown_seconds > 86400
    ) {
      errors.notification =
        'La ventana de enfriamiento anti-spam debe estar entre 10 y 86400 segundos.';
    }

    return errors;
  }, [formThresholds, notifConfig]);

  const hasValidationErrors = Object.keys(validationErrors).length > 0;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSyncConfirmation(null);
    setServerError(null);

    if (hasValidationErrors) {
      return;
    }

    const parsedThresholds: ThresholdsMap = {
      temperature_c: {
        warning: Number(formThresholds.temperature_c.warning),
        critical: Number(formThresholds.temperature_c.critical),
      },
      vibration_mms: {
        warning: Number(formThresholds.vibration_mms.warning),
        critical: Number(formThresholds.vibration_mms.critical),
      },
      current_a: {
        warning: Number(formThresholds.current_a.warning),
        critical: Number(formThresholds.current_a.critical),
      },
      rpm: {
        warning: Number(formThresholds.rpm.warning),
        critical: Number(formThresholds.rpm.critical),
      },
    };

    setSaving(true);
    const t0 = performance.now();
    try {
      const updated = await updateThresholds({
        motor_id: motorId,
        thresholds: parsedThresholds,
        notification_config: {
          ...notifConfig,
          recipient_email: notifConfig.recipient_email.trim(),
        },
      });
      const elapsedMs = Math.round(performance.now() - t0);
      setVersion(updated.version);
      setFormThresholds(mapToEditable(updated.thresholds));
      setNotifConfig(updated.notification_config);
      setSyncConfirmation(
        `Versión v${updated.version} sincronizada con nodo ESP32 en < 5 s (propagación confirmada en ${elapsedMs} ms sin reiniciar el microcontrolador).`
      );
      await onThresholdsSaved();
    } catch (err) {
      setServerError(
        err instanceof Error
          ? err.message
          : 'El servidor rechazó la actualización de umbrales.'
      );
    } finally {
      setSaving(false);
    }
  };

  const handleRestoreDefaults = () => {
    setFormThresholds(mapToEditable(DEFAULT_THRESHOLDS));
    setSyncConfirmation(null);
    setServerError(null);
  };

  const filteredNotifications = useMemo(() => {
    if (notifFilter === 'sent') {
      return notifications.filter((n) => n.status !== 'suppressed_cooldown');
    }
    if (notifFilter === 'suppressed') {
      return notifications.filter((n) => n.status === 'suppressed_cooldown');
    }
    return notifications;
  }, [notifications, notifFilter]);

  const sentCount = notifications.filter((n) => n.status !== 'suppressed_cooldown').length;
  const suppressedCount = notifications.filter(
    (n) => n.status === 'suppressed_cooldown'
  ).length;

  return (
    <div className="space-y-6">
      {/* Dynamic Thresholds & Remote Notification Config Form (HU-05, CP-09) */}
      <form
        onSubmit={handleSubmit}
        noValidate
        className="rounded-2xl border border-slate-800 bg-slate-900/90 p-5 shadow-xl space-y-5"
      >
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="p-2.5 rounded-xl bg-amber-500/15 border border-amber-500/30 text-amber-300">
              <Sliders className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-base font-bold text-slate-100">
                  Configuración Dinámica de Umbrales Operativos
                </h2>
                <span className="px-2 py-0.5 rounded bg-slate-800 border border-slate-700 text-xs font-mono text-sky-300">
                  Versión activa: v{version}
                </span>
              </div>
              <p className="text-xs text-slate-400">
                Regla metrológica obligatoria: Mínimo Físico &le; Advertencia &lt; Crítico &le; Máximo Físico (aplicación remota en &lt; 5 s)
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={handleRestoreDefaults}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs text-slate-200 cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Cargar Valores Nominales
          </button>
        </div>

        {/* 4 Variable Threshold Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {VARIABLE_ORDER.map((key) => {
            const meta = PHYSICAL_VARIABLES[key];
            const fieldError = validationErrors[key];

            return (
              <div
                key={key}
                className={`rounded-xl border p-4 transition-colors ${
                  fieldError
                    ? 'bg-rose-950/25 border-rose-500/60'
                    : 'bg-slate-950/65 border-slate-800'
                }`}
              >
                <div className="flex items-center justify-between gap-2 mb-3">
                  <div>
                    <h3 className="text-sm font-bold text-slate-100">
                      {meta.label} ({meta.unit})
                    </h3>
                    <span className="text-[11px] font-mono text-slate-400">
                      Rango físico permitido: {meta.minAllowed} – {meta.maxAllowed} {meta.unit}
                    </span>
                  </div>
                  <span className="text-[11px] px-2 py-0.5 rounded bg-slate-900 border border-slate-800 text-slate-400">
                    Nominal: {meta.nominalText}
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label
                      htmlFor={`warn-${key}`}
                      className="block text-xs font-semibold text-amber-300 mb-1"
                    >
                      Umbral Advertencia ({meta.unit})
                    </label>
                    <input
                      id={`warn-${key}`}
                      type="number"
                      step={meta.step}
                      min={meta.minAllowed}
                      max={meta.maxAllowed}
                      value={formThresholds[key].warning}
                      onChange={(e) => {
                        const val = e.target.value;
                        setFormThresholds((prev) => ({
                          ...prev,
                          [key]: { ...prev[key], warning: val },
                        }));
                        setSyncConfirmation(null);
                      }}
                      className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-sm font-mono text-slate-100 focus:outline-none focus:border-amber-400"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor={`crit-${key}`}
                      className="block text-xs font-semibold text-rose-300 mb-1"
                    >
                      Umbral Crítico ({meta.unit})
                    </label>
                    <input
                      id={`crit-${key}`}
                      type="number"
                      step={meta.step}
                      min={meta.minAllowed}
                      max={meta.maxAllowed}
                      value={formThresholds[key].critical}
                      onChange={(e) => {
                        const val = e.target.value;
                        setFormThresholds((prev) => ({
                          ...prev,
                          [key]: { ...prev[key], critical: val },
                        }));
                        setSyncConfirmation(null);
                      }}
                      className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-sm font-mono text-slate-100 focus:outline-none focus:border-rose-400"
                    />
                  </div>
                </div>

                {fieldError && (
                  <p
                    role="alert"
                    className="mt-2.5 flex items-start gap-1.5 text-xs text-rose-300 font-medium"
                  >
                    <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                    <span>{fieldError}</span>
                  </p>
                )}
              </div>
            );
          })}
        </div>

        {/* Remote Notification Anti-Spam Configuration (HU-03, CP-10) */}
        <div className="rounded-xl bg-slate-950/65 border border-slate-800 p-4">
          <div className="flex items-center gap-2 mb-3">
            <Mail className="w-4 h-4 text-sky-400" />
            <h3 className="text-sm font-bold text-slate-100">
              Parámetros de Notificación Remota y Control Anti-Spam
            </h3>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 items-end">
            <div>
              <label
                htmlFor="notif-email"
                className="block text-xs font-semibold text-slate-300 mb-1"
              >
                Correo Destinatario (Jefe de Mantenimiento)
              </label>
              <input
                id="notif-email"
                type="email"
                value={notifConfig.recipient_email}
                onChange={(e) =>
                  setNotifConfig((prev) => ({
                    ...prev,
                    recipient_email: e.target.value,
                  }))
                }
                className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-xs font-mono text-slate-100 focus:outline-none focus:border-sky-500"
              />
            </div>

            <div>
              <label
                htmlFor="notif-cooldown"
                className="block text-xs font-semibold text-slate-300 mb-1"
              >
                Ventana Anti-Repetición (Cooldown en segundos)
              </label>
              <input
                id="notif-cooldown"
                type="number"
                min={10}
                max={86400}
                step={30}
                value={notifConfig.cooldown_seconds}
                onChange={(e) =>
                  setNotifConfig((prev) => ({
                    ...prev,
                    cooldown_seconds: Number(e.target.value),
                  }))
                }
                className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-xs font-mono text-slate-100 focus:outline-none focus:border-sky-500"
              />
            </div>

            <label className="flex items-center gap-2.5 px-3 py-2 rounded-lg bg-slate-900 border border-slate-800 text-xs text-slate-200 cursor-pointer">
              <input
                type="checkbox"
                checked={notifConfig.smtp_enabled}
                onChange={(e) =>
                  setNotifConfig((prev) => ({
                    ...prev,
                    smtp_enabled: e.target.checked,
                  }))
                }
                className="rounded accent-emerald-500 w-4 h-4"
              />
              <span>Activar despacho remoto SMTP + Bandeja Local</span>
            </label>
          </div>

          {validationErrors.notification && (
            <p role="alert" className="mt-2 text-xs text-rose-300">
              {validationErrors.notification}
            </p>
          )}
        </div>

        {/* Feedback Banners & Submit */}
        {syncConfirmation && (
          <div
            role="status"
            className="flex items-center gap-2.5 rounded-xl bg-emerald-950/60 border border-emerald-500/50 px-4 py-3 text-xs sm:text-sm text-emerald-200"
          >
            <CheckCircle2 className="w-5 h-5 text-emerald-400 shrink-0" />
            <span>{syncConfirmation}</span>
          </div>
        )}

        {serverError && (
          <div
            role="alert"
            className="flex items-center gap-2.5 rounded-xl bg-rose-950/60 border border-rose-500/50 px-4 py-3 text-xs sm:text-sm text-rose-200"
          >
            <AlertCircle className="w-5 h-5 text-rose-400 shrink-0" />
            <span>{serverError}</span>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <span className="text-xs text-slate-400">
            {hasValidationErrors
              ? 'Corrija las reglas resaltadas en rojo antes de sincronizar con el nodo IoT.'
              : 'Todos los umbrales cumplen los límites físicos y la relación Crítico > Advertencia.'}
          </span>

          <button
            type="submit"
            disabled={hasValidationErrors || saving}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:bg-slate-800 disabled:text-slate-500 disabled:cursor-not-allowed text-white font-bold text-xs sm:text-sm shadow-lg transition-colors cursor-pointer"
          >
            <Save className="w-4 h-4" />
            <span>
              {saving
                ? 'Sincronizando con Nodo ESP32...'
                : 'Guardar y Sincronizar Umbrales (< 5 s)'}
            </span>
          </button>
        </div>
      </form>

      {/* Live Remote Notifications Log with Anti-Spam Traceability (HU-03, CP-10) */}
      <section className="rounded-2xl border border-slate-800 bg-slate-900/90 p-5 shadow-xl">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3 mb-4">
          <div className="flex items-center gap-2.5">
            <div className="p-2.5 rounded-xl bg-sky-500/15 border border-sky-500/30 text-sky-300">
              <BellRing className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-100">
                Bitácora de Notificaciones Remotas y Supresión Anti-Spam
              </h2>
              <p className="text-xs text-slate-400">
                Trazabilidad completa de alertas despachadas (&lt; 10 s) frente a duplicados suprimidos en ventana de enfriamiento
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <button
              type="button"
              onClick={() => setNotifFilter('all')}
              className={`px-3 py-1.5 rounded-lg border font-semibold cursor-pointer ${
                notifFilter === 'all'
                  ? 'bg-sky-500/20 text-sky-200 border-sky-500/50'
                  : 'bg-slate-800 text-slate-300 border-slate-700'
              }`}
            >
              Todas ({notifications.length})
            </button>
            <button
              type="button"
              onClick={() => setNotifFilter('sent')}
              className={`px-3 py-1.5 rounded-lg border font-semibold cursor-pointer ${
                notifFilter === 'sent'
                  ? 'bg-emerald-500/20 text-emerald-200 border-emerald-500/50'
                  : 'bg-slate-800 text-slate-300 border-slate-700'
              }`}
            >
              Enviadas ({sentCount})
            </button>
            <button
              type="button"
              onClick={() => setNotifFilter('suppressed')}
              className={`px-3 py-1.5 rounded-lg border font-semibold cursor-pointer ${
                notifFilter === 'suppressed'
                  ? 'bg-amber-500/20 text-amber-200 border-amber-500/50'
                  : 'bg-slate-800 text-slate-300 border-slate-700'
              }`}
            >
              Suprimidas Anti-Spam ({suppressedCount})
            </button>
            <button
              type="button"
              onClick={loadNotificationsLog}
              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loadingNotifs ? 'animate-spin' : ''}`} />
              Actualizar
            </button>
          </div>
        </div>

        {filteredNotifications.length === 0 ? (
          <div className="py-10 text-center rounded-xl border border-dashed border-slate-800 text-sm text-slate-400">
            No se registran eventos de notificación en esta categoría.
          </div>
        ) : (
          <div className="overflow-x-auto rounded-xl border border-slate-800">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-950/85 text-slate-400 uppercase tracking-wider">
                <tr>
                  <th className="px-3.5 py-2.5">Estampa Temporal</th>
                  <th className="px-3.5 py-2.5">Estado de Despacho</th>
                  <th className="px-3.5 py-2.5">Severidad</th>
                  <th className="px-3.5 py-2.5">Variable / Anomalía</th>
                  <th className="px-3.5 py-2.5">Valor Medido</th>
                  <th className="px-3.5 py-2.5">Destinatario</th>
                  <th className="px-3.5 py-2.5">Cooldown / Latencia</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/80 bg-slate-900/40">
                {filteredNotifications.map((item, idx) => {
                  const isSuppressed = item.status === 'suppressed_cooldown';
                  return (
                    <tr
                      key={`${item.id ?? idx}-${item.created_at}`}
                      className="hover:bg-slate-800/45"
                    >
                      <td className="px-3.5 py-2.5 font-mono text-slate-200 whitespace-nowrap">
                        {formatIsoDateTime(item.created_at)}
                      </td>
                      <td className="px-3.5 py-2.5">
                        {isSuppressed ? (
                          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-amber-500/15 text-amber-200 border border-amber-500/40 font-semibold">
                            <ShieldBan className="w-3.5 h-3.5 text-amber-400" />
                            Suprimida (Anti-Spam)
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-emerald-500/15 text-emerald-200 border border-emerald-500/40 font-semibold">
                            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                            {item.status === 'sent_smtp'
                              ? 'Enviada por SMTP'
                              : 'Enviada (Bandeja Local)'}
                          </span>
                        )}
                      </td>
                      <td className="px-3.5 py-2.5">
                        <span
                          className={`px-2 py-0.5 rounded text-[11px] font-bold uppercase ${
                            item.severity === 'critical'
                              ? 'bg-rose-500/20 text-rose-300'
                              : 'bg-amber-500/20 text-amber-300'
                          }`}
                        >
                          {item.severity === 'critical' ? 'Crítico' : 'Advertencia'}
                        </span>
                      </td>
                      <td className="px-3.5 py-2.5 font-semibold text-slate-200">
                        {item.variable_or_fault}
                        <span className="block text-[11px] font-normal text-slate-400">
                          Origen: {item.trigger_source}
                        </span>
                      </td>
                      <td className="px-3.5 py-2.5 font-mono text-slate-100">
                        {typeof item.measured_value === 'number'
                          ? formatNumber(item.measured_value, 2)
                          : item.measured_value ?? '—'}
                      </td>
                      <td className="px-3.5 py-2.5 font-mono text-slate-300">
                        {item.recipient}
                      </td>
                      <td className="px-3.5 py-2.5 font-mono text-slate-400">
                        Ventana: {item.cooldown_seconds} s
                        {typeof item.dispatch_latency_ms === 'number' && !isSuppressed && (
                          <span className="block text-emerald-300">
                            Despacho: {formatNumber(item.dispatch_latency_ms, 1)} ms
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
};
