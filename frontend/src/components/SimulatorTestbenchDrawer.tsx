import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  Bug,
  CheckCircle2,
  Cpu,
  FastForward,
  HardDrive,
  Power,
  RefreshCw,
  Wifi,
  WifiOff,
  X,
} from 'lucide-react';
import { DEFAULT_MOTOR_ID, FAULT_CLASSES, FAULT_CLASS_ORDER } from '../constants/domain';
import {
  fetchMqttSamplingConfig,
  simulatorApi,
  updateMqttSamplingConfig,
} from '../services/api';
import type { FaultClassId, SimulatorStatus } from '../types/telemetry';

interface SimulatorTestbenchDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  motorId?: string;
  realDataActive?: boolean;
  rejectedCorruptFrames?: number;
  onActionExecuted: () => Promise<void>;
}

export const SimulatorTestbenchDrawer: React.FC<SimulatorTestbenchDrawerProps> = ({
  isOpen,
  onClose,
  motorId = DEFAULT_MOTOR_ID,
  realDataActive = false,
  rejectedCorruptFrames,
  onActionExecuted,
}) => {
  const [simStatus, setSimStatus] = useState<SimulatorStatus | null>(null);
  const [reachable, setReachable] = useState<boolean>(true);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [fsHz, setFsHz] = useState<number>(200);
  const [blockSize, setBlockSize] = useState<number>(64);

  const pollStatus = useCallback(async () => {
    try {
      const s = await simulatorApi.getStatus();
      setSimStatus(s);
      setReachable(true);
    } catch {
      setReachable(false);
    }
  }, []);

  useEffect(() => {
    if (!isOpen) return;
    pollStatus();
    fetchMqttSamplingConfig(motorId)
      .then((cfg) => {
        if (typeof cfg.fs_hz === 'number') setFsHz(cfg.fs_hz);
        if (typeof cfg.block_size === 'number') setBlockSize(cfg.block_size);
      })
      .catch(() => {
        // Ignore if endpoint not active yet
      });
    const id = window.setInterval(pollStatus, 1500);
    return () => window.clearInterval(id);
  }, [isOpen, motorId, pollStatus]);

  const runControlAction = async (
    label: string,
    fn: () => Promise<Record<string, unknown>>,
    successNote: string
  ) => {
    setBusyAction(label);
    setFeedback(null);
    setErrorMsg(null);
    try {
      const res = await fn();
      const extraDetail =
        typeof res?.flushed === 'number'
          ? ` (${res.flushed} tramas sincronizadas)`
          : typeof res?.generated_frames === 'number'
          ? ` (${res.generated_frames} tramas generadas)`
          : '';
      setFeedback(`${successNote}${extraDetail}`);
      await pollStatus();
      await onActionExecuted();
    } catch (err) {
      setErrorMsg(
        err instanceof Error
          ? err.message
          : 'No se pudo completar la acción solicitada.'
      );
    } finally {
      setBusyAction(null);
    }
  };

  const handlePublishSamplingConfig = async () => {
    setBusyAction('mqtt-sampling');
    setFeedback(null);
    setErrorMsg(null);
    try {
      await updateMqttSamplingConfig({
        motor_id: motorId,
        fs_hz: fsHz,
        block_size: blockSize,
      });
      setFeedback(
        `Configuración MQTT publicada en motores/${motorId}/config/muestreo: fs=${fsHz} Hz, bloque=${blockSize} muestras.`
      );
      await onActionExecuted();
    } catch (err) {
      setErrorMsg(
        err instanceof Error
          ? err.message
          : 'No fue posible publicar la configuración de muestreo MQTT.'
      );
    } finally {
      setBusyAction(null);
    }
  };

  if (!isOpen) return null;

  const isPowered = simStatus?.node_powered ?? true;
  const isWifiConnected = simStatus?.wifi_connected ?? true;
  const currentMode = simStatus?.operating_mode ?? 'normal';
  const bufferedCount = simStatus?.buffered_frames_count ?? 0;
  const bufferCap = simStatus?.buffer_capacity_frames || 3600;
  const bufferPct = Math.min(100, (bufferedCount / bufferCap) * 100);

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-slate-950/60 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label="Consola Interactiva de Banco de Pruebas y Muestreo MQTT ESP32"
    >
      <div className="w-full max-w-lg bg-slate-900 border-l border-slate-800 h-full overflow-y-auto p-5 shadow-2xl flex flex-col justify-between">
        <div className="space-y-5">
          {/* Header */}
          <div className="flex items-start justify-between gap-3 pb-3 border-b border-slate-800">
            <div className="flex items-center gap-2.5">
              <div className="p-2.5 rounded-xl bg-sky-500/15 border border-sky-400/40 text-sky-300">
                <Cpu className="w-5 h-5" />
              </div>
              <div>
                <h2 className="text-base font-bold text-slate-100">
                  Control MQTT ESP32 y Banco de Pruebas
                </h2>
                <p className="text-xs text-slate-400">
                  Configuración de bloques FFT ADXL345 y consola de pruebas bajo demanda
                </p>
              </div>
            </div>

            <button
              type="button"
              onClick={onClose}
              aria-label="Cerrar consola de pruebas"
              className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          {realDataActive && (
            <div className="rounded-xl bg-emerald-950/55 border border-emerald-500/45 px-3.5 py-2.5 text-xs text-emerald-100">
              <strong className="font-bold">Prioridad de Datos Reales Activa:</strong> El
              backend está recibiendo telemetría MQTT real en{' '}
              <code className="font-mono">motores/{motorId}/#</code> e ignora cualquier dato
              sintético del simulador.
            </div>
          )}

          {/* Real ESP32 MQTT Block Sampling Config (ADXL345 FFT) */}
          <div className="rounded-xl bg-slate-950/80 border border-slate-800 p-3.5 space-y-3">
            <div className="flex items-center gap-2">
              <Activity className="w-4 h-4 text-sky-400" />
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-200">
                Muestreo por Bloques FFT ADXL345 (`config/muestreo`)
              </h3>
            </div>
            <div className="grid grid-cols-2 gap-2.5 text-xs">
              <div>
                <label
                  htmlFor="mqtt-fs-hz"
                  className="block text-[11px] text-slate-400 mb-1"
                >
                  Frecuencia `fs_hz` (Hz)
                </label>
                <input
                  id="mqtt-fs-hz"
                  type="number"
                  min={20}
                  max={1600}
                  step={10}
                  value={fsHz}
                  onChange={(e) => setFsHz(Number(e.target.value))}
                  className="w-full rounded-lg bg-slate-900 border border-slate-700 px-2.5 py-1.5 font-mono text-slate-100"
                />
              </div>
              <div>
                <label
                  htmlFor="mqtt-block-size"
                  className="block text-[11px] text-slate-400 mb-1"
                >
                  Muestras `block_size`
                </label>
                <input
                  id="mqtt-block-size"
                  type="number"
                  min={16}
                  max={512}
                  step={16}
                  value={blockSize}
                  onChange={(e) => setBlockSize(Number(e.target.value))}
                  className="w-full rounded-lg bg-slate-900 border border-slate-700 px-2.5 py-1.5 font-mono text-slate-100"
                />
              </div>
            </div>
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={handlePublishSamplingConfig}
              className="w-full px-3 py-2 rounded-xl bg-sky-600 hover:bg-sky-500 disabled:opacity-50 text-white font-bold text-xs transition-colors cursor-pointer"
            >
              Publicar Configuración Retenida al ESP32 (MQTT)
            </button>
          </div>

          {/* Optional Simulator Status (On-Demand Demo / Bench Mode) */}
          <div className="rounded-xl bg-slate-950/80 border border-slate-800 p-3.5 space-y-2.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-300">
                Simulador Auxiliar Bajo Demanda ({simStatus?.motor_id ?? motorId})
              </span>
              <button
                type="button"
                onClick={pollStatus}
                className="inline-flex items-center gap-1 text-sky-300 hover:text-sky-200 cursor-pointer"
              >
                <RefreshCw className="w-3.5 h-3.5" /> Refrescar
              </button>
            </div>

            {!reachable ? (
              <div className="rounded-lg bg-slate-900 border border-slate-800 px-3 py-2 text-xs text-slate-300">
                Simulador auxiliar apagado (modo producción MQTT real: use{' '}
                <code className="font-mono text-sky-300">mqtt_test_publisher.py</code> o la
                ESP32 física en Mosquitto:1883).
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-2 text-xs font-mono">
                <div className="px-2.5 py-1.5 rounded bg-slate-900 border border-slate-800">
                  <span className="text-slate-400 block text-[10px]">ENERGÍA NODO</span>
                  <span
                    className={
                      isPowered ? 'text-emerald-300 font-bold' : 'text-rose-400 font-bold'
                    }
                  >
                    {isPowered ? 'ENCENDIDO (3,3 V)' : 'APAGADO (0 V)'}
                  </span>
                </div>
                <div className="px-2.5 py-1.5 rounded bg-slate-900 border border-slate-800">
                  <span className="text-slate-400 block text-[10px]">ENLACE WI-FI</span>
                  <span
                    className={
                      isWifiConnected
                        ? 'text-emerald-300 font-bold'
                        : 'text-amber-300 font-bold'
                    }
                  >
                    {isWifiConnected ? 'CONECTADO' : 'CORTADO (OFFLINE)'}
                  </span>
                </div>
              </div>
            )}
          </div>

          {/* 1. Five Operating Modes (1-Click Selector when simulator is active) */}
          <div className="space-y-2.5">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">
              1. Escenarios de Prueba / Falla (Modo Banco Auxiliar)
            </h3>
            <div className="grid grid-cols-1 gap-2">
              {FAULT_CLASS_ORDER.map((modeId) => {
                const meta = FAULT_CLASSES[modeId];
                const isSelected = reachable && currentMode === modeId;
                return (
                  <button
                    key={modeId}
                    type="button"
                    disabled={busyAction !== null || !reachable}
                    onClick={() =>
                      runControlAction(
                        `mode-${modeId}`,
                        () => simulatorApi.setMode(modeId),
                        `Modo operativo cambiado a: ${meta.label}`
                      )
                    }
                    className={`w-full text-left px-3.5 py-2 rounded-xl border transition-all flex items-center justify-between cursor-pointer disabled:opacity-45 ${
                      isSelected
                        ? 'bg-sky-500/20 border-sky-400/60 text-slate-50 shadow-sm'
                        : 'bg-slate-950/70 hover:bg-slate-800/80 border-slate-800 text-slate-300'
                    }`}
                  >
                    <div>
                      <span className="text-xs font-bold block">{meta.label}</span>
                      <span className="text-[11px] text-slate-400">{meta.description}</span>
                    </div>
                    {isSelected && (
                      <span className="px-2 py-0.5 rounded bg-sky-500/30 text-sky-200 text-[10px] font-bold uppercase shrink-0 ml-2">
                        Activo
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          </div>

          {/* 2. Wi-Fi Cut & LittleFS Offline Buffer */}
          <div className="rounded-xl bg-slate-950/75 border border-slate-800 p-4 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <HardDrive className="w-4 h-4 text-amber-400" />
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-200">
                  2. Resiliencia Wi-Fi y Búfer Local (CP-05)
                </h3>
              </div>
              <span className="text-[11px] font-mono text-slate-400">
                Lotes: {simStatus?.batches_flushed ?? 0}
              </span>
            </div>

            <div>
              <div className="flex items-center justify-between text-xs font-mono mb-1">
                <span className="text-slate-300">Búfer LittleFS:</span>
                <span className="text-amber-300 font-bold">
                  {bufferedCount} / {bufferCap} tramas
                </span>
              </div>
              <div className="h-2 w-full rounded-full bg-slate-800 overflow-hidden">
                <div
                  className="h-full bg-amber-400 transition-all duration-300"
                  style={{ width: `${bufferPct}%` }}
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              <button
                type="button"
                disabled={busyAction !== null || !reachable}
                onClick={() =>
                  runControlAction(
                    'wifi-toggle',
                    () => simulatorApi.setWifi(!isWifiConnected),
                    isWifiConnected
                      ? 'Wi-Fi desconectado: almacenando lecturas en búfer.'
                      : 'Wi-Fi reconectado: resincronizando lote pendiente.'
                  )
                }
                className={`inline-flex items-center justify-center gap-2 px-3 py-2 rounded-xl border text-xs font-bold transition-colors cursor-pointer disabled:opacity-45 ${
                  isWifiConnected
                    ? 'bg-amber-500/15 hover:bg-amber-500/25 text-amber-200 border-amber-500/40'
                    : 'bg-emerald-600 hover:bg-emerald-500 text-white border-emerald-500'
                }`}
              >
                {isWifiConnected ? (
                  <>
                    <WifiOff className="w-4 h-4" />
                    <span>Simular Corte Wi-Fi</span>
                  </>
                ) : (
                  <>
                    <Wifi className="w-4 h-4" />
                    <span>Reconectar Wi-Fi</span>
                  </>
                )}
              </button>

              <button
                type="button"
                disabled={busyAction !== null || !reachable}
                onClick={() =>
                  runControlAction(
                    'offline-burst',
                    () =>
                      simulatorApi.simulateOfflineBurst({
                        duration_minutes: 32,
                        sample_every_sec: 1,
                        mode: currentMode as FaultClassId,
                        auto_flush: true,
                      }),
                    'Ráfaga Offline de 32 minutos sincronizada (CP-05).'
                  )
                }
                className="inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-indigo-500/20 hover:bg-indigo-500/30 disabled:opacity-45 text-indigo-200 border border-indigo-400/40 text-xs font-bold transition-colors cursor-pointer"
              >
                <FastForward className="w-4 h-4 shrink-0" />
                <span>Ráfaga 32 min</span>
              </button>
            </div>
          </div>

          {/* 3. Node Power Off (>5s TTL) & 4. Inject 10 Corrupt Frames */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="rounded-xl bg-slate-950/75 border border-slate-800 p-3.5 flex flex-col justify-between gap-2.5">
              <div>
                <h3 className="text-xs font-bold text-slate-200">
                  3. Pérdida Comunicación (&gt; 5 s)
                </h3>
                <p className="text-[11px] text-slate-400 mt-0.5">
                  Verifica estado &ldquo;Pérdida de comunicación ESP32&rdquo;.
                </p>
              </div>
              <button
                type="button"
                disabled={busyAction !== null || !reachable}
                onClick={() =>
                  runControlAction(
                    'power-toggle',
                    () => simulatorApi.setPower(!isPowered),
                    isPowered
                      ? 'Emisión detenida: verifique alerta de pérdida de comunicación tras 5 s.'
                      : 'Emisión reanudada.'
                  )
                }
                className={`w-full inline-flex items-center justify-center gap-2 px-3 py-2 rounded-xl border text-xs font-bold cursor-pointer disabled:opacity-45 ${
                  isPowered
                    ? 'bg-rose-500/20 hover:bg-rose-500/30 text-rose-200 border-rose-500/40'
                    : 'bg-emerald-600 hover:bg-emerald-500 text-white border-emerald-500'
                }`}
              >
                <Power className="w-4 h-4" />
                <span>{isPowered ? 'Detener Emisión' : 'Reanudar Emisión'}</span>
              </button>
            </div>

            <div className="rounded-xl bg-slate-950/75 border border-slate-800 p-3.5 flex flex-col justify-between gap-2.5">
              <div>
                <h3 className="text-xs font-bold text-slate-200">
                  4. Validación JSON / Esquema
                </h3>
                <p className="text-[11px] text-slate-400 mt-0.5">
                  Tramas inválidas rechazadas:{' '}
                  <strong className="font-mono text-amber-300">
                    {rejectedCorruptFrames ?? 0}
                  </strong>
                </p>
              </div>
              <button
                type="button"
                disabled={busyAction !== null || !reachable}
                onClick={() =>
                  runControlAction(
                    'inject-corrupt',
                    () => simulatorApi.injectCorruptFrames(10),
                    '10 tramas corruptas enviadas y rechazadas limpiamente (CP-04).'
                  )
                }
                className="w-full inline-flex items-center justify-center gap-2 px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 disabled:opacity-45 text-amber-200 border border-amber-500/40 text-xs font-bold cursor-pointer"
              >
                <Bug className="w-4 h-4 text-amber-400" />
                <span>Inyectar 10 Corruptas</span>
              </button>
            </div>
          </div>

          {feedback && (
            <div className="flex items-start gap-2 rounded-xl bg-emerald-950/60 border border-emerald-500/40 px-3.5 py-2.5 text-xs text-emerald-200">
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
              <span>{feedback}</span>
            </div>
          )}

          {errorMsg && (
            <div className="rounded-xl bg-rose-950/60 border border-rose-500/50 px-3.5 py-2.5 text-xs text-rose-200">
              {errorMsg}
            </div>
          )}
        </div>

        <div className="pt-4 mt-4 border-t border-slate-800 text-[11px] text-slate-500 flex items-center justify-between">
          <span>PI2-GP-2026-8S · SCADA MQTT Real</span>
          <button
            type="button"
            onClick={onClose}
            className="text-slate-300 hover:text-white font-semibold cursor-pointer"
          >
            Cerrar panel
          </button>
        </div>
      </div>
    </div>
  );
};
