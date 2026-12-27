# Registra (ou atualiza) a tarefa diária no Agendador de Tarefas do Windows:
#   - Nome: FutebolEmDados_ColetaDiaria
#   - Horário: todos os dias às 04:00 (horário local)
#   - StartWhenAvailable: se o PC estiver desligado/suspenso às 04:00, executa automaticamente assim que ligar.

$ErrorActionPreference = 'Stop'
$TaskName = 'FutebolEmDados_ColetaDiaria'
$ScriptPath = Join-Path $PSScriptRoot 'executar_coleta_diaria.ps1'

if (-not (Test-Path $ScriptPath)) {
    throw "Script não encontrado: $ScriptPath"
}

$Action = New-ScheduledTaskAction `
    -Execute 'powershell.exe' `
    -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$ScriptPath`"" `
    -WorkingDirectory $PSScriptRoot

$Trigger = New-ScheduledTaskTrigger -Daily -At '04:00'

$Settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 4) `
    -MultipleInstances IgnoreNew

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Description 'Coleta diária do Futebol em Dados (main.py), atualização do cache na nuvem (Vercel/MotherDuck) e relatório por e-mail às 04:00.' `
    -Force | Out-Null

$info = Get-ScheduledTaskInfo -TaskName $TaskName
Write-Output "Tarefa '$TaskName' registrada com sucesso!"
Write-Output "Próxima execução agendada: $($info.NextRunTime)"
Write-Output "Script executado: $ScriptPath"
