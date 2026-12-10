import React, { useState } from 'react';
import {
  Activity,
  BellRing,
  Cpu,
  History,
  HeartPulse,
  Sliders,
  X,
} from 'lucide-react';
import { DEFAULT_MOTOR_ID } from './constants/domain';
import { MotorStatusHeader } from './components/MotorStatusHeader';
import { SimulatorTestbenchDrawer } from './components/SimulatorTestbenchDrawer';
import { useMotorTelemetry } from './hooks/useMotorTelemetry';
import { HealthScoreView } from './views/HealthScoreView';
import { HistoryView } from './views/HistoryView';
import { RealtimeOverviewView } from './views/RealtimeOverviewView';
import { ThresholdsNotificationsView } from './views/ThresholdsNotificationsView';

type DashboardTab = 'realtime' | 'health' | 'history' | 'thresholds';

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<DashboardTab>('realtime');
  const [testbenchOpen, setTestbenchOpen] = useState<boolean>(false);

  const telemetry = useMotorTelemetry(DEFAULT_MOTOR_ID);

  const navTabs: {
    id: DashboardTab;
    label: string;
    shortDesc: string;
    icon: React.ReactNode;
  }[] = [
    {
      id: 'realtime',
      label: 'Monitoreo MQTT en Tiempo Real',
      shortDesc: 'DS18B20 · ADXL345 XYZ · HALL e IA',
      icon: <Activity className="w-4 h-4" />,
    },
    {
      id: 'health',
      label: 'Salud del Motor y 7 Días',
      shortDesc: 'Velocímetro 0–100 % y RUL',
      icon: <HeartPulse className="w-4 h-4" />,
    },
    {
      id: 'history',
      label: 'Eventos, Historial y CSV',
      shortDesc: 'Bitácora, Filtros ISO y Triaxial',
      icon: <History className="w-4 h-4" />,
    },
    {
      id: 'thresholds',
      label: 'Umbrales y Notificaciones',
      shortDesc: 'Sincronización ESP32 y Anti-Spam',
      icon: <Sliders className="w-4 h-4" />,
    },
  ];

  return (
    <div className="min-h-screen flex flex-col text-slate-100">
      <div className="max-w-[1440px] w-full mx-auto px-3 sm:px-6 py-4 sm:py-5 space-y-4 flex-1">
        {/* Live Toast Alert when remote notification fires */}
        {telemetry.latestAlertToast && (
          <div
            role="alert"
            className="flex items-center justify-between gap-3 rounded-xl bg-rose-950/90 border border-rose-500/60 px-4 py-3 text-xs sm:text-sm text-rose-100 shadow-lg"
          >
            <div className="flex items-center gap-2.5">
              <BellRing className="w-5 h-5 text-rose-400 animate-bounce shrink-0" />
              <span>
                <strong>Alerta Remota Despachada ({telemetry.latestAlertToast.motor_id}):</strong>{' '}
                {telemetry.latestAlertToast.variable_or_fault} — Valor:{' '}
                {String(telemetry.latestAlertToast.measured_value ?? '')} (enviada a{' '}
                {telemetry.latestAlertToast.recipient})
              </span>
            </div>
            <button
              type="button"
              onClick={telemetry.dismissAlertToast}
              className="p-1 rounded hover:bg-rose-900/60 text-rose-200 cursor-pointer"
              aria-label="Cerrar aviso de alerta"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        )}

        {/* Global Motor & ESP32 MQTT Connection Header */}
        <MotorStatusHeader
          motorId={telemetry.motorId}
          motorState={telemetry.motorState}
          isDisconnected={telemetry.isDisconnected}
          statusMessage={telemetry.statusMessage}
          elapsedSecondsSinceFrame={telemetry.elapsedSecondsSinceFrame}
          wsConnected={telemetry.wsConnected}
          backendReachable={telemetry.backendReachable}
          backendHealth={telemetry.backendHealth}
          mqttStatus={telemetry.mqttStatus}
          sensorStatus={telemetry.sensorStatus}
          realDataActive={telemetry.realDataActive}
          latestTelemetry={telemetry.latestTelemetry}
          thresholdsVersion={telemetry.thresholdsVersion}
          operatingHoursTotal={telemetry.operatingHoursTotal}
          onOpenTestbench={() => setTestbenchOpen(true)}
        />

        {/* Primary Navigation Tabs */}
        <nav
          aria-label="Secciones del Dashboard Industrial"
          className="grid grid-cols-2 lg:grid-cols-4 gap-2.5"
        >
          {navTabs.map((tab) => {
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`flex items-center gap-3 px-4 py-3 rounded-xl border text-left transition-all cursor-pointer ${
                  isActive
                    ? 'bg-slate-800/95 border-emerald-500/60 text-slate-50 shadow-[0_0_16px_rgba(16,185,129,0.12)]'
                    : 'bg-slate-900/70 hover:bg-slate-800/60 border-slate-800 text-slate-300'
                }`}
              >
                <div
                  className={`p-2 rounded-lg ${
                    isActive
                      ? 'bg-emerald-500/20 text-emerald-300'
                      : 'bg-slate-800 text-slate-400'
                  }`}
                >
                  {tab.icon}
                </div>
                <div className="min-w-0">
                  <span className="block text-xs sm:text-sm font-bold truncate">
                    {tab.label}
                  </span>
                  <span className="hidden sm:block text-[11px] text-slate-400 truncate">
                    {tab.shortDesc}
                  </span>
                </div>
              </button>
            );
          })}
        </nav>

        {/* Active View Content */}
        <main className="pt-1 pb-8">
          {activeTab === 'realtime' && (
            <RealtimeOverviewView
              latestTelemetry={telemetry.latestTelemetry}
              latestPrediction={telemetry.latestPrediction}
              dataAvailable={telemetry.dataAvailable}
              sensorStatus={telemetry.sensorStatus}
              temperatureRateCPerMin={telemetry.temperatureRateCPerMin}
              abnormalTempRise={telemetry.abnormalTempRise}
              rpmCorrelations={telemetry.rpmCorrelations}
              thresholds={telemetry.activeThresholds}
              trendPoints={telemetry.trendPoints}
              motorEvents={telemetry.motorEvents}
              operatingHoursTotal={telemetry.operatingHoursTotal}
              onRefreshEvents={telemetry.refreshEvents}
              onNavigateHealthTab={() => setActiveTab('health')}
              onNavigateHistoryTab={() => setActiveTab('history')}
            />
          )}

          {activeTab === 'health' && (
            <HealthScoreView
              motorId={telemetry.motorId}
              livePrediction={telemetry.latestPrediction}
              dataAvailable={telemetry.dataAvailable}
              liveOperatingHours={telemetry.operatingHoursTotal}
            />
          )}

          {activeTab === 'history' && (
            <HistoryView
              motorId={telemetry.motorId}
              thresholds={telemetry.activeThresholds}
              motorEvents={telemetry.motorEvents}
              onRefreshEvents={telemetry.refreshEvents}
            />
          )}

          {activeTab === 'thresholds' && (
            <ThresholdsNotificationsView
              motorId={telemetry.motorId}
              onThresholdsSaved={telemetry.refreshSnapshot}
            />
          )}
        </main>
      </div>

      {/* Persistent Floating Trigger for Testbench Drawer */}
      <button
        type="button"
        onClick={() => setTestbenchOpen(true)}
        className="fixed bottom-4 right-4 z-40 inline-flex items-center gap-2 px-4 py-2.5 rounded-full bg-sky-600 hover:bg-sky-500 text-white font-bold text-xs shadow-xl border border-sky-400/50 cursor-pointer"
      >
        <Cpu className="w-4 h-4" />
        <span>Banco Pruebas / MQTT</span>
      </button>

      {/* Collapsible Interactive Testbench Console Drawer */}
      <SimulatorTestbenchDrawer
        isOpen={testbenchOpen}
        onClose={() => setTestbenchOpen(false)}
        motorId={telemetry.motorId}
        realDataActive={telemetry.realDataActive}
        rejectedCorruptFrames={
          telemetry.mqttStatus?.invalid_json_count ??
          telemetry.backendHealth?.rejected_corrupt_frames
        }
        onActionExecuted={async () => {
          await telemetry.refreshSnapshot();
          await telemetry.refreshEvents();
        }}
      />

      {/* Footer */}
      <footer className="border-t border-slate-900 bg-slate-950/80 py-3 px-6 text-center text-xs text-slate-500">
        Sistema Ciberfísico SCADA de Monitoreo Inteligente de Motores Eléctricos (`PI2-GP-2026-8S`) ·
        WeMos D1 R32 (ESP32) + Mosquitto MQTT (`DS18B20` · `ADXL345` · `HALL`) + IA Predictiva
      </footer>
    </div>
  );
};

export default App;
