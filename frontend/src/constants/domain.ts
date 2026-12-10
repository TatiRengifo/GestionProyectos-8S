import type {
  FaultClassId,
  ThresholdsMap,
  VariableKey,
} from '../types/telemetry';

export const DEFAULT_MOTOR_ID = 'motor_01';
export const TELEMETRY_TTL_SECONDS = 5.0;
export const DEFAULT_RPM_MIN_OPERATING = 300.0;
export const ABNORMAL_TEMP_RISE_THRESHOLD_C_MIN = 4.0;

export function normalizeMotorIdAlias(id?: string | null): string {
  if (!id) return DEFAULT_MOTOR_ID;
  return id.trim().toLowerCase().replace(/-/g, '_');
}

export function isSameMotorId(a?: string | null, b?: string | null): boolean {
  return normalizeMotorIdAlias(a) === normalizeMotorIdAlias(b);
}

export interface FaultClassMetadata {
  id: FaultClassId;
  label: string;
  shortLabel: string;
  severity: 'normal' | 'warning' | 'critical';
  description: string;
  recommendation: string;
  badgeColor: string;
  barColor: string;
}

export const FAULT_CLASSES: Record<FaultClassId, FaultClassMetadata> = {
  normal: {
    id: 'normal',
    label: 'Operación Normal',
    shortLabel: 'Normal',
    severity: 'normal',
    description: 'Parámetros térmicos, vibratorios y rotacionales dentro de banda nominal.',
    recommendation:
      'Mantener rutina estándar de inspección preventiva; parámetros dentro de banda nominal.',
    badgeColor: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40',
    barColor: '#10b981',
  },
  desbalance: {
    id: 'desbalance',
    label: 'Desbalance Mecánico',
    shortLabel: 'Desbalance',
    severity: 'warning',
    description: 'Vibración radial dinámica elevada (1× RPM) asociada a excentricidad de masa en rotor o acople.',
    recommendation:
      'Verificar fijación de base, balanceo dinámico del rotor, estado del acople y alineación de eje.',
    badgeColor: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
    barColor: '#f59e0b',
  },
  sobrecalentamiento: {
    id: 'sobrecalentamiento',
    label: 'Sobrecalentamiento Térmico',
    shortLabel: 'Sobrecalentamiento',
    severity: 'critical',
    description: 'Elevación térmica excesiva en carcasa/estator por deficiencia de disipación o ventilación.',
    recommendation:
      'Inspeccionar ventilación forzada, limpieza de aletas disipadoras, temperatura ambiente y aislamiento de devanados.',
    badgeColor: 'bg-rose-500/15 text-rose-300 border-rose-500/40',
    barColor: '#f43f5e',
  },
  sobrecarga: {
    id: 'sobrecarga',
    label: 'Sobrecarga Electromecánica',
    shortLabel: 'Sobrecarga',
    severity: 'critical',
    description: 'Caída de velocidad por deslizamiento mecánico junto con incremento térmico y vibratorio bajo carga.',
    recommendation:
      'Reducir carga mecánica acoplada, revisar atascos en transmisión y verificar libre giro del eje.',
    badgeColor: 'bg-rose-500/15 text-rose-300 border-rose-500/40',
    barColor: '#ef4444',
  },
  desgaste_rodamiento: {
    id: 'desgaste_rodamiento',
    label: 'Desgaste de Rodamiento',
    shortLabel: 'Desgaste de Rodamiento',
    severity: 'warning',
    description: 'Impactos impulsivos de alta frecuencia (factor de cresta, σ y curtosis elevados) en pistas o elementos rodantes.',
    recommendation:
      'Programar lubricación o reemplazo de rodamientos e inspeccionar holgura radial/axial y sellos.',
    badgeColor: 'bg-amber-500/15 text-amber-300 border-amber-500/40',
    barColor: '#fb923c',
  },
};

export const FAULT_CLASS_ORDER: FaultClassId[] = [
  'normal',
  'desbalance',
  'sobrecalentamiento',
  'sobrecarga',
  'desgaste_rodamiento',
];

export interface PhysicalVariableMeta {
  key: VariableKey;
  label: string;
  shortLabel: string;
  unit: string;
  secondaryUnit?: string;
  minAllowed: number;
  maxAllowed: number;
  step: number;
  decimals: number;
  sensorRef: string;
  mqttTopicSuffix: string;
  toleranceText: string;
  nominalText: string;
  chartColor: string;
  defaultWarning: number;
  defaultCritical: number;
  optionalSensor?: boolean;
}

export const PHYSICAL_VARIABLES: Record<VariableKey, PhysicalVariableMeta> = {
  temperature_c: {
    key: 'temperature_c',
    label: 'Temperatura de Carcasa',
    shortLabel: 'Temperatura',
    unit: '°C',
    minAllowed: 20.0,
    maxAllowed: 85.0,
    step: 0.5,
    decimals: 1,
    sensorRef: 'DS18B20',
    mqttTopicSuffix: 'temperatura',
    toleranceText: '±1,0 °C',
    nominalText: '25 – 52 °C',
    chartColor: '#f97316',
    defaultWarning: 60.0,
    defaultCritical: 72.0,
  },
  vibration_mms: {
    key: 'vibration_mms',
    label: 'Vibración Triaxial Dinámica',
    shortLabel: 'Vibración',
    unit: 'mm/s',
    secondaryUnit: 'g',
    minAllowed: 0.1,
    maxAllowed: 25.0,
    step: 0.1,
    decimals: 2,
    sensorRef: 'ADXL345 (I2C XYZ)',
    mqttTopicSuffix: 'vibracion',
    toleranceText: '±8 % (0–±4 g)',
    nominalText: '0,5 – 2,2 mm/s',
    chartColor: '#38bdf8',
    defaultWarning: 4.5,
    defaultCritical: 7.1,
  },
  rpm: {
    key: 'rpm',
    label: 'Velocidad Rotacional',
    shortLabel: 'Velocidad',
    unit: 'RPM',
    minAllowed: 300.0,
    maxAllowed: 3600.0,
    step: 10,
    decimals: 0,
    sensorRef: 'HALL (Pulsos)',
    mqttTopicSuffix: 'rpm',
    toleranceText: '±2 %',
    nominalText: '1720 – 1780 RPM',
    chartColor: '#10b981',
    defaultWarning: 1950.0,
    defaultCritical: 2200.0,
  },
  current_a: {
    key: 'current_a',
    label: 'Corriente Eléctrica RMS',
    shortLabel: 'Corriente',
    unit: 'A RMS',
    minAllowed: 0.2,
    maxAllowed: 10.0,
    step: 0.1,
    decimals: 2,
    sensorRef: 'ACS712 / SCT-013',
    mqttTopicSuffix: 'corriente (opcional)',
    toleranceText: '±5 %',
    nominalText: '2,0 – 3,8 A',
    chartColor: '#a855f7',
    defaultWarning: 5.5,
    defaultCritical: 7.5,
    optionalSensor: true,
  },
};

// Primary order puts the 3 active ESP32 MQTT sensors first, followed by optional current
export const VARIABLE_ORDER: VariableKey[] = [
  'temperature_c',
  'vibration_mms',
  'rpm',
  'current_a',
];

export const DEFAULT_THRESHOLDS: ThresholdsMap = {
  temperature_c: { warning: 60.0, critical: 72.0 },
  vibration_mms: { warning: 4.5, critical: 7.1 },
  current_a: { warning: 5.5, critical: 7.5 },
  rpm: { warning: 1950.0, critical: 2200.0 },
};

export function getFaultMeta(classId?: string | null): FaultClassMetadata | null {
  if (!classId) return null;
  if (classId in FAULT_CLASSES) {
    return FAULT_CLASSES[classId as FaultClassId];
  }
  return null;
}

export function evaluateVariableSeverity(
  key: VariableKey,
  value: number | undefined | null,
  thresholds: ThresholdsMap = DEFAULT_THRESHOLDS,
  currentAmps?: number | null
): 'normal' | 'warning' | 'critical' {
  if (value === undefined || value === null || Number.isNaN(value)) {
    return 'normal';
  }
  const pair = thresholds[key] ?? DEFAULT_THRESHOLDS[key];
  if (value >= pair.critical) return 'critical';
  if (value >= pair.warning) return 'warning';

  if (key === 'rpm') {
    // 0 RPM means stopped motor (not a speed exceedance fault), whereas 0 < RPM < 300 is abnormal stall/deviation
    if (value > 0 && value < DEFAULT_RPM_MIN_OPERATING) {
      return 'warning';
    }
    if ((currentAmps ?? 0) > 1.0) {
      if (value < 1450) return 'critical';
      if (value < 1620) return 'warning';
    }
  }
  return 'normal';
}
