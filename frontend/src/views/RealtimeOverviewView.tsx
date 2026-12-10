import React from 'react';
import { ArrowRight, Clock, HeartPulse, Hourglass } from 'lucide-react';
import { VARIABLE_ORDER } from '../constants/domain';
import type {
  LiveTrendPoint,
  MotorEventRecord,
  PredictionResult,
  RpmCorrelations,
  SensorStatusMap,
  TelemetryFrame,
  ThresholdsMap,
} from '../types/telemetry';
import { formatNumber } from '../utils/formatters';
import { AiDiagnosticCard } from '../components/AiDiagnosticCard';
import { HealthGauge } from '../components/HealthGauge';
import { LiveTrendsPanel } from '../components/LiveTrendsPanel';
import { LocalAlarmMirror } from '../components/LocalAlarmMirror';
import { MotorEventsPanel } from '../components/MotorEventsPanel';
import { SensorVariableCard } from '../components/SensorVariableCard';

interface RealtimeOverviewViewProps {
  latestTelemetry: TelemetryFrame | null;
  latestPrediction: PredictionResult | null;
  dataAvailable: boolean;
  sensorStatus: SensorStatusMap;
  temperatureRateCPerMin: number | null;
  abnormalTempRise: boolean;
  rpmCorrelations: RpmCorrelations;
  thresholds: ThresholdsMap;
  trendPoints: LiveTrendPoint[];
  motorEvents: MotorEventRecord[];
  operatingHoursTotal: number;
  onRefreshEvents: () => Promise<void>;
  onNavigateHealthTab: () => void;
  onNavigateHistoryTab: () => void;
}

export const RealtimeOverviewView: React.FC<RealtimeOverviewViewProps> = ({
  latestTelemetry,
  latestPrediction,
  dataAvailable,
  sensorStatus,
  temperatureRateCPerMin,
  abnormalTempRise,
  rpmCorrelations,
  thresholds,
  trendPoints,
  motorEvents,
  operatingHoursTotal,
  onRefreshEvents,
  onNavigateHealthTab,
  onNavigateHistoryTab,
}) => {
  const isModelValid =
    dataAvailable &&
    latestPrediction?.status === 'ok' &&
    latestPrediction?.model_validated !== false;

  const healthScore =
    isModelValid && typeof latestPrediction?.health_score === 'number'
      ? latestPrediction.health_score
      : null;

  const rulHours =
    isModelValid && typeof latestPrediction?.rul_hours_estimate === 'number'
      ? latestPrediction.rul_hours_estimate
      : null;

  return (
    <div className="space-y-5">
      {/* Physical Local Alarm Mirror (HU-02, CP-03) */}
      <LocalAlarmMirror
        localStatus={latestTelemetry?.local_status}
        dataAvailable={dataAvailable}
      />

      {/* Real-Time Sensor Cards (3 active ESP32 MQTT sensors + nullable optional current) */}
      <section
        aria-label="Tarjetas de Variables Físicas en Tiempo Real"
        className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4"
      >
        {VARIABLE_ORDER.map((key) => (
          <SensorVariableCard
            key={key}
            variableKey={key}
            sensors={latestTelemetry?.sensors}
            framePulsos={latestTelemetry?.pulsos}
            dataAvailable={dataAvailable}
            thresholds={thresholds}
            trendPoints={trendPoints}
            temperatureRateCPerMin={temperatureRateCPerMin}
            abnormalTempRise={abnormalTempRise}
            rpmCorrelations={rpmCorrelations}
          />
        ))}
      </section>

      {/* Honest AI Predictive Diagnostic Card + Motor Health Speedometer */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7">
          <AiDiagnosticCard
            prediction={latestPrediction}
            dataAvailable={dataAvailable}
            sensorStatus={sensorStatus}
          />
        </div>

        <section
          aria-label="Resumen de Salud del Motor y RUL"
          className="lg:col-span-5 rounded-2xl border border-slate-800 bg-slate-900/90 p-5 flex flex-col justify-between shadow-xl"
        >
          <div>
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <div className="p-2.5 rounded-xl bg-emerald-500/15 border border-emerald-500/30 text-emerald-300">
                  <HeartPulse className="w-5 h-5" />
                </div>
                <div>
                  <h2 className="text-base font-bold text-slate-100">
                    Salud Operativa y Vida Útil (RUL)
                  </h2>
                  <p className="text-xs text-slate-400">
                    Semáforo preventivo basado en modelo validado de 3 sensores
                  </p>
                </div>
              </div>
            </div>

            <div className="mt-3">
              <HealthGauge
                score={healthScore}
                dataAvailable={dataAvailable && healthScore !== null}
                compact
              />
            </div>

            <div className="mt-4 grid grid-cols-2 gap-3">
              <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-3">
                <div className="flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-slate-400">
                  <Clock className="w-3.5 h-3.5 text-sky-400" />
                  Horas Acumuladas
                </div>
                <p className="mt-1 text-lg font-extrabold font-mono text-slate-100">
                  {formatNumber(operatingHoursTotal, 1)}{' '}
                  <span className="text-xs font-sans text-slate-400">h</span>
                </p>
              </div>

              <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-3">
                <div className="flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-slate-400">
                  <Hourglass className="w-3.5 h-3.5 text-amber-400" />
                  RUL Estimado
                </div>
                <p className="mt-1 text-lg font-extrabold font-mono text-slate-100">
                  {rulHours !== null ? (
                    <>
                      {formatNumber(rulHours, 0)}{' '}
                      <span className="text-xs font-sans text-slate-400">h</span>
                    </>
                  ) : (
                    <span className="text-sm text-slate-400">En espera IA</span>
                  )}
                </p>
              </div>
            </div>
          </div>

          <button
            type="button"
            onClick={onNavigateHealthTab}
            className="mt-4 w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-100 border border-slate-700 text-xs font-semibold transition-colors cursor-pointer"
          >
            <span>Ver Curva de Evolución de Salud — Últimos 7 Días</span>
            <ArrowRight className="w-4 h-4 text-emerald-400" />
          </button>
        </section>
      </div>

      {/* Synchronized Multi-Variable, Triaxial ADXL345 & RPM Correlation Charts */}
      <LiveTrendsPanel
        trendPoints={trendPoints}
        thresholds={thresholds}
        dataAvailable={dataAvailable}
        rpmCorrelations={rpmCorrelations}
        temperatureRateCPerMin={temperatureRateCPerMin}
      />

      {/* Live Operational Motor Events Feed */}
      <MotorEventsPanel
        events={motorEvents}
        compact
        onRefresh={onRefreshEvents}
        onViewAll={onNavigateHistoryTab}
      />
    </div>
  );
};
