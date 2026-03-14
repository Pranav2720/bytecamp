param(
    [int]$Port = 8010,
    [switch]$NoReload
)

$ErrorActionPreference = "Stop"

# Prefer the exact Python executable used in this workspace.
$pythonExe = "C:/Users/Sahil/AppData/Local/Microsoft/WindowsApps/python3.12.exe"
if (-not (Test-Path $pythonExe)) {
    $pythonExe = "python"
}

Write-Host "[backend] Checking port $Port..."
$portConnections = Get-NetTCPConnection -LocalPort $Port -ErrorAction SilentlyContinue
if ($portConnections) {
    $procIds = $portConnections | Select-Object -ExpandProperty OwningProcess -Unique
    foreach ($procId in $procIds) {
        try {
            Write-Host "[backend] Stopping PID $procId using port $Port"
            Stop-Process -Id $procId -Force -ErrorAction Stop
        }
        catch {
            Write-Host "[backend] Could not stop PID ${procId}: $($_.Exception.Message)"
        }
    }
}

Start-Sleep -Milliseconds 800
$stillListening = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($stillListening) {
    $busyPid = ($stillListening | Select-Object -First 1).OwningProcess
    $busyProc = Get-CimInstance Win32_Process -Filter "ProcessId = $busyPid" -ErrorAction SilentlyContinue
    $name = if ($busyProc) { $busyProc.Name } else { "unknown" }
    Write-Host "[backend] Port $Port is still in use by PID $busyPid ($name)."
    Write-Host "[backend] Close that process and rerun this script."
    exit 1
}

Set-Location $PSScriptRoot

$args = @("-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "$Port")
if (-not $NoReload) {
    $args += "--reload"
}

Write-Host "[backend] Starting server on http://127.0.0.1:$Port"
Write-Host "[backend] Command: $pythonExe $($args -join ' ')"

& $pythonExe @args
