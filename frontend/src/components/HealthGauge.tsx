import React from 'react';
import type { HealthBand } from '../types/telemetry';
import { formatNumber } from '../utils/formatters';

interface HealthGaugeProps {
  score: number | null;
  dataAvailable: boolean;
  compact?: boolean;
}

export function resolveHealthBand(score: number): {
  band: HealthBand;
  label: string;
  ruleLabel: string;
  colorHex: string;
  badgeClasses: string;
} {
  if (score >= 80) {
    return {
      band: 'verde',
      label: 'Verde: 80–100 % — Óptimo',
      ruleLabel: 'Operación Óptima',
      colorHex: '#10b981',
      badgeClasses: 'bg-emerald-500/20 text-emerald-200 border-emerald-500/50',
    };
  }
  if (score >= 50) {
    return {
      band: 'amarillo',
      label: 'Amarillo: 50–79 % — Atención Preventiva',
      ruleLabel: 'Atención Preventiva',
      colorHex: '#f59e0b',
      badgeClasses: 'bg-amber-500/20 text-amber-200 border-amber-500/50',
    };
  }
  return {
    band: 'rojo',
    label: 'Rojo: < 50 % — Intervención Urgente',
    ruleLabel: 'Intervención Urgente',
    colorHex: '#f43f5e',
    badgeClasses: 'bg-rose-500/20 text-rose-200 border-rose-500/60',
  };
}

function polarToCartesian(cx: number, cy: number, r: number, angleDegFromLeft: number) {
  // 0% = 180 deg (left), 100% = 0 deg (right)
  const rad = ((180 - angleDegFromLeft) * Math.PI) / 180;
  return {
    x: cx + r * Math.cos(rad),
    y: cy - r * Math.sin(rad),
  };
}

function describeArc(cx: number, cy: number, r: number, startPct: number, endPct: number): string {
  const startAngle = (startPct / 100) * 180;
  const endAngle = (endPct / 100) * 180;
  const start = polarToCartesian(cx, cy, r, startAngle);
  const end = polarToCartesian(cx, cy, r, endAngle);
  const largeArcFlag = endAngle - startAngle <= 180 ? '0' : '1';
  return `M ${start.x.toFixed(2)} ${start.y.toFixed(2)} A ${r} ${r} 0 ${largeArcFlag} 1 ${end.x.toFixed(
    2
  )} ${end.y.toFixed(2)}`;
}

export const HealthGauge: React.FC<HealthGaugeProps> = ({
  score,
  dataAvailable,
  compact = false,
}) => {
  const clamped =
    score !== null && Number.isFinite(score)
      ? Math.min(100, Math.max(0, score))
      : null;

  const bandMeta = clamped !== null ? resolveHealthBand(clamped) : null;

  const cx = 140;
  const cy = 128;
  const radius = 98;
  const needlePct = dataAvailable && clamped !== null ? clamped : 0;
  const needleTip = polarToCartesian(cx, cy, radius - 16, (needlePct / 100) * 180);

  return (
    <div className="flex flex-col items-center">
      <svg
        viewBox="0 0 280 165"
        className={compact ? 'w-56 h-auto' : 'w-72 sm:w-80 h-auto'}
        role="img"
        aria-label={
          clamped !== null && dataAvailable
            ? `Índice de salud del motor: ${clamped.toFixed(1)} por ciento`
            : 'Índice de salud no disponible'
        }
      >
        {/* Background Track */}
        <path
          d={describeArc(cx, cy, radius, 0, 100)}
          fill="none"
          stroke="#1e293b"
          strokeWidth="18"
          strokeLinecap="round"
        />

        {/* Red Zone: 0 - 50% */}
        <path
          d={describeArc(cx, cy, radius, 0, 49.2)}
          fill="none"
          stroke="#f43f5e"
          strokeOpacity={bandMeta?.band === 'rojo' && dataAvailable ? 0.95 : 0.32}
          strokeWidth="18"
        />

        {/* Amber Zone: 50 - 80% */}
        <path
          d={describeArc(cx, cy, radius, 50.8, 79.2)}
          fill="none"
          stroke="#f59e0b"
          strokeOpacity={bandMeta?.band === 'amarillo' && dataAvailable ? 0.95 : 0.32}
          strokeWidth="18"
        />

        {/* Emerald Zone: 80 - 100% */}
        <path
          d={describeArc(cx, cy, radius, 80.8, 100)}
          fill="none"
          stroke="#10b981"
          strokeOpacity={bandMeta?.band === 'verde' && dataAvailable ? 0.95 : 0.32}
          strokeWidth="18"
        />

        {/* Scale Ticks Labels */}
        <text x="26" y="146" fill="#94a3b8" fontSize="11" fontFamily="monospace">
          0%
        </text>
        <text x="128" y="18" fill="#fbbf24" fontSize="11" fontFamily="monospace">
          50%
        </text>
        <text x="208" y="45" fill="#34d399" fontSize="11" fontFamily="monospace">
          80%
        </text>
        <text x="236" y="146" fill="#94a3b8" fontSize="11" fontFamily="monospace">
          100%
        </text>

        {/* Needle */}
        {dataAvailable && clamped !== null && (
          <g>
            <line
              x1={cx}
              y1={cy}
              x2={needleTip.x}
              y2={needleTip.y}
              stroke="#f8fafc"
              strokeWidth="3.5"
              strokeLinecap="round"
            />
            <circle
              cx={cx}
              cy={cy}
              r="7"
              fill={bandMeta?.colorHex ?? '#94a3b8'}
              stroke="#0f172a"
              strokeWidth="2.5"
            />
          </g>
        )}

        {/* Center Readout */}
        <text
          x={cx}
          y={cy - 22}
          textAnchor="middle"
          fill="#f8fafc"
          fontSize={dataAvailable && clamped !== null ? '30' : '15'}
          fontWeight="800"
          fontFamily="monospace"
        >
          {dataAvailable && clamped !== null ? `${formatNumber(clamped, 1)}%` : 'Sin dato'}
        </text>
        <text x={cx} y={cy + 18} textAnchor="middle" fill="#94a3b8" fontSize="11">
          Índice Global de Salud (0–100 %)
        </text>
      </svg>

      {/* Traffic-Light Badge */}
      <div
        className={`mt-1 px-3.5 py-1.5 rounded-full border text-xs font-bold text-center ${
          dataAvailable && bandMeta
            ? bandMeta.badgeClasses
            : 'bg-slate-800 text-slate-300 border-slate-700'
        }`}
      >
        {dataAvailable && bandMeta ? bandMeta.label : 'Desconectado — Salud en tiempo real pausada'}
      </div>
    </div>
  );
};
