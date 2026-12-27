# Execução diária automatizada do Futebol em Dados no Windows:
#   1) Coleta incremental de jogos novos no Sofascore -> MotherDuck (main.py)
#   2) Pré-aquecimento dos snapshots de cache na nuvem (_app_cache + _talentos_perfis) para a Vercel
#   3) Envio de e-mail de confirmação com a lista de jogos novos inseridos (Data | Mandante | Placar | Visitante)

param(
    [switch]$SomenteTesteEmail,
    [string]$Torneios = ""
)

$ErrorActionPreference = 'Continue'
$Root = $PSScriptRoot
$LogDir = Join-Path $Root 'backups_logs'
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}
$LogFile = Join-Path $LogDir 'coleta_diaria_windows.log'

function Write-Log {
    param([string]$Msg)
    $ts = (Get-Date).ToString('yyyy-MM-dd HH:mm:ss')
    $line = "[$ts] $Msg"
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
    Write-Output $line
}

# Carrega variáveis do .env local (MOTHERDUCK_TOKEN, MOTHERDUCK_DB, GMAIL_APP_PASSWORD, etc.)
$EnvFile = Join-Path $Root '.env'
if (Test-Path $EnvFile) {
    foreach ($raw in Get-Content $EnvFile -Encoding UTF8) {
        $line = $raw.Trim()
        if (-not $line -or $line.StartsWith('#') -or ($line -notmatch '=')) { continue }
        $parts = $line.Split('=', 2)
        $k = $parts[0].Trim()
        $v = $parts[1].Trim().Trim('"').Trim("'")
        if ($k -and -not [Environment]::GetEnvironmentVariable($k, 'Process')) {
            [Environment]::SetEnvironmentVariable($k, $v, 'Process')
        }
    }
}

$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) {
    Write-Log "ERRO: Executável 'python' não encontrado no PATH."
    exit 1
}

Set-Location $Root
$env:PYTHONUNBUFFERED = '1'
if (-not $env:GMAIL_USER) { $env:GMAIL_USER = 'stefanobrunofaria@gmail.com' }
if (-not $env:EMAIL_TO)   { $env:EMAIL_TO   = 'stefanobrunofaria@gmail.com' }

if ($SomenteTesteEmail) {
    Write-Log "=== Teste de envio de e-mail ==="
    & $py -u main.py --testar-email 2>&1 | Tee-Object -FilePath $LogFile -Append
    exit $LASTEXITCODE
}

Write-Log "======================================================================"
Write-Log "Iniciando coleta diária Futebol em Dados (main.py)"
Write-Log "======================================================================"

$coletaExit = 0
try {
    if ($Torneios.Trim()) {
        & $py -u main.py --torneios $Torneios.Trim() 2>&1 | Tee-Object -FilePath $LogFile -Append
    } else {
        & $py -u main.py 2>&1 | Tee-Object -FilePath $LogFile -Append
    }
    $coletaExit = $LASTEXITCODE
} catch {
    Write-Log "Exceção na execução de main.py: $($_.Exception.Message)"
    $coletaExit = 1
}

Write-Log "main.py finalizado com código de saída: $coletaExit"

if ($coletaExit -eq 0) {
    Write-Log "Atualizando cache pré-computado na nuvem (_app_cache e _talentos_perfis) para a Vercel..."
    try {
        & $py -u (Join-Path $Root 'web_app\scripts\aquecer_cache_nuvem.py') 2>&1 | Tee-Object -FilePath $LogFile -Append
        Write-Log "aquecer_cache_nuvem.py finalizado com código: $LASTEXITCODE"
    } catch {
        Write-Log "Aviso: falha ao atualizar cache na nuvem: $($_.Exception.Message)"
    }
}

$env:COLETA_STEP_OUTCOME = if ($coletaExit -eq 0) { 'success' } else { 'failure' }
$env:JOB_STATUS = $env:COLETA_STEP_OUTCOME

if ($env:GMAIL_APP_PASSWORD) {
    Write-Log "Enviando e-mail de relatório da coleta..."
    & $py -u main.py --enviar-email 2>&1 | Tee-Object -FilePath $LogFile -Append
    Write-Log "Envio de e-mail finalizado com código: $LASTEXITCODE"
} else {
    Write-Log "AVISO: GMAIL_APP_PASSWORD não encontrado no .env — adicione GMAIL_APP_PASSWORD=... no .env para receber o e-mail automático."
}

Write-Log "=== Rotina diária encerrada ==="
exit $coletaExit
