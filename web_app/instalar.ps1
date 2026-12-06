# Dados Futebol | Atualizacao Campeonatos + Estatisticas | PowerShell 5.1+
# Nao altera nenhum arquivo Python; backup e rollback em caso de erro.
[CmdletBinding()]
param(
  [string]$Projeto = 'C:\Users\stefano.faria\Desktop\analise_dados\dados_futebol\jogos_ogol\web_app'
)
$ErrorActionPreference = 'Stop'
$path = [System.IO.Path]::GetFullPath($Projeto)
if (-not (Test-Path -LiteralPath $path -PathType Container)) {
  throw "Pasta do projeto nao encontrada: $path"
}
foreach ($check in @('app.py','static\css\premium.css','templates\stats.html','static\js\stats.js','static\js\shell.js')) {
  if (-not (Test-Path -LiteralPath (Join-Path $path $check) -PathType Leaf)) {
    throw "Estrutura premium incompleta. Arquivo necessario: $check"
  }
}
$arquivos = @(
 'static\campeonatos.html',
 'static\css\campeonatos.css',
 'static\js\campeonatos.js',
 'static\js\shell.js',
 'static\css\stats-extra.css',
 'static\js\stats-extra.js',
 'templates\stats.html'
)
$templates = @(
 'templates\index.html','templates\club.html', 'templates\clubes.html',
 'templates\directory.html','templates\entity.html',
 'templates\league.html','templates\match.html'
)
foreach ($rel in $arquivos) {
 if (-not (Test-Path -LiteralPath (Join-Path $PSScriptRoot $rel) -PathType Leaf)) {
   throw "O ZIP nao contem: $rel"
 }
}
foreach ($rel in $templates) {
 if (-not (Test-Path -LiteralPath (Join-Path $path $rel) -PathType Leaf)) {
   throw "Template de origem nao encontrado: $rel"
 }
}
$jsStats = Get-Content -LiteralPath (Join-Path $path 'static\js\stats.js') -Raw -Encoding UTF8
if ($jsStats -notmatch 'renderColetivas' -or $jsStats -notmatch 'data-grupo') {
  throw 'stats.js nao corresponde a versao esperada do projeto. Instalacao interrompida sem alteracoes.'
}
$stamp=Get-Date -Format 'yyyyMMdd-HHmmss-fff'
$backup=Join-Path $path ('.df-atualizacoes-backups\'+$stamp)
$backupFiles=Join-Path $backup 'files'
New-Item -ItemType Directory -Path $backupFiles -Force | Out-Null
$manifesto=@()
$todos=@($arquivos+$templates | Select-Object -Unique)
foreach ($rel in $todos) {
 $source=Join-Path $path $rel
 $existe=Test-Path -LiteralPath $source -PathType Leaf
 $manifesto += [pscustomobject]@{path=$rel;existed=$existe}
 if ($existe) {
   $dest=Join-Path $backupFiles $rel
   New-Item -ItemType Directory -Path ([IO.Path]::GetDirectoryName($dest)) -Force | Out-Null
   Copy-Item -LiteralPath $source -Destination $dest -Force
 }
}
$manifesto | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $backup 'manifest.json') -Encoding UTF8
try {
 foreach ($rel in $arquivos) {
   $dest=Join-Path $path $rel
   New-Item -ItemType Directory -Path ([IO.Path]::GetDirectoryName($dest)) -Force | Out-Null
   Copy-Item -LiteralPath (Join-Path $PSScriptRoot $rel) -Destination $dest -Force
   Write-Host "Instalado: $rel" -ForegroundColor Green
 }
 foreach ($rel in $templates) {
   $file=Join-Path $path $rel
   $html=Get-Content -LiteralPath $file -Raw -Encoding UTF8
   $updated = [regex]::Replace($html,'shell\.js\?v=[a-zA-Z0-9._-]+','shell.js?v=stats-v2')
   if ($updated -ne $html) {
     Set-Content -LiteralPath $file -Value $updated -Encoding UTF8 -NoNewline
     Write-Host "Cache atualizado: $rel" -ForegroundColor Cyan
   }
 }
 $statsPath = Join-Path $path 'templates\stats.html'
 $statsText = Get-Content -LiteralPath $statsPath -Raw -Encoding UTF8
 if ($statsText -notmatch 'stats-extra.js' -or $statsText -notmatch 'stats-extra.css') {
   throw 'O template de estatisticas instalado nao contem as extensoes esperadas.'
 }
} catch {
 Write-Warning "Falha: $($_.Exception.Message). Revertendo arquivos..."
 foreach ($entry in $manifesto) {
   $dest=Join-Path $path $entry.path
   $save=Join-Path $backupFiles $entry.path
   if ($entry.existed -and (Test-Path -LiteralPath $save -PathType Leaf)) {
     Copy-Item -LiteralPath $save -Destination $dest -Force
   } elseif ((-not $entry.existed) -and (Test-Path -LiteralPath $dest -PathType Leaf)) {
     Remove-Item -LiteralPath $dest -Force
   }
 }
 throw
}
Write-Host ''
Write-Host 'Atualizacao concluida. Nenhuma alteracao no backend.' -ForegroundColor Green
Write-Host "Backup: $backup"
Write-Host 'Estatisticas: http://localhost:8000/estatisticas'
Write-Host 'Campeonatos: http://localhost:8000/static/campeonatos.html'
Write-Host 'Atualize o navegador com Ctrl+F5.'
