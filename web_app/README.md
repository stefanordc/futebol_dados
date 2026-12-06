# Dados Futebol — atualização Campeonatos + Finalizações e Gols

Patch incremental para a versão *premium* já instalada do projeto `stefanordc/futebol_dados/web_app`. **Não modifica Python, PostgreSQL, queries nem rotas**.

## Funcionalidades

- **Campeonatos** no menu lateral com página `/static/campeonatos.html`. Usa `/api/ligas` para exibir logos e nomes, pesquisa, países e favoritos que compartilham a chave `ligas_favoritas` da página Jogos. A lista só inclui campeonatos que a API já retorna.
- **Estatísticas → Coletivas**: a aba `Finalizações` é renomeada para `Finalizações Realizadas`, sem substituir sua tabela nem seus filtros originais.
- **Correção do mapa realizado**: ao selecionar a linha de um clube, o frontend consulta `/api/stats/finalizacoes?escopo=mapa&clube_id=...` usando os filtros de país/campeonato/temporada/mando. O link no nome do clube continua abrindo seu perfil.
- **Finalizações Sofridas**: nova aba. Selecione um clube para somar chutes, chutes no alvo e gols dos adversários, com mapa de posições e ranking de finalizadores adversários. Os dados vêm de `/api/clube/{id}?aba=jogos` e dos detalhes `/api/jogo/{id}`. Os detalhes são carregados com 4 chamadas simultâneas no máximo. A consulta pode ser mais demorada em clubes com muitos jogos.
- **Gols**: nova aba. Gols marcados pelo clube escolhido, com classificação por jogador individual (quando explicitamente indicada), bola parada, pé direito, esquerdo, cabeça, escanteio, falta e pênalti. Origem pela direita/esquerda/centro somente se um campo de origem existir no detalhamento. O sistema não inventa dados nem deduz lado da jogada a partir do pé utilizado. Categorias são sobrepostas: um gol pode ser pé direito + pênalti + bola parada.
- Filtros globais do painel permanecem, e o seletor de clube nas abas novas permite consultar um clube sem modificar os outros painéis.

## Arquivos entregues

- `static/js/shell.js` (arquivo completo com menu Campeonatos)
- `static/campeonatos.html`
- `static/css/campeonatos.css`
- `static/js/campeonatos.js`
- `templates/stats.html` (arquivo completo com os imports extras)
- `static/css/stats-extra.css`
- `static/js/stats-extra.js`
- `instalar.ps1`, `restaurar.ps1`, `README.md`

Os scripts legados, incluindo `static/js/stats.js`, permanecem intactos.

## Instalação Windows PowerShell

Copie `download.zip` para a pasta `web_app` e execute:

```powershell
$projeto = 'C:\Users\stefano.faria\Desktop\analise_dados\dados_futebol\jogos_ogol\web_app'
$zip = Join-Path $projeto 'download.zip'
$temp = Join-Path $env:TEMP ('df-update-' + [guid]::NewGuid().ToString('N'))
Expand-Archive -LiteralPath $zip -DestinationPath $temp -Force
powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $temp 'instalar.ps1') -Projeto $projeto
```

Atualize `http://localhost:8000/estatisticas` com Ctrl+F5. O FastAPI deve estar rodando.

## Restaurar

```powershell
$projeto = 'C:\Users\stefano.faria\Desktop\analise_dados\dados_futebol\jogos_ogol\web_app'
$temp = Join-Path $env:TEMP 'df-restaurar'
Expand-Archive -LiteralPath (Join-Path $projeto 'download.zip') -DestinationPath $temp -Force
powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $temp 'restaurar.ps1') -Projeto $projeto
```

O restaurador aplica o backup **mais recente deste patch** em `.df-atualizacoes-backups`. Mantenha os backups antigos.

## Limites dos dados

- Mapa de realizadas da API tem limite de 400 pontos; totais podem abranger mais eventos.
- `Finalizações Sofridas` e `Gols` dependem de detalhes históricos já registrados. Partidas sem detalhes carregados não entram nas contagens, e uma mensagem avisa sobre resultados parciais.
- Origem do ataque é omitida quando ausente. Se `tipo_finalizacao`/`situacao_jogada` não identificar algo, o gol aparece como não classificado, sem presumir informação.
- `Jogador individual` conta apenas quando o campo informa explicitamente ação individual/solo; não confundir com todo gol de bola rolando.
- Não há novas APIs nem consultas SQL e nenhuma alteração no backend. Performance depende do número de partidas por clube.
