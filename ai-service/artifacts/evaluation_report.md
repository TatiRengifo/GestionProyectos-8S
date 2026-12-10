# Reporte de Evaluación del Modelo Predictivo 3-Sensores MQTT (`DS18B20` + `ADXL345` + `HALL`)

- **Fecha de generación (UTC):** `2026-12-09T01:24:33Z`
- **Semilla determinista (`SEED`):** `42`
- **Estado de validación (`validated`):** **`True`**
- **Modo primario:** `3_sensors_mqtt` (Temperatura `°C` + Vibración dinámica sin gravedad `g / mm/s` + Velocidad `RPM`, sin `current_a`)
- **Compatibilidad 4 sensores (`4_sensors_full`):** Activa cuando `current_a` está presente (`Accuracy test = 98.05 %`, `F1-Macro = 0.9806`)
- **Muestras totales:** `3750` (`750` por cada una de las 5 clases)
- **Partición estricta sin fuga de datos (`Data Leakage = False`):** `train = 2625` (70 %) · `val = 562` (15 %) · `test = 563` (15 %)
- **Ajuste de `StandardScaler`:** Exclusivamente sobre `X_train` (`2625` muestras)
- **Clasificador seleccionado (3 sensores):** **`RandomForestClassifier`**

## 1. Verificación de Metas de Calidad (`HU-04`, `MQ-04`, `MQ-05`, `CP-06` — Modelo Primario 3 Sensores)

| Código | Métrica | Meta Plan de Calidad | Resultado en `test` Independiente (3 Sensores) | Estado |
| :---: | :--- | :---: | :---: | :---: |
| **MQ-04** | Accuracy global en `test` (3 sensores) | `>= 88.0 %` (`0.8800`) | **`97.16 %` (`0.9716`)** | CUMPLIDO |
| **MQ-05** | F1-Score Macro (5 clases, 3 sensores) | `>= 0.8500` | **`0.9718`** | CUMPLIDO |
| **HU-04** | Falsas Alarmas (`FPR` vs Umbral Estático 3 vars) | `< 15.93 %` | **`5.31 %`** | CUMPLIDO |
| **Detector Anomalías** | `IsolationForest` (ajustado solo en `normal` de `train`) | Detección no supervisada | **Accuracy binaria `75.84 %` · F1 `0.8234` · Recall `0.7044`** | VALIDADO |

## 2. Comparativa Multialgoritmo en Conjunto de Prueba (`test` Bloqueado — 3 Sensores)

| Modelo Evaluado (3 Sensores) | Accuracy (`test`) | F1-Macro (`test`) | Precision Macro | Recall Macro | Recall Detección Fallas | Falsas Alarmas (`FPR`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`RandomForestClassifier`** | `0.9716` | `0.9718` | `0.9722` | `0.9717` | `0.9889` | `0.0531` (`6/113`) |
| **`GradientBoostingClassifier`** | `0.9663` | `0.9664` | `0.9667` | `0.9663` | `0.9933` | `0.0442` (`5/113`) |
| **`StaticThresholdBaseline` (3 Vars)** | `0.6536` | `0.6384` | `0.6682` | `0.6525` | `0.9000` | `0.1593` (`18/113`) |

## 3. Métricas por Clase — `RandomForestClassifier` 3 Sensores (`test`)

| `class_id` | Etiqueta Operativa | Precision | Recall | F1-Score | Soporte (`test`) |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `normal` | Operación Normal | `0.9554` | `0.9469` | `0.9511` | `113` |
| `desbalance` | Desbalance Mecánico | `0.9912` | `1.0000` | `0.9956` | `112` |
| `sobrecalentamiento` | Sobrecalentamiento Térmico | `0.9237` | `0.9646` | `0.9437` | `113` |
| `sobrecarga` | Sobrecarga Eléctrica / Mecánica | `0.9908` | `0.9558` | `0.9730` | `113` |
| `desgaste_rodamiento` | Desgaste de Rodamiento | `1.0000` | `0.9911` | `0.9955` | `112` |

## 4. Matriz de Confusión (`RandomForestClassifier` 3 Sensores sobre `test`)

Filas = Clase Real · Columnas = Clase Predicha:

| Real \ Predicha | `normal` | `desbalance` | `sobrecalentamiento` | `sobrecarga` | `desgaste_rodamiento` |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`normal`** | 107 | 0 | 6 | 0 | 0 |
| **`desbalance`** | 0 | 112 | 0 | 0 | 0 |
| **`sobrecalentamiento`** | 3 | 0 | 109 | 1 | 0 |
| **`sobrecarga`** | 2 | 0 | 3 | 108 | 0 |
| **`desgaste_rodamiento`** | 0 | 1 | 0 | 0 | 111 |

## 5. Importancia de Características de Dominio 3 Sensores (Top 10)

| # | Característica | Importancia Relativa |
| :---: | :--- | :---: |
| 1 | `temp_per_rpm_ratio` | `0.1126` |
| 2 | `temperature_c` | `0.0828` |
| 3 | `freq_to_shaft_ratio` | `0.0735` |
| 4 | `speed_deviation_ratio` | `0.0722` |
| 5 | `slip_ratio` | `0.0697` |
| 6 | `rpm` | `0.0686` |
| 7 | `impulsiveness_index` | `0.0564` |
| 8 | `vibration_crest_factor` | `0.0473` |
| 9 | `vibration_g` | `0.0457` |
| 10 | `axial_to_radial_ratio` | `0.0441` |
