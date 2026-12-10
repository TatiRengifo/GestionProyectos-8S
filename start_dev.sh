#!/usr/bin/env bash
# =============================================================================
# Arranque y parada nativa en Linux / macOS — SCADA MQTT ESP32 (PI2-GP-2026-8S)
# Uso:
#   ./start_dev.sh                # Inicia MQTT (:1883) + AI + Backend + Simulator (standby) + Frontend
#   ./start_dev.sh --reset-db     # Limpia SQLite previo y arranca esperando sensores reales MQTT
#   ./start_dev.sh --seed-demo    # Siembra opcionalmente el dataset demostrativo de 7 días
#   ./start_dev.sh --auto-sim     # Activa auto-publicación del simulador (desactivada por defecto)
#   ./start_dev.sh stop           # Detiene todos los servicios y libera puertos
#   ./start_dev.sh status         # Consulta el estado de MQTT (:1883) y HTTP (:8001,:8000,:8002,:5173)
# =============================================================================
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="${REPO_ROOT}/.dev_pids.json"
LOG_DIR="${REPO_ROOT}/.dev_logs"

ACTION="start"
SEED_DEMO="false"
AUTO_SIM="false"
RESET_DB="false"

for arg in "$@"; do
  case "${arg}" in
    start|stop|status|restart) ACTION="${arg}" ;;
    --stop) ACTION="stop" ;;
    --seed-demo) SEED_DEMO="true" ;;
    --auto-sim) AUTO_SIM="true" ;;
    --reset-db) RESET_DB="true" ;;
  esac
done

PYTHON_BIN="${PYTHON_BIN:-python3}"
if ! command -v "${PYTHON_BIN}" >/dev/null 2>&1; then
  PYTHON_BIN="python"
fi

log_step() { printf "\033[36m[PI2-DEV]\033[0m %s\n" "$1"; }
log_ok()   { printf "  \033[32m[OK]\033[0m %s\n" "$1"; }
log_warn() { printf "  \033[33m[WARN]\033[0m %s\n" "$1"; }

tcp_open() {
  "${PYTHON_BIN}" -c "import socket,sys; s=socket.socket(); s.settimeout(0.5); rc=s.connect_ex(('127.0.0.1', int(sys.argv[1]))); s.close(); sys.exit(0 if rc==0 else 1)" "$1" >/dev/null 2>&1
}

wait_tcp() {
  local port="$1"
  local timeout="${2:-20}"
  local elapsed=0
  while (( elapsed < timeout )); do
    if tcp_open "${port}"; then
      return 0
    fi
    sleep 0.4
    elapsed=$((elapsed + 1))
  done
  return 1
}

stop_stack() {
  log_step "Deteniendo servicios nativos..."
  if [[ -f "${PID_FILE}" ]]; then
    for pid in $(grep -oE '[0-9]{2,}' "${PID_FILE}" || true); do
      if [[ "${pid}" -gt 10 ]] && kill -0 "${pid}" 2>/dev/null; then
        kill "${pid}" 2>/dev/null || true
      fi
    done
    rm -f "${PID_FILE}"
  fi
  for port in 8001 8000 8002 5173; do
    if command -v lsof >/dev/null 2>&1; then
      pids=$(lsof -ti tcp:"${port}" || true)
      if [[ -n "${pids}" ]]; then
        kill -9 ${pids} 2>/dev/null || true
      fi
    fi
  done
  pkill -f "mosquitto/local_mqtt_broker.py" 2>/dev/null || true
  log_ok "Servicios detenidos."
}

wait_http() {
  local url="$1"
  local timeout="${2:-40}"
  local elapsed=0
  while (( elapsed < timeout )); do
    if curl -fsS "${url}" >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
    elapsed=$((elapsed + 1))
  done
  return 1
}

show_status() {
  log_step "Estado actual de la plataforma SCADA MQTT:"
  if tcp_open 1883; then
    log_ok "MQTT Broker -> ACTIVO (mqtt://0.0.0.0:1883)"
  else
    log_warn "MQTT Broker -> DETENIDO (:1883)"
  fi
  for entry in \
    "AI Service|http://127.0.0.1:8001/health" \
    "Backend Core|http://127.0.0.1:8000/health" \
    "Simulator API|http://127.0.0.1:8002/health" \
    "Frontend UI|http://127.0.0.1:5173"; do
    name="${entry%%|*}"
    url="${entry##*|}"
    if curl -fsS "${url}" >/dev/null 2>&1; then
      log_ok "${name} -> ACTIVO (${url})"
    else
      log_warn "${name} -> DETENIDO (${url})"
    fi
  done
}

ensure_venv() {
  local name="$1"
  local dir="$2"
  local probe="$3"
  local venv_py="${dir}/.venv/bin/python"
  if [[ ! -x "${venv_py}" ]]; then
    log_step "Creando entorno virtual en ${name}/.venv..." >&2
    "${PYTHON_BIN}" -m venv "${dir}/.venv"
  fi
  if ! "${venv_py}" -c "${probe}" >/dev/null 2>&1; then
    log_step "Instalando dependencias de ${name}..." >&2
    "${venv_py}" -m pip install --disable-pip-version-check -q -r "${dir}/requirements.txt"
  fi
  echo "${venv_py}"
}

if [[ "${ACTION}" == "stop" ]]; then
  stop_stack
  exit 0
fi

if [[ "${ACTION}" == "status" ]]; then
  show_status
  exit 0
fi

stop_stack
mkdir -p "${LOG_DIR}" "${REPO_ROOT}/backend/data" "${REPO_ROOT}/backend/logs" "${REPO_ROOT}/simulator/buffer"

AI_PY="$(ensure_venv "ai-service" "${REPO_ROOT}/ai-service" "import fastapi, uvicorn, sklearn, scipy, joblib")"
BE_PY="$(ensure_venv "backend" "${REPO_ROOT}/backend" "import fastapi, uvicorn, sqlalchemy, httpx, websockets, paho.mqtt")"
SIM_PY="$(ensure_venv "simulator" "${REPO_ROOT}/simulator" "import fastapi, uvicorn, httpx, paho.mqtt")"

if [[ ! -f "${REPO_ROOT}/ai-service/artifacts/motor_fault_model_3vars.joblib" ]]; then
  log_step "Entrenando modelo de IA de 3 sensores (SEED=42)..."
  (cd "${REPO_ROOT}/ai-service" && "${AI_PY}" train.py)
fi
log_ok "Modelo predictivo 3-sensores verificado"

if [[ "${RESET_DB}" == "true" ]]; then
  log_step "Limpiando BD previa (--reset-db)..."
  rm -f "${REPO_ROOT}/backend/data/"*.db*
fi

if [[ "${SEED_DEMO}" == "true" ]]; then
  log_step "Sembrando dataset demostrativo de 7 días (--seed-demo)..."
  (cd "${REPO_ROOT}/backend" && "${BE_PY}" seed.py)
else
  log_ok "Modo Datos Reales activo (AUTO_SEED_ON_STARTUP=false; sin valores simulados)"
fi

if [[ ! -d "${REPO_ROOT}/frontend/node_modules" ]]; then
  log_step "Instalando dependencias NPM de frontend..."
  (cd "${REPO_ROOT}/frontend" && npm install --no-audit --no-fund)
fi

MQTT_PID=0
if tcp_open 1883; then
  log_ok "Broker MQTT externo ya activo en puerto 1883"
else
  if command -v mosquitto >/dev/null 2>&1; then
    log_step "Iniciando Eclipse Mosquitto en 0.0.0.0:1883..."
    nohup mosquitto -c "${REPO_ROOT}/mosquitto/mosquitto.conf" >"${LOG_DIR}/mqtt-broker.out.log" 2>"${LOG_DIR}/mqtt-broker.err.log" &
    MQTT_PID=$!
  else
    log_step "Iniciando Broker MQTT 3.1.1 local en 0.0.0.0:1883..."
    nohup "${BE_PY}" "${REPO_ROOT}/mosquitto/local_mqtt_broker.py" --host 0.0.0.0 --port 1883 >"${LOG_DIR}/mqtt-broker.out.log" 2>"${LOG_DIR}/mqtt-broker.err.log" &
    MQTT_PID=$!
  fi
  wait_tcp 1883 20
  log_ok "Broker MQTT activo en mqtt://0.0.0.0:1883"
fi

log_step "Iniciando AI Service (:8001)..."
(cd "${REPO_ROOT}/ai-service" && AI_HOST=0.0.0.0 AI_PORT=8001 nohup "${AI_PY}" -m uvicorn app.main:app --host 0.0.0.0 --port 8001 >"${LOG_DIR}/ai-service.out.log" 2>"${LOG_DIR}/ai-service.err.log" &)
wait_http "http://127.0.0.1:8001/health" 40
log_ok "AI Service activo en http://localhost:8001"

log_step "Iniciando Backend Core SCADA (:8000)..."
(cd "${REPO_ROOT}/backend" && BACKEND_HOST=0.0.0.0 BACKEND_PORT=8000 AI_SERVICE_URL=http://127.0.0.1:8001 SIMULATOR_URL=http://127.0.0.1:8002 MQTT_ENABLED=true MQTT_HOST=127.0.0.1 MQTT_PORT=1883 AUTO_SEED_ON_STARTUP="${SEED_DEMO}" nohup "${BE_PY}" -m uvicorn app.main:app --host 0.0.0.0 --port 8000 >"${LOG_DIR}/backend.out.log" 2>"${LOG_DIR}/backend.err.log" &)
wait_http "http://127.0.0.1:8000/health" 40
log_ok "Backend Core activo en http://localhost:8000"

log_step "Iniciando Simulator Control API (:8002, standby=${AUTO_SIM})..."
(cd "${REPO_ROOT}" && SIMULATOR_HOST=0.0.0.0 SIMULATOR_PORT=8002 BACKEND_URL=http://127.0.0.1:8000 MOTOR_ID=motor_01 PUBLISH_INTERVAL_SEC=1.0 SIMULATOR_AUTO_PUBLISH="${AUTO_SIM}" nohup "${SIM_PY}" -m uvicorn simulator.app:app --host 0.0.0.0 --port 8002 >"${LOG_DIR}/simulator.out.log" 2>"${LOG_DIR}/simulator.err.log" &)
wait_http "http://127.0.0.1:8002/health" 40
log_ok "Simulator API lista en http://localhost:8002"

log_step "Iniciando Frontend Dashboard (:5173)..."
(cd "${REPO_ROOT}/frontend" && VITE_API_URL=http://localhost:8000 VITE_WS_URL=ws://localhost:8000/ws/telemetry VITE_SIMULATOR_URL=http://localhost:8002 nohup ./node_modules/.bin/vite --host 0.0.0.0 --port 5173 --strictPort >"${LOG_DIR}/frontend.out.log" 2>"${LOG_DIR}/frontend.err.log" &)
wait_http "http://127.0.0.1:5173" 40
log_ok "Frontend activo en http://localhost:5173"

cat > "${PID_FILE}" <<EOF
{"mqtt_pid":${MQTT_PID},"started_at":"$(date -u +%Y-%m-%dT%H:%M:%SZ)"}
EOF

echo ""
echo "========================================================================="
echo "  PLATAFORMA SCADA IOT MQTT — SENSORES REALES ESP32 (PI2-GP-2026-8S)"
echo "  MQTT Broker   : mqtt://0.0.0.0:1883 (motores/motor_01/#)"
echo "  Dashboard Web : http://localhost:5173"
echo "  Backend MQTT  : http://localhost:8000/api/v1/mqtt/status"
echo "  AI Service    : http://localhost:8001/docs"
echo "  Prueba MQTT   : python -m simulator.mqtt_test_publisher --scenario normal"
echo "  Detener todo  : ./start_dev.sh stop"
echo "========================================================================="
