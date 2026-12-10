import React from 'react';
import {
  AlertOctagon,
  BrainCircuit,
  CheckCircle2,
  Clock,
  HelpCircle,
  OctagonPause,
  ShieldAlert,
  ShieldCheck,
  Wrench,
} from 'lucide-react';
import { FAULT_CLASSES, FAULT_CLASS_ORDER, getFaultMeta } from '../constants/domain';
import type {
  FaultClassId,
  PredictionResult,
  SensorStatusMap,
} from '../types/telemetry';
import { formatNumber } from '../utils/formatters';

interface AiDiagnosticCardProps {
  prediction: PredictionResult | null;
  dataAvailable: boolean;
  sensorStatus?: SensorStatusMap;
}

export const AiDiagnosticCard: React.FC<AiDiagnosticCardProps> = ({
  prediction,
  dataAvailable,
  sensorStatus,
}) => {
  // CRITICAL Section 7 Anti-Fabrication Rule:
  // Only render probabilities and fault classification when a validated model
  // explicitly returned status === 'ok' with non-null predicted_class AND probabilities.
  const isPredictionValid =
    dataAvailable &&
    prediction !== null &&
    prediction.status === 'ok' &&
    prediction.model_validated !== false &&
    prediction.predicted_class !== null &&
    prediction.predicted_class !== undefined &&
    prediction.probabilities !== null &&
    prediction.probabilities !== undefined;

  const isMotorStoppedClass =
    isPredictionValid &&
    (prediction?.predicted_class === 'motor_detenido' ||
      prediction?.condition === 'motor_detenido');

  const faultMeta = isPredictionValid
    ? getFaultMeta(prediction?.predicted_class)
    : null;

  const displayLabel = !isPredictionValid
    ? prediction?.diagnostic_status ||
      'Esperando lecturas completas (Temp + Vib + RPM) o modelo IA validado'
    : isMotorStoppedClass
    ? prediction?.predicted_label || 'Motor Detenido (0 RPM · Sin Falla Mecánica)'
    : faultMeta?.label ||
      prediction?.predicted_label ||
      String(prediction?.predicted_class);

  const confidence =
    isPredictionValid && typeof prediction?.confidence === 'number'
      ? prediction.confidence
      : null;

  const honestUnavailableReason = !dataAvailable
    ? 'Pérdida de comunicación con el nodo ESP32: no se calculan ni inventan probabilidades sin telemetría MQTT vigente.'
    : prediction?.detail ||
      prediction?.diagnostic_status ||
      'El diagnóstico predictivo requiere lecturas simultáneas vigentes de los 3 sensores (DS18B20 + ADXL345 + HALL) y un modelo entrenado y validado.';

  const recommendation = !isPredictionValid
    ? honestUnavailableReason
    : prediction?.recommendation ||
      faultMeta?.recommendation ||
      'Mantener rutina estándar de inspección preventiva; parámetros dentro de banda nominal.';

  const hasAnomalyFlag =
    isPredictionValid && typeof prediction?.is_anomaly === 'boolean';

  return (
    <section
      aria-label="Diagnóstico Predictivo por Inteligencia Artificial"
      className="rounded-2xl border border-slate-800 bg-slate-900/90 p-5 flex flex-col justify-between shadow-xl"
    >
      <div>
        {/* Card Header */}
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="p-2.5 rounded-xl bg-indigo-500/15 border border-indigo-400/30 text-indigo-300">
              <BrainCircuit className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-100">
                Diagnóstico Predictivo e Identificación de Anomalías (IA)
              </h2>
              <p className="text-xs text-slate-400">
                Modelo multivariable validado sobre sensores reales DS18B20 + ADXL345 + HALL
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {isPredictionValid && prediction?.model_mode && (
              <span className="px-2 py-1 rounded-lg bg-indigo-950/60 border border-indigo-500/30 text-[11px] font-mono text-indigo-200">
                {prediction.model_mode === '3_sensors_mqtt'
                  ? 'Modelo 3 Sensores MQTT'
                  : prediction.model_mode}
              </span>
            )}
            {typeof prediction?.inference_latency_ms === 'number' &&
              isPredictionValid && (
                <span
                  title="Tiempo de respuesta del servicio de inferencia (meta < 300 ms)"
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-800 border border-slate-700 text-[11px] font-mono text-slate-300"
                >
                  <Clock className="w-3 h-3 text-sky-400" />
                  {formatNumber(prediction.inference_latency_ms, 1)} ms
                </span>
              )}
          </div>
        </div>

        {/* Unsupervised Anomaly Detector Strip (when prediction is valid) */}
        {hasAnomalyFlag && (
          <div
            className={`mt-3.5 flex items-center justify-between gap-2 px-3.5 py-2 rounded-xl border text-xs ${
              prediction?.is_anomaly
                ? 'bg-rose-950/45 border-rose-500/40 text-rose-200'
                : 'bg-emerald-950/35 border-emerald-500/35 text-emerald-200'
            }`}
          >
            <div className="flex items-center gap-2 font-semibold">
              {prediction?.is_anomaly ? (
                <ShieldAlert className="w-4 h-4 text-rose-400 shrink-0" />
              ) : (
                <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0" />
              )}
              <span>
                Detector de Anomalías:{' '}
                {prediction?.is_anomaly
                  ? 'Comportamiento Anómalo Detectado'
                  : 'Patrón Operativo Normal'}
              </span>
            </div>
            {typeof prediction?.anomaly_score === 'number' && (
              <span className="font-mono text-[11px] opacity-85">
                Score: {formatNumber(prediction.anomaly_score, 3)}
              </span>
            )}
          </div>
        )}

        {/* Main Classification Banner */}
        <div
          data-testid="ai-diagnostic-banner"
          className={`mt-3.5 rounded-xl border p-4 ${
            !isPredictionValid
              ? 'bg-slate-950/85 border-slate-700 text-slate-200'
              : isMotorStoppedClass
              ? 'bg-amber-950/40 border-amber-500/45'
              : faultMeta?.id === 'normal'
              ? 'bg-emerald-950/40 border-emerald-500/40'
              : faultMeta?.severity === 'critical'
              ? 'bg-rose-950/45 border-rose-500/50'
              : 'bg-amber-950/45 border-amber-500/50'
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              {!isPredictionValid ? (
                <HelpCircle className="w-6 h-6 text-amber-300 shrink-0" />
              ) : isMotorStoppedClass ? (
                <OctagonPause className="w-6 h-6 text-amber-300 shrink-0" />
              ) : faultMeta?.id === 'normal' ? (
                <CheckCircle2 className="w-6 h-6 text-emerald-400 shrink-0" />
              ) : (
                <AlertOctagon
                  className={`w-6 h-6 shrink-0 ${
                    faultMeta?.severity === 'critical'
                      ? 'text-rose-400'
                      : 'text-amber-400'
                  }`}
                />
              )}
              <div>
                <span className="block text-[11px] uppercase tracking-wider text-slate-400">
                  {isPredictionValid
                    ? 'Condición Clasificada por Modelo Validado'
                    : 'Estado del Diagnóstico Predictivo'}
                </span>
                <span className="text-base sm:text-lg font-extrabold text-slate-50">
                  {displayLabel}
                </span>
              </div>
            </div>

            {confidence !== null && (
              <div className="px-3 py-1.5 rounded-xl bg-slate-900/90 border border-slate-700 text-right">
                <span className="block text-[10px] uppercase tracking-wider text-slate-400">
                  Certeza
                </span>
                <span className="text-base font-extrabold font-mono text-sky-300">
                  {formatNumber(confidence, 1)} %
                </span>
              </div>
            )}
          </div>

          {faultMeta?.description && isPredictionValid && (
            <p className="mt-2 text-xs text-slate-300 leading-relaxed">
              {faultMeta.description}
            </p>
          )}
        </div>

        {/* Probability Bars ONLY when validated model returned real probabilities! */}
        {isPredictionValid && prediction?.probabilities ? (
          <div className="mt-4 space-y-2.5">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span className="font-semibold uppercase tracking-wider text-[11px]">
                Distribución de Probabilidad por Modo Operativo
              </span>
              <span className="font-mono text-[11px]">0 – 100 %</span>
            </div>

            {FAULT_CLASS_ORDER.map((clsId: FaultClassId) => {
              const cls = FAULT_CLASSES[clsId];
              const rawProb = prediction.probabilities?.[clsId];
              const pct =
                typeof rawProb === 'number' && Number.isFinite(rawProb)
                  ? Math.min(100, Math.max(0, rawProb))
                  : 0;
              const isTop = prediction.predicted_class === clsId;

              return (
                <div key={clsId} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span
                      className={
                        isTop ? 'font-bold text-slate-100' : 'text-slate-300'
                      }
                    >
                      {cls.label}
                    </span>
                    <span className="font-mono text-slate-300">
                      {formatNumber(pct, 1)} %
                    </span>
                  </div>
                  <div className="h-2 w-full rounded-full bg-slate-800 overflow-hidden">
                    <div
                      className="h-full rounded-full transition-all duration-300"
                      style={{
                        width: `${pct}%`,
                        backgroundColor: isTop ? cls.barColor : '#475569',
                      }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          /* Honest Non-Fabrication Waiting Panel */
          <div
            data-testid="ai-honest-waiting-state"
            className="mt-4 rounded-xl bg-slate-950/70 border border-dashed border-slate-700/90 p-4 space-y-3"
          >
            <p className="text-xs text-slate-300 leading-relaxed">
              <strong className="text-amber-300">Modo Transparente sin Estimaciones Sintéticas:</strong>{' '}
              El sistema no genera probabilidades artificiales mientras falte alguno de los 3
              canales MQTT o el modelo supervisado no esté validado.
            </p>

            {sensorStatus && (
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-[11px] font-mono">
                <div
                  className={`px-2.5 py-1.5 rounded-lg border ${
                    sensorStatus.temperatura.status === 'online'
                      ? 'bg-emerald-950/40 border-emerald-500/40 text-emerald-200'
                      : 'bg-slate-900 border-slate-800 text-slate-400'
                  }`}
                >
                  DS18B20: {sensorStatus.temperatura.status === 'online' ? 'Listo' : 'Pendiente'}
                </div>
                <div
                  className={`px-2.5 py-1.5 rounded-lg border ${
                    sensorStatus.vibracion.status === 'online'
                      ? 'bg-emerald-950/40 border-emerald-500/40 text-emerald-200'
                      : 'bg-slate-900 border-slate-800 text-slate-400'
                  }`}
                >
                  ADXL345: {sensorStatus.vibracion.status === 'online' ? 'Listo' : 'Pendiente'}
                </div>
                <div
                  className={`px-2.5 py-1.5 rounded-lg border ${
                    sensorStatus.rpm.status === 'online'
                      ? 'bg-emerald-950/40 border-emerald-500/40 text-emerald-200'
                      : 'bg-slate-900 border-slate-800 text-slate-400'
                  }`}
                >
                  HALL RPM: {sensorStatus.rpm.status === 'online' ? 'Listo' : 'Pendiente'}
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Highlighted Actionable Maintenance Recommendation */}
      <div className="mt-5 rounded-xl bg-sky-950/40 border border-sky-500/35 p-3.5">
        <div className="flex items-start gap-2.5">
          <Wrench className="w-4 h-4 text-sky-300 shrink-0 mt-0.5" />
          <div>
            <span className="block text-xs font-bold uppercase tracking-wider text-sky-300">
              {isPredictionValid
                ? 'Acción Técnica Recomendada para Planta'
                : 'Indicación Operativa'}
            </span>
            <p className="mt-1 text-xs sm:text-sm text-slate-200 leading-relaxed">
              {recommendation}
            </p>
          </div>
        </div>
      </div>
    </section>
  );
};
