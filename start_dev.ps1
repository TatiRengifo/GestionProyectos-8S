<#
.SYNOPSIS
    Arranque y parada nativa de la plataforma SCADA IoT de Motores con Broker MQTT real (PI2-GP-2026-8S).
.DESCRIPTION
    Sin requerir Docker Desktop:
    1. Crea entornos virtuales (.venv) e instala dependencias en ai-service, backend y simulator.
    2. Entrena el modelo de IA de 3 sensores (DS18B20 + ADXL345 + HALL) si falta el artefacto (.joblib).
    3. Inicia un Broker MQTT en 0.0.0.0:1883 (Eclipse Mosquitto si esta instalado, o mosquitto/local_mqtt_broker.py).
    4. Por defecto NO inserta datos simulados (AUTO_SEED_ON_STARTUP=false y SIMULATOR_AUTO_PUBLISH=false)
       para priorizar datos reales de la ESP32 / pruebas MQTT; use -SeedDemo o -AutoSimulate si lo desea.
    5. Inicia ai-service (:8001), backend (:8000), simulator en standby (:8002) y frontend (:5173).
.EXAMPLE
    .\start_dev.ps1                 # Inicia Broker MQTT :1883 + AI + Backend + Simulator (standby) + Frontend
    .\start_dev.ps1 -ResetDb        # Limpia BD SQLite previa y arranca 100% limpia esperando sensores MQTT
    .\start_dev.ps1 -SeedDemo       # Siembra opcionalmente el dataset demo de 7 dias
    .\start_dev.ps1 -Stop           # Detiene todos los procesos iniciados y libera puertos
    .\start_dev.ps1 status          # Muestra el estado actual de los 5 servicios (:1883, :8001, :8000, :8002, :5173)
#>
param(
    [Parameter(Position = 0)]
    [ValidateSet("start", "stop", "status", "restart")]
    [string]$Action = "start",

    [switch]$Stop,
    [switch]$SkipVenvSetup,
    [switch]$Foreground,
    [switch]$SeedDemo,
    [switch]$AutoSimulate,
    [switch]$ResetDb
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$PidFile  = Join-Path $RepoRoot ".dev_pids.json"
$LogDir   = Join-Path $RepoRoot ".dev_logs"
$ToolsDir = Join-Path $RepoRoot ".tools"

if ($Stop) {
    $Action = "stop"
}

$HttpServicePorts = @(8001, 8000, 8002, 5173)

function Write-Step([string]$Message) {
    Write-Host "[PI2-DEV] $Message" -ForegroundColor Cyan
}

function Write-Ok([string]$Message) {
    Write-Host "  [OK] $Message" -ForegroundColor Green
}

function Write-Warn([string]$Message) {
    Write-Host "  [WARN] $Message" -ForegroundColor Yellow
}

function Stop-ProcessTree([int]$ProcessId) {
    if ($ProcessId -le 0) { return }
    $children = Get-CimInstance Win32_Process -Filter "ParentProcessId = $ProcessId" -ErrorAction SilentlyContinue
    foreach ($child in $children) {
        Stop-ProcessTree -ProcessId ([int]$child.ProcessId)
    }
    Stop-Process -Id $ProcessId -Force -ErrorAction SilentlyContinue
}

function Test-TcpPort([string]$HostAddr = "127.0.0.1", [int]$Port, [int]$TimeoutMs = 600) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $iar = $client.BeginConnect($HostAddr, $Port, $null, $null)
        $wait = $iar.AsyncWaitHandle.WaitOne($TimeoutMs, $false)
        if ($wait -and $client.Connected) {
            $client.EndConnect($iar)
            return $true
        }
        return $false
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

function Wait-TcpPort([string]$HostAddr = "127.0.0.1", [int]$Port, [int]$TimeoutSeconds = 20) {
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-TcpPort -HostAddr $HostAddr -Port $Port -TimeoutMs 500) {
            return $true
        }
        Start-Sleep -Milliseconds 300
    }
    return $false
}

function Stop-DevStack {
    Write-Step "Deteniendo servicios nativos de la plataforma..."

    if (Test-Path $PidFile) {
        try {
            $saved = Get-Content $PidFile -Raw | ConvertFrom-Json
            foreach ($prop in $saved.PSObject.Properties) {
                $procId = [int]$prop.Value.pid
                if ($procId -gt 0) {
                    Stop-ProcessTree -ProcessId $procId
                    Write-Ok "Proceso '$($prop.Name)' (PID $procId) detenido."
                }
            }
        } catch {
            Write-Warn "No se pudo leer .dev_pids.json limpiamente: $($_.Exception.Message)"
        }
        Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
    }

    foreach ($port in $HttpServicePorts) {
        $conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
        foreach ($conn in $conns) {
            if ($conn.OwningProcess -gt 4) {
                Stop-ProcessTree -ProcessId ([int]$conn.OwningProcess)
                Write-Ok "Puerto $port liberado (PID $($conn.OwningProcess))."
            }
        }
    }

    # Liberar 1883 si pertenece a un proceso local_mqtt_broker o mosquitto lanzado en usuario actual
    $mqttConns = Get-NetTCPConnection -LocalPort 1883 -State Listen -ErrorAction SilentlyContinue
    foreach ($mc in $mqttConns) {
        if ($mc.OwningProcess -gt 4) {
            $procInfo = Get-CimInstance Win32_Process -Filter "ProcessId = $($mc.OwningProcess)" -ErrorAction SilentlyContinue
            if ($procInfo -and ($procInfo.CommandLine -match "local_mqtt_broker|mosquitto\.conf")) {
                Stop-ProcessTree -ProcessId ([int]$mc.OwningProcess)
                Write-Ok "Broker MQTT local en puerto 1883 detenido (PID $($mc.OwningProcess))."
            }
        }
    }

    Start-Sleep -Milliseconds 600
    Write-Ok "Todos los servicios gestionados de la plataforma han sido detenidos."
}

function Test-HttpReady([string]$Url, [int]$TimeoutSeconds = 45) {
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3 -ErrorAction Stop
            if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 400) {
                return $true
            }
        } catch {
            Start-Sleep -Milliseconds 400
        }
    }
    return $false
}

function Show-DevStatus {
    Write-Step "Estado actual de servicios SCADA MQTT (PI2-GP-2026-8S):"
    if (Test-TcpPort -HostAddr "127.0.0.1" -Port 1883) {
        Write-Ok "MQTT Broker [puerto 1883] -> ACTIVO (mqtt://0.0.0.0:1883)"
    } else {
        Write-Warn "MQTT Broker [puerto 1883] -> DETENIDO"
    }

    $checks = @(
        @{ Name = "AI Service (3-Sensor ML)"; Port = 8001; Url = "http://127.0.0.1:8001/health" },
        @{ Name = "Backend Core SCADA"; Port = 8000; Url = "http://127.0.0.1:8000/health" },
        @{ Name = "Simulator (Standby/Tools)"; Port = 8002; Url = "http://127.0.0.1:8002/health" },
        @{ Name = "Frontend Dashboard"; Port = 5173; Url = "http://127.0.0.1:5173" }
    )
    foreach ($c in $checks) {
        $ok = Test-HttpReady -Url $c.Url -TimeoutSeconds 2
        if ($ok) {
            Write-Ok "$($c.Name) [puerto $($c.Port)] -> ACTIVO ($($c.Url))"
        } else {
            Write-Warn "$($c.Name) [puerto $($c.Port)] -> DETENIDO"
        }
    }
}

function Ensure-PythonVenv([string]$ServiceName, [string]$ServiceDir, [string]$ImportProbe) {
    $venvDir = Join-Path $ServiceDir ".venv"
    $venvPy  = Join-Path $venvDir "Scripts\python.exe"
    $reqFile = Join-Path $ServiceDir "requirements.txt"

    if (-not (Test-Path $venvPy)) {
        Write-Step "Creando entorno virtual para $ServiceName..."
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        & python -m venv $venvDir
        $venvExit = $LASTEXITCODE
        $ErrorActionPreference = $prevEap
        if ($venvExit -ne 0) {
            throw "Fallo al crear el entorno virtual en $venvDir"
        }
    }

    if (-not $SkipVenvSetup) {
        $prevEap = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        & $venvPy -c $ImportProbe >$null 2>$null
        $probeExit = $LASTEXITCODE
        $ErrorActionPreference = $prevEap

        if ($probeExit -ne 0) {
            Write-Step "Instalando dependencias de $ServiceName desde requirements.txt..."
            $prevEap = $ErrorActionPreference
            $ErrorActionPreference = "Continue"
            & $venvPy -m pip install --disable-pip-version-check -q -r $reqFile
            $pipExit = $LASTEXITCODE
            $ErrorActionPreference = $prevEap
            if ($pipExit -ne 0) {
                throw "Fallo al instalar dependencias de $ServiceName"
            }
        }
    }

    Write-Ok "$ServiceName venv verificado ($venvPy)"
    return $venvPy
}

function Resolve-NodeDirectory {
    $cmd = Get-Command node -ErrorAction SilentlyContinue
    if ($cmd) {
        return (Split-Path -Parent $cmd.Source)
    }

    if (Test-Path $ToolsDir) {
        $localNode = Get-ChildItem -Path $ToolsDir -Recurse -Filter "node.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($localNode) {
            return $localNode.DirectoryName
        }
    }

    $brainRoot = Join-Path $env:USERPROFILE ".gemini\antigravity\brain"
    if (Test-Path $brainRoot) {
        $cachedNode = Get-ChildItem -Path $brainRoot -Recurse -Filter "node.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($cachedNode) {
            return $cachedNode.DirectoryName
        }
    }

    Write-Step "Node.js no detectado en PATH; descargando Node.js v20.18.3 portable en .tools/ (sin modificar el sistema)..."
    New-Item -ItemType Directory -Force -Path $ToolsDir | Out-Null
    $nodeVersion = "v20.18.3"
    $zipPath = Join-Path $ToolsDir "node-$nodeVersion-win-x64.zip"
    $url = "https://nodejs.org/dist/$nodeVersion/node-$nodeVersion-win-x64.zip"
    Invoke-WebRequest -Uri $url -OutFile $zipPath -UseBasicParsing
    Expand-Archive -Path $zipPath -DestinationPath $ToolsDir -Force
    Remove-Item $zipPath -Force -ErrorAction SilentlyContinue

    $downloadedNode = Join-Path $ToolsDir "node-$nodeVersion-win-x64\node.exe"
    if (-not (Test-Path $downloadedNode)) {
        throw "No se pudo aprovisionar Node.js portable en $ToolsDir"
    }
    return (Split-Path -Parent $downloadedNode)
}

function Resolve-MosquittoExecutable {
    $cmd = Get-Command mosquitto -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    foreach ($candidate in @("C:\Program Files\mosquitto\mosquitto.exe", "C:\Program Files (x86)\mosquitto\mosquitto.exe")) {
        if (Test-Path $candidate) { return $candidate }
    }
    return $null
}

if ($Action -eq "stop") {
    Stop-DevStack
    exit 0
}

if ($Action -eq "status") {
    Show-DevStatus
    exit 0
}

if ($Action -eq "restart") {
    Stop-DevStack
}

Stop-DevStack
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

$AiDir       = Join-Path $RepoRoot "ai-service"
$BackendDir  = Join-Path $RepoRoot "backend"
$SimDir      = Join-Path $RepoRoot "simulator"
$FrontendDir = Join-Path $RepoRoot "frontend"
$MosqDir     = Join-Path $RepoRoot "mosquitto"

# 1. Preparar entornos virtuales Python
$AiPy      = Ensure-PythonVenv -ServiceName "ai-service" -ServiceDir $AiDir -ImportProbe "import fastapi, uvicorn, sklearn, scipy, joblib"
$BackendPy = Ensure-PythonVenv -ServiceName "backend" -ServiceDir $BackendDir -ImportProbe "import fastapi, uvicorn, sqlalchemy, httpx, websockets, paho.mqtt"
$SimPy     = Ensure-PythonVenv -ServiceName "simulator" -ServiceDir $SimDir -ImportProbe "import fastapi, uvicorn, httpx, paho.mqtt"

# 2. Entrenar modelo de IA de 3 sensores si no existe el artefacto validado
$Model3Vars = Join-Path $AiDir "artifacts\motor_fault_model_3vars.joblib"
$ModelBase  = Join-Path $AiDir "artifacts\motor_fault_model.joblib"
if ((-not (Test-Path $Model3Vars)) -or (-not (Test-Path $ModelBase))) {
    Write-Step "Artefacto ML no encontrado. Ejecutando entrenamiento determinista (SEED=42)..."
    Push-Location $AiDir
    try {
        & $AiPy train.py
        if ($LASTEXITCODE -ne 0) { throw "Error entrenando el modelo de IA" }
    } finally {
        Pop-Location
    }
}
Write-Ok "Modelo predictivo 3-sensores validado ($Model3Vars)"

# 3. Preparar base de datos SQLite (SIN datos simulados por defecto en Fase 3)
$DataDir = Join-Path $BackendDir "data"
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $BackendDir "logs") | Out-Null

if ($ResetDb) {
    Write-Step "Limpiando base de datos previa (-ResetDb) para iniciar exclusivamente con mediciones reales..."
    Get-ChildItem -Path $DataDir -Filter "*.db*" -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue
}

if ($SeedDemo) {
    Write-Step "Sembrando dataset demostrativo de 7 dias (-SeedDemo solicitado explicitamente)..."
    Push-Location $BackendDir
    try {
        & $BackendPy seed.py
        if ($LASTEXITCODE -ne 0) { throw "Error al ejecutar backend/seed.py" }
    } finally {
        Pop-Location
    }
    Write-Ok "Semilla demostrativa cargada"
} else {
    Write-Ok "Modo Datos Reales activo (AUTO_SEED_ON_STARTUP=false; sin valores simulados)"
}

# 4. Preparar Node.js y dependencias de Frontend
$NodeDir = Resolve-NodeDirectory
$env:PATH = "$NodeDir;$env:PATH"
$NpmCmd = Join-Path $NodeDir "npm.cmd"
if (-not (Test-Path $NpmCmd)) {
    $NpmCmd = "npm"
}
Write-Ok "Node.js activo desde: $NodeDir ($(& node --version))"

$NodeModulesDir = Join-Path $FrontendDir "node_modules"
if (-not (Test-Path $NodeModulesDir)) {
    Write-Step "Instalando paquetes NPM del Dashboard Web..."
    Push-Location $FrontendDir
    try {
        & $NpmCmd install --no-audit --no-fund
        if ($LASTEXITCODE -ne 0) { throw "Error en npm install de frontend" }
    } finally {
        Pop-Location
    }
}
Write-Ok "Dependencias de frontend listas"

$PidsRecord = @{}

# 5. Garantizar Broker MQTT activo en 0.0.0.0:1883
if (Test-TcpPort -HostAddr "127.0.0.1" -Port 1883) {
    Write-Ok "Broker MQTT externo ya activo en puerto 1883 (reutilizando instancia existente)"
} else {
    $mosqExe = Resolve-MosquittoExecutable
    if ($mosqExe) {
        Write-Step "Iniciando Eclipse Mosquitto en 0.0.0.0:1883..."
        $mosqConf = Join-Path $MosqDir "mosquitto.conf"
        $mqttProc = Start-Process -FilePath $mosqExe `
            -ArgumentList @("-c", $mosqConf, "-v") `
            -WorkingDirectory $RepoRoot `
            -RedirectStandardOutput (Join-Path $LogDir "mqtt-broker.out.log") `
            -RedirectStandardError  (Join-Path $LogDir "mqtt-broker.err.log") `
            -WindowStyle Hidden -PassThru
    } else {
        Write-Step "Mosquitto no instalado en el sistema; iniciando Broker MQTT 3.1.1 local (0.0.0.0:1883)..."
        $localBrokerPy = Join-Path $MosqDir "local_mqtt_broker.py"
        $mqttProc = Start-Process -FilePath $BackendPy `
            -ArgumentList @($localBrokerPy, "--host", "0.0.0.0", "--port", "1883") `
            -WorkingDirectory $RepoRoot `
            -RedirectStandardOutput (Join-Path $LogDir "mqtt-broker.out.log") `
            -RedirectStandardError  (Join-Path $LogDir "mqtt-broker.err.log") `
            -WindowStyle Hidden -PassThru
    }
    $PidsRecord["mqtt-broker"] = @{ pid = $mqttProc.Id; port = 1883 }
    if (-not (Wait-TcpPort -HostAddr "127.0.0.1" -Port 1883 -TimeoutSeconds 20)) {
        throw "El Broker MQTT no abrio el puerto 1883. Revise .dev_logs/mqtt-broker.err.log"
    }
    Write-Ok "Broker MQTT operativo en mqtt://0.0.0.0:1883 (PID $($mqttProc.Id))"
}

# 6. Lanzar AI Service (:8001)
Write-Step "Iniciando AI Service en puerto 8001..."
$env:AI_HOST = "0.0.0.0"
$env:AI_PORT = "8001"
$aiProc = Start-Process -FilePath $AiPy `
    -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001") `
    -WorkingDirectory $AiDir `
    -RedirectStandardOutput (Join-Path $LogDir "ai-service.out.log") `
    -RedirectStandardError  (Join-Path $LogDir "ai-service.err.log") `
    -WindowStyle Hidden -PassThru
$PidsRecord["ai-service"] = @{ pid = $aiProc.Id; port = 8001 }

if (-not (Test-HttpReady -Url "http://127.0.0.1:8001/health" -TimeoutSeconds 40)) {
    throw "AI Service no respondio en http://127.0.0.1:8001/health. Revise .dev_logs/ai-service.err.log"
}
Write-Ok "AI Service operativo en http://localhost:8001 (PID $($aiProc.Id))"

# 7. Lanzar Backend Core (:8000) conectado a MQTT :1883
Write-Step "Iniciando Backend Core SCADA en puerto 8000..."
$env:BACKEND_HOST          = "0.0.0.0"
$env:BACKEND_PORT          = "8000"
$env:AI_SERVICE_URL        = "http://127.0.0.1:8001"
$env:SIMULATOR_URL         = "http://127.0.0.1:8002"
$env:MQTT_ENABLED          = "true"
$env:MQTT_HOST             = "127.0.0.1"
$env:MQTT_PORT             = "1883"
$env:NODE_TIMEOUT_SECONDS  = "5.0"
$env:AUTO_SEED_ON_STARTUP  = $(if ($SeedDemo) { "true" } else { "false" })
$backendProc = Start-Process -FilePath $BackendPy `
    -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000") `
    -WorkingDirectory $BackendDir `
    -RedirectStandardOutput (Join-Path $LogDir "backend.out.log") `
    -RedirectStandardError  (Join-Path $LogDir "backend.err.log") `
    -WindowStyle Hidden -PassThru
$PidsRecord["backend"] = @{ pid = $backendProc.Id; port = 8000 }

if (-not (Test-HttpReady -Url "http://127.0.0.1:8000/health" -TimeoutSeconds 40)) {
    throw "Backend Core no respondio en http://127.0.0.1:8000/health. Revise .dev_logs/backend.err.log"
}
Write-Ok "Backend Core operativo en http://localhost:8000 (PID $($backendProc.Id))"

# 8. Lanzar Simulator API (:8002) en modo Standby bajo demanda por defecto
Write-Step "Iniciando Simulator Control API en puerto 8002 (auto-publish=$(if ($AutoSimulate) {'true'} else {'false'}))..."
New-Item -ItemType Directory -Force -Path (Join-Path $SimDir "buffer") | Out-Null
$env:SIMULATOR_HOST         = "0.0.0.0"
$env:SIMULATOR_PORT         = "8002"
$env:BACKEND_URL            = "http://127.0.0.1:8000"
$env:MOTOR_ID               = "motor_01"
$env:PUBLISH_INTERVAL_SEC   = "1.0"
$env:SIMULATOR_AUTO_PUBLISH = $(if ($AutoSimulate) { "true" } else { "false" })
$simProc = Start-Process -FilePath $SimPy `
    -ArgumentList @("-m", "uvicorn", "simulator.app:app", "--host", "0.0.0.0", "--port", "8002") `
    -WorkingDirectory $RepoRoot `
    -RedirectStandardOutput (Join-Path $LogDir "simulator.out.log") `
    -RedirectStandardError  (Join-Path $LogDir "simulator.err.log") `
    -WindowStyle Hidden -PassThru
$PidsRecord["simulator"] = @{ pid = $simProc.Id; port = 8002 }

if (-not (Test-HttpReady -Url "http://127.0.0.1:8002/health" -TimeoutSeconds 40)) {
    throw "Simulator no respondio en http://127.0.0.1:8002/health. Revise .dev_logs/simulator.err.log"
}
Write-Ok "Simulator API lista en http://localhost:8002 (PID $($simProc.Id))"

# 9. Lanzar Frontend Dashboard (:5173)
Write-Step "Iniciando Frontend Dashboard (Vite) en puerto 5173..."
$env:VITE_API_URL       = "http://localhost:8000"
$env:VITE_WS_URL        = "ws://localhost:8000/ws/telemetry"
$env:VITE_SIMULATOR_URL = "http://localhost:8002"
$ViteJs = Join-Path $FrontendDir "node_modules\vite\bin\vite.js"
$NodeExe = Join-Path $NodeDir "node.exe"
$feProc = Start-Process -FilePath $NodeExe `
    -ArgumentList @($ViteJs, "--host", "0.0.0.0", "--port", "5173", "--strictPort") `
    -WorkingDirectory $FrontendDir `
    -RedirectStandardOutput (Join-Path $LogDir "frontend.out.log") `
    -RedirectStandardError  (Join-Path $LogDir "frontend.err.log") `
    -WindowStyle Hidden -PassThru
$PidsRecord["frontend"] = @{ pid = $feProc.Id; port = 5173 }

if (-not (Test-HttpReady -Url "http://127.0.0.1:5173" -TimeoutSeconds 40)) {
    throw "Frontend no respondio en http://127.0.0.1:5173. Revise .dev_logs/frontend.err.log"
}
Write-Ok "Frontend Dashboard operativo en http://localhost:5173 (PID $($feProc.Id))"

$PidsRecord | ConvertTo-Json -Depth 4 | Set-Content -Path $PidFile -Encoding UTF8

Write-Host ""
Write-Host "=========================================================================" -ForegroundColor Green
Write-Host "  PLATAFORMA SCADA IOT MQTT — SENSORES REALES ESP32 (PI2-GP-2026-8S)" -ForegroundColor Green
Write-Host "=========================================================================" -ForegroundColor Green
Write-Host "  MQTT Broker (ESP32 Wi-Fi): mqtt://0.0.0.0:1883 (motores/motor_01/#)"
Write-Host "  Dashboard Web (UI)       : http://localhost:5173"
Write-Host "  Backend Core API + MQTT  : http://localhost:8000/api/v1/mqtt/status"
Write-Host "  WebSocket Telemetria     : ws://localhost:8000/ws/telemetry"
Write-Host "  AI Service (3-Sensores)  : http://localhost:8001/docs"
Write-Host "  Publicador Prueba MQTT   : python -m simulator.mqtt_test_publisher --scenario normal"
Write-Host "-------------------------------------------------------------------------"
Write-Host "  Para verificar estado    : .\start_dev.ps1 status"
Write-Host "  Para detener todo        : .\start_dev.ps1 -Stop"
Write-Host "=========================================================================" -ForegroundColor Green

if ($Foreground) {
    Write-Step "Modo -Foreground activo (Ctrl+C para detener todos los servicios)..."
    try {
        while ($true) {
            Start-Sleep -Seconds 2
        }
    } finally {
        Stop-DevStack
    }
}
