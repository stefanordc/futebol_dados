# Restaura somente os arquivos alterados na atualizacao mais recente.
[CmdletBinding()]
param(
 [string]$Projeto = 'C:\Users\stefano.faria\Desktop\analise_dados\dados_futebol\jogos_ogol\web_app',
 [string]$Backup = ''
)
$ErrorActionPreference='Stop'
$projetoPath=[IO.Path]::GetFullPath($Projeto)
if (-not $Backup) {
 $base=Join-Path $projetoPath '.df-atualizacoes-backups'
 if (-not (Test-Path -LiteralPath $base)) { throw "Backup nao encontrado: $base" }
 $latest=Get-ChildItem -LiteralPath $base -Directory | Sort-Object Name -Descending | Select-Object -First 1
 if (-not $latest) { throw 'Nao ha backups da atualizacao.' }
 $Backup=$latest.FullName
}
$manifest=Join-Path $Backup 'manifest.json'
if (-not (Test-Path -LiteralPath $manifest -PathType Leaf)) {throw "Manifesto nao encontrado: $manifest"}
$files=@(Get-Content -LiteralPath $manifest -Raw -Encoding UTF8 | ConvertFrom-Json)
foreach ($entry in $files) {
 $destination=Join-Path $projetoPath $entry.path
 $saved=Join-Path (Join-Path $Backup 'files') $entry.path
 if ($entry.existed) {
   if (-not (Test-Path -LiteralPath $saved -PathType Leaf)) {throw "Backup incompleto: $saved"}
   New-Item -ItemType Directory -Path ([IO.Path]::GetDirectoryName($destination)) -Force | Out-Null
   Copy-Item -LiteralPath $saved -Destination $destination -Force
 } elseif (Test-Path -LiteralPath $destination -PathType Leaf) {
   Remove-Item -LiteralPath $destination -Force
 }
 Write-Host "Restaurado: $($entry.path)" -ForegroundColor Green
}
Write-Host 'Restauracao concluida.' -ForegroundColor Green
