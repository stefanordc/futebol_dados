# Inicia ou reinicia o servidor FastAPI (app.py) em processo totalmente isolado do console do agy/CMD.
# Evita que sinais de console do Windows (CTRL_C_EVENT / CTRL_BREAK_EVENT) derrubem o Antigravity CLI.

$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
$OutLog = Join-Path $Root 'server.log'
$ErrLog = Join-Path $Root 'server.err.log'

# 1. Encerra qualquer processo escutando na porta 8000 usando Stop-Process -Force (sem CTRL_C_EVENT)
$conns = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
if ($conns) {
    $pids = $conns | Select-Object -ExpandProperty OwningProcess -Unique
    foreach ($p in $pids) {
        if ($p -and $p -gt 0) {
            try {
                Stop-Process -Id $p -Force -ErrorAction Stop
                Write-Output "Encerrado processo anterior na porta 8000 (PID $p)."
            } catch {
                Write-Warning "Nao foi possivel encerrar PID ${p}: $($_.Exception.Message)"
            }
        }
    }
    Start-Sleep -Milliseconds 600
}

# 2. Localiza o executavel Python
$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) {
    throw "Executavel 'python' nao encontrado no PATH."
}

# 3. Sobe o app.py em novo console oculto (grupo de console isolado do agy/terminal atual)
$proc = Start-Process `
    -FilePath $py `
    -ArgumentList 'app.py' `
    -WorkingDirectory $Root `
    -WindowStyle Hidden `
    -RedirectStandardOutput $OutLog `
    -RedirectStandardError $ErrLog `
    -PassThru

# 4. Aguarda o servidor responder em http://127.0.0.1:8000
$ok = $false
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Milliseconds 500
    if ($proc.HasExited) {
        break
    }
    try {
        $resp = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/' -UseBasicParsing -TimeoutSec 2
        if ($resp.StatusCode -eq 200) {
            $ok = $true
            break
        }
    } catch {
        # Ainda iniciando
    }
}

if ($ok) {
    Write-Output "Servidor iniciado com sucesso em http://127.0.0.1:8000 (PID $($proc.Id))."
    Write-Output "Logs: $OutLog | Erros: $ErrLog"
    exit 0
}

Write-Error "Servidor nao respondeu na porta 8000. Verifique $ErrLog."
if (Test-Path $ErrLog) {
    Get-Content $ErrLog -Tail 30
}
exit 1
