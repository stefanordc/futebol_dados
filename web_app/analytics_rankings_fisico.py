"""Motor de Rankings Unificados (20 linhas/página), Métricas Coletivas Avançadas e Inteligência Física.

Entregas principais:
  1. Métricas coletivas de nível Brighton / Liverpool / Benfica / Porto / PSV:
     - Eficiência de xG (Gols - xG e Gols / xG)
     - Eficiência Defensiva de xG (xGA - Gols Sofridos), Saldo de xG (xGD/j)
     - Shooting Value Added (xGOT - xG), Qualidade por Chute (xG/Chute)
     - xPTS (Pontos Esperados) & Saldo Pontos - xPTS
     - PPDA (Intensidade de Pressão Alta) e Field Tilt (% domínio no terço final)
     - % Vitórias correndo mais que o adversário, % Minutos Sub-21 e Sub-25
  2. Rankings paginados (20 linhas por página) para Coletivo e Individual com TODAS as métricas
     do site e filtros essenciais (temporada, campeonato, clube, posição, jogador, faixa etária).
  3. Página de Análise de Dados Físicos:
     - Correlação Corrida × Vitória e Sprints × Vitória (global, por liga e por clube)
     - Raio-X físico individual por zonas de velocidade (Caminhando, Trotando, Correndo,
       Alta Velocidade HSR, Sprint) e benchmarks por posição.
"""

from __future__ import annotations

import math
from typing import Any

import analytics_contexto
import analytics_talentos
import db

POR_PAGINA = 20


def _num(v: Any, default: float = 0.0) -> float:
    if v is None:
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _r(v: float | None, digits: int = 2) -> float | None:
    if v is None:
        return None
    return round(float(v), digits)


# =============================================================================
# CATÁLOGO DE MÉTRICAS PARA A PÁGINA "RANKINGS"
# =============================================================================

METRICAS_COLETIVO: list[dict[str, Any]] = [
    # Ofensivo & Eficiência xG
    {"chave": "xg_diff", "label": "Eficiência xG (Gols - xG)", "cat": "Ofensivo & xG", "formato": "signed2", "ordem_padrao": "desc", "desc": "Gols marcados acima (+) ou abaixo (-) do xG gerado"},
    {"chave": "xg_eficiencia", "label": "Índice Eficiência xG (Gols / xG)", "cat": "Ofensivo & xG", "formato": "ratio", "ordem_padrao": "desc", "desc": "Razão Gols / xG (> 1,00 indica finalização acima do esperado)"},
    {"chave": "xg_pro_jogo", "label": "xG Pró / Jogo", "cat": "Ofensivo & xG", "formato": "dec2", "ordem_padrao": "desc", "desc": "Expected Goals médio criado por partida"},
    {"chave": "gols_pro_jogo", "label": "Gols Pró / Jogo", "cat": "Ofensivo & xG", "formato": "dec2", "ordem_padrao": "desc", "desc": "Média de gols marcados por partida"},
    {"chave": "gols_pro", "label": "Gols Pró (Total)", "cat": "Ofensivo & xG", "formato": "int", "ordem_padrao": "desc", "desc": "Total de gols marcados no recorte"},
    {"chave": "xg_pro", "label": "xG Pró (Total)", "cat": "Ofensivo & xG", "formato": "dec2", "ordem_padrao": "desc", "desc": "xG acumulado no recorte"},
    {"chave": "xgot_diff", "label": "Qualidade Finalização (xGOT - xG)", "cat": "Ofensivo & xG", "formato": "signed2", "ordem_padrao": "desc", "desc": "Valor agregado pela colocação das finalizações no alvo"},
    {"chave": "xg_por_chute", "label": "Qualidade por Chute (xG / Chute)", "cat": "Ofensivo & xG", "formato": "dec3", "ordem_padrao": "desc", "desc": "xG médio gerado por cada finalização"},
    {"chave": "xg_bola_rolando_jogo", "label": "xG Bola Rolando / Jogo", "cat": "Ofensivo & xG", "formato": "dec2", "ordem_padrao": "desc", "desc": "xG criado em jogo aberto por partida"},
    {"chave": "xg_bola_parada_jogo", "label": "xG Bola Parada / Jogo", "cat": "Ofensivo & xG", "formato": "dec2", "ordem_padrao": "desc", "desc": "xG criado em bolas paradas por partida"},
    {"chave": "finalizacoes_jogo", "label": "Finalizações / Jogo", "cat": "Ofensivo & xG", "formato": "dec1", "ordem_padrao": "desc", "desc": "Volume médio de finalizações por partida"},
    {"chave": "finalizacoes_gol_jogo", "label": "Chutes no Gol / Jogo", "cat": "Ofensivo & xG", "formato": "dec1", "ordem_padrao": "desc", "desc": "Finalizações no alvo por partida"},
    {"chave": "grandes_chances_jogo", "label": "Grandes Chances / Jogo", "cat": "Ofensivo & xG", "formato": "dec2", "ordem_padrao": "desc", "desc": "Grandes chances criadas por partida"},
    {"chave": "conversao_gc_pct", "label": "Conversão Grandes Chances (%)", "cat": "Ofensivo & xG", "formato": "pct", "ordem_padrao": "desc", "desc": "Percentual de grandes chances convertidas em gol"},
    {"chave": "toques_area_jogo", "label": "Toques na Área Adv. / Jogo", "cat": "Ofensivo & xG", "formato": "dec1", "ordem_padrao": "desc", "desc": "Presença média dentro da área adversária"},
    # Controle, Posse & Resultados
    {"chave": "xg_saldo_jogo", "label": "Saldo de xG (xG - xGA) / Jogo", "cat": "Resultados & Controle", "formato": "signed2", "ordem_padrao": "desc", "desc": "Domínio esperado médio por jogo (melhor preditor de força coletiva)"},
    {"chave": "xpts_jogo", "label": "Pontos Esperados (xPTS) / Jogo", "cat": "Resultados & Controle", "formato": "dec2", "ordem_padrao": "desc", "desc": "Pontuação esperada por partida com base no xG e xGA"},
    {"chave": "xpts_diff", "label": "Eficiência de Pontos (Pts - xPTS)", "cat": "Resultados & Controle", "formato": "signed1", "ordem_padrao": "desc", "desc": "Pontos conquistados acima (+) ou abaixo (-) do esperado pelo xG"},
    {"chave": "aproveitamento_pct", "label": "Aproveitamento (%)", "cat": "Resultados & Controle", "formato": "pct", "ordem_padrao": "desc", "desc": "Percentual de pontos conquistados sobre os disputados"},
    {"chave": "ppg", "label": "Pontos / Jogo (PPG)", "cat": "Resultados & Controle", "formato": "dec2", "ordem_padrao": "desc", "desc": "Média de pontos por partida"},
    {"chave": "rating_medio", "label": "Rating Coletivo Médio", "cat": "Resultados & Controle", "formato": "dec2", "ordem_padrao": "desc", "desc": "Nota média coletiva por partida"},
    {"chave": "posse_media", "label": "Posse de Bola (%)", "cat": "Resultados & Controle", "formato": "pct", "ordem_padrao": "desc", "desc": "Percentual médio de posse de bola"},
    {"chave": "field_tilt_pct", "label": "Field Tilt (Domínio Terço Final %)", "cat": "Resultados & Controle", "formato": "pct", "ordem_padrao": "desc", "desc": "Participação do clube nos passes no terço final do jogo"},
    {"chave": "passes_certos_jogo", "label": "Passes Certos / Jogo", "cat": "Resultados & Controle", "formato": "dec1", "ordem_padrao": "desc", "desc": "Média de passes certos por partida"},
    {"chave": "acerto_passe_pct", "label": "Precisão de Passe (%)", "cat": "Resultados & Controle", "formato": "pct", "ordem_padrao": "desc", "desc": "Percentual de passes concluídos com sucesso"},
    {"chave": "entradas_terco_final_jogo", "label": "Entradas no Terço Final / Jogo", "cat": "Resultados & Controle", "formato": "dec1", "ordem_padrao": "desc", "desc": "Chegadas ao terço ofensivo por partida"},
    {"chave": "dribles_jogo", "label": "Dribles Certos / Jogo", "cat": "Resultados & Controle", "formato": "dec1", "ordem_padrao": "desc", "desc": "Dribles completos por partida"},
    # Defesa & Pressão
    {"chave": "xg_contra_jogo", "label": "xG Sofrido (xGA) / Jogo", "cat": "Defesa & Pressão", "formato": "dec2", "ordem_padrao": "asc", "desc": "Expected Goals cedido ao adversário por partida (menor é melhor)"},
    {"chave": "gols_contra_jogo", "label": "Gols Sofridos / Jogo", "cat": "Defesa & Pressão", "formato": "dec2", "ordem_padrao": "asc", "desc": "Média de gols sofridos por partida (menor é melhor)"},
    {"chave": "xg_def_diff", "label": "Eficiência Defensiva (xGA - GS)", "cat": "Defesa & Pressão", "formato": "signed2", "ordem_padrao": "desc", "desc": "Gols evitados em relação ao xG cedido (+ significa sofrer menos que o esperado)"},
    {"chave": "ppda", "label": "PPDA (Intensidade de Pressão)", "cat": "Defesa & Pressão", "formato": "dec1", "ordem_padrao": "asc", "desc": "Passes permitidos ao adversário por ação defensiva (menor = pressão mais agressiva)"},
    {"chave": "desarmes_jogo", "label": "Desarmes / Jogo", "cat": "Defesa & Pressão", "formato": "dec1", "ordem_padrao": "desc", "desc": "Desarmes médios por partida"},
    {"chave": "interceptacoes_jogo", "label": "Interceptações / Jogo", "cat": "Defesa & Pressão", "formato": "dec1", "ordem_padrao": "desc", "desc": "Interceptações médias por partida"},
    {"chave": "recuperacoes_jogo", "label": "Recuperações de Bola / Jogo", "cat": "Defesa & Pressão", "formato": "dec1", "ordem_padrao": "desc", "desc": "Recuperações de posse por partida"},
    {"chave": "gols_evitados", "label": "Gols Evitados (Goleiros)", "cat": "Defesa & Pressão", "formato": "signed2", "ordem_padrao": "desc", "desc": "Total de gols evitados pelos goleiros (PSxG - Gols Sofridos)"},
    # Físico & Juventude
    {"chave": "km_jogo", "label": "Distância Percorrida (km / Jogo)", "cat": "Físico & Base", "formato": "dec1", "ordem_padrao": "desc", "desc": "Distância média percorrida pelo time por partida"},
    {"chave": "sprints_jogo", "label": "Sprints Coletivos / Jogo", "cat": "Físico & Base", "formato": "dec1", "ordem_padrao": "desc", "desc": "Número médio de sprints coletivos por partida"},
    {"chave": "pct_vit_correu_mais", "label": "% Vitórias Correndo Mais", "cat": "Físico & Base", "formato": "pct", "ordem_padrao": "desc", "desc": "Percentual de vitórias nos jogos em que correu mais que o adversário"},
    {"chave": "pct_min_sub21", "label": "% Minutos Jovens (< 21 anos)", "cat": "Físico & Base", "formato": "pct", "ordem_padrao": "desc", "desc": "Participação de atletas Sub-21 nos minutos do clube"},
    {"chave": "pct_min_sub25", "label": "% Minutos Jovens (≤ 25 anos)", "cat": "Físico & Base", "formato": "pct", "ordem_padrao": "desc", "desc": "Participação de atletas até 25 anos nos minutos do clube"},
    {"chave": "idade_media", "label": "Idade Média Escalada", "cat": "Físico & Base", "formato": "dec1", "ordem_padrao": "asc", "desc": "Idade média ponderada das escalações"},
]

METRICAS_INDIVIDUAL: list[dict[str, Any]] = [
    # Scouting & Geral
    {"chave": "rating", "label": "Rating Médio", "cat": "Scouting & Geral", "formato": "dec2", "ordem_padrao": "desc", "desc": "Nota média individual por partida"},
    {"chave": "potencial", "label": "Teto Projetado (0–100)", "cat": "Scouting & Geral", "formato": "dec1", "ordem_padrao": "desc", "desc": "Projeção de teto competitivo da carreira"},
    {"chave": "score_atual", "label": "Score Atual (0–100)", "cat": "Scouting & Geral", "formato": "dec1", "ordem_padrao": "desc", "desc": "Score rigoroso por posição ajustado por amostra e liga"},
    {"chave": "minutos", "label": "Minutos Jogados", "cat": "Scouting & Geral", "formato": "int", "ordem_padrao": "desc", "desc": "Minutagem total registrada no recorte"},
    {"chave": "valor_mercado", "label": "Valor de Mercado (EUR)", "cat": "Scouting & Geral", "formato": "money", "ordem_padrao": "desc", "desc": "Valor de mercado estimado"},
    # Ofensivo & Eficiência xG
    {"chave": "xg_diff", "label": "Eficiência xG (Gols - xG)", "cat": "Ofensivo & xG", "formato": "signed2", "ordem_padrao": "desc", "desc": "Gols marcados acima (+) ou abaixo (-) do xG esperado"},
    {"chave": "xg_eficiencia", "label": "Índice Eficiência xG (Gols / xG)", "cat": "Ofensivo & xG", "formato": "ratio", "ordem_padrao": "desc", "desc": "Razão Gols / xG (mín. 0,8 xG)"},
    {"chave": "xgot_diff", "label": "Qualidade Finalização (xGOT - xG)", "cat": "Ofensivo & xG", "formato": "signed2", "ordem_padrao": "desc", "desc": "Valor agregado pela qualidade e colocação dos chutes"},
    {"chave": "gols", "label": "Gols (Total)", "cat": "Ofensivo & xG", "formato": "int", "ordem_padrao": "desc", "desc": "Gols marcados no recorte"},
    {"chave": "gols_p90", "label": "Gols / 90", "cat": "Ofensivo & xG", "formato": "dec2", "ordem_padrao": "desc", "desc": "Gols por 90 minutos"},
    {"chave": "npg_p90", "label": "Gols sem Pênalti (npG) / 90", "cat": "Ofensivo & xG", "formato": "dec2", "ordem_padrao": "desc", "desc": "Gols excluindo pênaltis por 90 minutos"},
    {"chave": "xg_p90", "label": "xG / 90", "cat": "Ofensivo & xG", "formato": "dec2", "ordem_padrao": "desc", "desc": "Expected Goals por 90 minutos"},
    {"chave": "npxg_p90", "label": "npxG / 90 (sem Pênalti)", "cat": "Ofensivo & xG", "formato": "dec2", "ordem_padrao": "desc", "desc": "Expected Goals sem pênaltis por 90 minutos"},
    {"chave": "ga_p90", "label": "Gols + Assistências / 90", "cat": "Ofensivo & xG", "formato": "dec2", "ordem_padrao": "desc", "desc": "Participações diretas em gol por 90 minutos"},
    {"chave": "npxg_xa_p90", "label": "npxG + xA / 90", "cat": "Ofensivo & xG", "formato": "dec2", "ordem_padrao": "desc", "desc": "Produção ofensiva esperada sem pênaltis por 90 minutos"},
    {"chave": "xg_por_chute", "label": "xG por Finalização", "cat": "Ofensivo & xG", "formato": "dec3", "ordem_padrao": "desc", "desc": "Qualidade média das chances finalizadas (mín. 5 chutes)"},
    {"chave": "taxa_conversao_pct", "label": "Taxa de Conversão (%)", "cat": "Ofensivo & xG", "formato": "pct", "ordem_padrao": "desc", "desc": "Percentual de chutes convertidos em gol"},
    {"chave": "finalizacoes_p90", "label": "Finalizações / 90", "cat": "Ofensivo & xG", "formato": "dec2", "ordem_padrao": "desc", "desc": "Volume de finalizações por 90 minutos"},
    {"chave": "finalizacoes_gol_p90", "label": "Chutes no Gol / 90", "cat": "Ofensivo & xG", "formato": "dec2", "ordem_padrao": "desc", "desc": "Chutes no alvo por 90 minutos"},
    # Criação & Passes
    {"chave": "assistencias", "label": "Assistências (Total)", "cat": "Criação & Passes", "formato": "int", "ordem_padrao": "desc", "desc": "Total de assistências"},
    {"chave": "assistencias_p90", "label": "Assistências / 90", "cat": "Criação & Passes", "formato": "dec2", "ordem_padrao": "desc", "desc": "Assistências por 90 minutos"},
    {"chave": "xa_p90", "label": "xA / 90", "cat": "Criação & Passes", "formato": "dec2", "ordem_padrao": "desc", "desc": "Expected Assists por 90 minutos"},
    {"chave": "xa_diff", "label": "Eficiência xA (Assist. - xA)", "cat": "Criação & Passes", "formato": "signed2", "ordem_padrao": "desc", "desc": "Assistências acima ou abaixo do xA gerado"},
    {"chave": "passes_decisivos_p90", "label": "Passes Decisivos / 90", "cat": "Criação & Passes", "formato": "dec2", "ordem_padrao": "desc", "desc": "Passes para finalização por 90 minutos"},
    {"chave": "grandes_chances_p90", "label": "Grandes Chances Criadas / 90", "cat": "Criação & Passes", "formato": "dec2", "ordem_padrao": "desc", "desc": "Grandes chances criadas por 90 minutos"},
    {"chave": "passes_certos_p90", "label": "Passes Certos / 90", "cat": "Criação & Passes", "formato": "dec1", "ordem_padrao": "desc", "desc": "Volume de passes concluídos por 90 minutos"},
    {"chave": "acerto_passe_pct", "label": "Precisão de Passe (%)", "cat": "Criação & Passes", "formato": "pct", "ordem_padrao": "desc", "desc": "Percentual de acerto nos passes"},
    {"chave": "passes_terco_final_p90", "label": "Passes no Terço Final / 90", "cat": "Criação & Passes", "formato": "dec1", "ordem_padrao": "desc", "desc": "Passes certos no terço ofensivo por 90 minutos"},
    {"chave": "bolas_longas_p90", "label": "Bolas Longas Certas / 90", "cat": "Criação & Passes", "formato": "dec2", "ordem_padrao": "desc", "desc": "Lançamentos longos certos por 90 minutos"},
    {"chave": "retencao_posse_pct", "label": "Retenção de Posse (%)", "cat": "Criação & Passes", "formato": "pct", "ordem_padrao": "desc", "desc": "Segurança com a bola: passes certos vs perdas e desarmes sofridos"},
    # Dribles & Progressão
    {"chave": "acoes_progressivas_p90", "label": "Ações Progressivas / 90", "cat": "Dribles & Progressão", "formato": "dec2", "ordem_padrao": "desc", "desc": "Conduções progressivas + passes no terço final + passes em profundidade / 90"},
    {"chave": "dribles_p90", "label": "Dribles Certos / 90", "cat": "Dribles & Progressão", "formato": "dec2", "ordem_padrao": "desc", "desc": "Dribles completos por 90 minutos"},
    {"chave": "eficiencia_drible_pct", "label": "Eficiência de Drible (%)", "cat": "Dribles & Progressão", "formato": "pct", "ordem_padrao": "desc", "desc": "Percentual de sucesso nos dribles tentados"},
    {"chave": "conducoes_prog_p90", "label": "Conduções Progressivas / 90", "cat": "Dribles & Progressão", "formato": "dec2", "ordem_padrao": "desc", "desc": "Conduções em direção ao gol adversário por 90 minutos"},
    {"chave": "progressao_m_p90", "label": "Progressão Total (m / 90)", "cat": "Dribles & Progressão", "formato": "dec1", "ordem_padrao": "desc", "desc": "Metros ganhos em progressão com a bola por 90 minutos"},
    # Defesa & Duelos
    {"chave": "acoes_defensivas_p90", "label": "Intensidade Defensiva / 90", "cat": "Defesa & Duelos", "formato": "dec2", "ordem_padrao": "desc", "desc": "Desarmes ganhos + interceptações + recuperações por 90 minutos"},
    {"chave": "desarmes_p90", "label": "Desarmes / 90", "cat": "Defesa & Duelos", "formato": "dec2", "ordem_padrao": "desc", "desc": "Desarmes por 90 minutos"},
    {"chave": "desarmes_ganhos_p90", "label": "Desarmes Ganhos / 90", "cat": "Defesa & Duelos", "formato": "dec2", "ordem_padrao": "desc", "desc": "Desarmes bem-sucedidos por 90 minutos"},
    {"chave": "interceptacoes_p90", "label": "Interceptações / 90", "cat": "Defesa & Duelos", "formato": "dec2", "ordem_padrao": "desc", "desc": "Interceptações por 90 minutos"},
    {"chave": "recuperacoes_p90", "label": "Recuperações de Bola / 90", "cat": "Defesa & Duelos", "formato": "dec2", "ordem_padrao": "desc", "desc": "Recuperações de posse por 90 minutos"},
    {"chave": "cortes_p90", "label": "Cortes / 90", "cat": "Defesa & Duelos", "formato": "dec2", "ordem_padrao": "desc", "desc": "Cortes defensivos por 90 minutos"},
    {"chave": "duelos_ganhos_p90", "label": "Duelos Ganhos / 90", "cat": "Defesa & Duelos", "formato": "dec2", "ordem_padrao": "desc", "desc": "Duelos terrestres e aéreos ganhos por 90 minutos"},
    {"chave": "duelos_aereos_p90", "label": "Duelos Aéreos Ganhos / 90", "cat": "Defesa & Duelos", "formato": "dec2", "ordem_padrao": "desc", "desc": "Duelos pelo alto ganhos por 90 minutos"},
    {"chave": "pct_duelos", "label": "Eficiência em Duelos (%)", "cat": "Defesa & Duelos", "formato": "pct", "ordem_padrao": "desc", "desc": "Percentual de duelos vencidos"},
    # Físico
    {"chave": "distancia_km_p90", "label": "Distância / 90 (km)", "cat": "Dados Físicos", "formato": "dec2", "ordem_padrao": "desc", "desc": "Quilômetros percorridos por 90 minutos"},
    {"chave": "hsr_km_p90", "label": "Alta Velocidade HSR / 90 (km)", "cat": "Dados Físicos", "formato": "dec2", "ordem_padrao": "desc", "desc": "Distância percorrida em alta velocidade por 90 minutos"},
    {"chave": "sprint_km_p90", "label": "Distância em Sprint / 90 (km)", "cat": "Dados Físicos", "formato": "dec2", "ordem_padrao": "desc", "desc": "Distância em velocidade de sprint por 90 minutos"},
    {"chave": "sprints_p90", "label": "Sprints / 90", "cat": "Dados Físicos", "formato": "dec1", "ordem_padrao": "desc", "desc": "Quantidade de sprints por 90 minutos"},
    {"chave": "vel_max_kmh", "label": "Velocidade Máxima (km/h)", "cat": "Dados Físicos", "formato": "dec1", "ordem_padrao": "desc", "desc": "Pico máximo de velocidade registrado"},
    # Goleiros
    {"chave": "gols_evitados", "label": "Gols Evitados (Total)", "cat": "Goleiros", "formato": "signed2", "ordem_padrao": "desc", "desc": "Gols evitados pelo goleiro (PSxG - Gols Sofridos)"},
    {"chave": "gols_evitados_p90", "label": "Gols Evitados / 90", "cat": "Goleiros", "formato": "signed2", "ordem_padrao": "desc", "desc": "Gols evitados por 90 minutos"},
    {"chave": "defesas_p90", "label": "Defesas / 90", "cat": "Goleiros", "formato": "dec2", "ordem_padrao": "desc", "desc": "Defesas realizadas por 90 minutos"},
    {"chave": "save_pct", "label": "Percentual de Defesas (%)", "cat": "Goleiros", "formato": "pct", "ordem_padrao": "desc", "desc": "Percentual de finalizações no gol defendidas"},
]

_MAP_MET_COL = {m["chave"]: m for m in METRICAS_COLETIVO}
_MAP_MET_IND = {m["chave"]: m for m in METRICAS_INDIVIDUAL}


# =============================================================================
# 1. MÉTRICAS COLETIVAS AVANÇADAS (POR CLUBE NO RECORTE)
# =============================================================================

def obter_metricas_coletivas_avancadas(
    *,
    campeonato_id: int | None = None,
    temporada: str | None = None,
    clube_id: int | None = None,
) -> list[dict[str, Any]]:
    t_j = db.tbl("jogos")
    t_ec = db.tbl("estatisticas_coletivas")
    t_ej = db.tbl("estatisticas_jogadores")
    t_cl = db.tbl("clubes")

    wheres = ["j.gols_mandante IS NOT NULL", "j.gols_visitante IS NOT NULL"]
    if campeonato_id:
        wheres.append(f"j.id_campeonato = {db.sql_int(campeonato_id)}")
    if temporada:
        wheres.append(f"j.temporada = {db.sql_str(temporada)}")
    cond_j = " AND ".join(wheres)
    filtro_clube_ec = f" AND a.id_clube = {db.sql_int(clube_id)}" if clube_id else ""
    filtro_clube_ej = f" AND ej.id_clube = {db.sql_int(clube_id)}" if clube_id else ""

    sql = f"""
        WITH jogos_validos AS (
          SELECT
            j.id_jogo, j.data_partida, j.id_campeonato, j.campeonato, j.pais,
            COALESCE(j.divisao, 1) AS divisao, j.temporada,
            j.id_mandante, j.id_visitante, j.gols_mandante, j.gols_visitante
          FROM {t_j} j
          WHERE {cond_j}
        ),
        ec_paired AS (
          SELECT
            a.id_jogo,
            a.id_clube,
            j.data_partida,
            j.id_campeonato,
            j.campeonato,
            j.pais,
            j.divisao,
            CASE WHEN a.id_clube = j.id_mandante THEN j.gols_mandante ELSE j.gols_visitante END AS gp,
            CASE WHEN a.id_clube = j.id_mandante THEN j.gols_visitante ELSE j.gols_mandante END AS gc,
            CASE
              WHEN (CASE WHEN a.id_clube = j.id_mandante THEN j.gols_mandante ELSE j.gols_visitante END) > (CASE WHEN a.id_clube = j.id_mandante THEN j.gols_visitante ELSE j.gols_mandante END) THEN 3
              WHEN j.gols_mandante = j.gols_visitante THEN 1
              ELSE 0
            END AS pts,
            a.rating,
            a.posse_bola_pct,
            a.xg AS xg_pro,
            b.xg AS xg_contra,
            a.xgot,
            a.xg_bola_rolando,
            a.xg_bola_parada,
            a.total_finalizacoes,
            a.finalizacoes_no_gol,
            a.grandes_chances_criadas,
            a.grandes_chances_convertidas,
            a.toques_area_adversaria,
            a.entradas_terco_final,
            a.passes_terco_final_certos AS ptf_pro,
            b.passes_terco_final_certos AS ptf_adv,
            a.passes_certos,
            a.total_passes,
            b.passes_certos AS passes_adv,
            a.dribles_certos,
            a.desarmes,
            a.interceptacoes,
            a.recuperacoes_bola,
            a.faltas_cometidas,
            a.defesas_goleiro,
            a.gols_evitados,
            a.distancia_percorrida_km AS km_pro,
            b.distancia_percorrida_km AS km_adv,
            a.sprints AS sprints_pro,
            b.sprints AS sprints_adv
          FROM {t_ec} a
          JOIN jogos_validos j ON j.id_jogo = a.id_jogo
          LEFT JOIN {t_ec} b ON b.id_jogo = a.id_jogo AND b.id_clube != a.id_clube AND b.periodo = 'Completo'
          WHERE a.periodo = 'Completo'{filtro_clube_ec}
        ),
        ec_agg AS (
          SELECT
            id_clube,
            list(id_campeonato ORDER BY data_partida DESC)[1] AS id_campeonato,
            list(campeonato ORDER BY data_partida DESC)[1] AS campeonato,
            list(pais ORDER BY data_partida DESC)[1] AS pais_liga,
            list(divisao ORDER BY data_partida DESC)[1] AS divisao,
            COUNT(*) AS jogos,
            COUNT(*) FILTER (WHERE gp > gc) AS vitorias,
            COUNT(*) FILTER (WHERE gp = gc) AS empates,
            COUNT(*) FILTER (WHERE gp < gc) AS derrotas,
            SUM(pts) AS pontos,
            SUM(gp) AS gols_pro,
            SUM(gc) AS gols_contra,
            -- xG só contabilizado em jogos onde xG foi registrado
            COUNT(*) FILTER (WHERE xg_pro IS NOT NULL) AS jogos_xg,
            SUM(CASE WHEN xg_pro IS NOT NULL THEN gp ELSE 0 END) AS gp_com_xg,
            SUM(COALESCE(xg_pro, 0)) AS xg_pro,
            COUNT(*) FILTER (WHERE xg_contra IS NOT NULL) AS jogos_xga,
            SUM(CASE WHEN xg_contra IS NOT NULL THEN gc ELSE 0 END) AS gc_com_xga,
            SUM(COALESCE(xg_contra, 0)) AS xg_contra,
            SUM(CASE WHEN xgot IS NOT NULL AND xg_pro IS NOT NULL THEN xgot - xg_pro ELSE 0 END) AS xgot_diff,
            COUNT(*) FILTER (WHERE xgot IS NOT NULL AND xg_pro IS NOT NULL) AS jogos_xgot,
            AVG(xg_bola_rolando) AS xg_bola_rolando_jogo,
            AVG(xg_bola_parada) AS xg_bola_parada_jogo,
            -- xPTS aproximado via expectativa logística calibrada por diferença de xG por partida
            SUM(
              CASE
                WHEN xg_pro IS NOT NULL AND xg_contra IS NOT NULL
                THEN (3.0 / (1.0 + EXP(-1.25 * (xg_pro - xg_contra))))
                ELSE NULL
              END
            ) AS xpts_total,
            SUM(CASE WHEN xg_pro IS NOT NULL AND xg_contra IS NOT NULL THEN pts ELSE 0 END) AS pts_com_xg,
            COUNT(*) FILTER (WHERE xg_pro IS NOT NULL AND xg_contra IS NOT NULL) AS jogos_xpts,
            AVG(rating) AS rating_medio,
            AVG(posse_bola_pct) AS posse_media,
            SUM(COALESCE(total_finalizacoes, 0)) AS sum_fin,
            SUM(CASE WHEN xg_pro IS NOT NULL THEN COALESCE(total_finalizacoes, 0) ELSE 0 END) AS sum_fin_xg,
            AVG(total_finalizacoes) AS finalizacoes_jogo,
            AVG(finalizacoes_no_gol) AS finalizacoes_gol_jogo,
            AVG(grandes_chances_criadas) AS grandes_chances_jogo,
            SUM(COALESCE(grandes_chances_criadas, 0)) AS sum_gc_criadas,
            SUM(COALESCE(grandes_chances_convertidas, 0)) AS sum_gc_conv,
            AVG(toques_area_adversaria) AS toques_area_jogo,
            AVG(entradas_terco_final) AS entradas_terco_final_jogo,
            SUM(CASE WHEN ptf_pro IS NOT NULL AND ptf_adv IS NOT NULL THEN ptf_pro ELSE 0 END) AS sum_ptf_pro,
            SUM(CASE WHEN ptf_pro IS NOT NULL AND ptf_adv IS NOT NULL THEN ptf_pro + ptf_adv ELSE 0 END) AS sum_ptf_tot,
            AVG(passes_certos) AS passes_certos_jogo,
            SUM(COALESCE(passes_certos, 0)) AS sum_passes_c,
            SUM(COALESCE(total_passes, 0)) AS sum_passes_tot,
            AVG(dribles_certos) AS dribles_jogo,
            -- PPDA: passes do adversário / ações defensivas (desarmes + interceptações + faltas)
            SUM(CASE WHEN passes_adv IS NOT NULL THEN passes_adv ELSE 0 END) AS sum_passes_adv,
            SUM(CASE WHEN passes_adv IS NOT NULL THEN COALESCE(desarmes, 0) + COALESCE(interceptacoes, 0) + COALESCE(faltas_cometidas, 0) ELSE 0 END) AS sum_def_ppda,
            AVG(desarmes) AS desarmes_jogo,
            AVG(interceptacoes) AS interceptacoes_jogo,
            AVG(recuperacoes_bola) AS recuperacoes_jogo,
            AVG(defesas_goleiro) AS defesas_jogo,
            SUM(COALESCE(gols_evitados, 0)) AS gols_evitados,
            -- Físico & Correlação com vitória
            AVG(CASE WHEN km_pro > 0 THEN km_pro ELSE NULL END) AS km_jogo,
            AVG(CASE WHEN sprints_pro > 0 THEN sprints_pro ELSE NULL END) AS sprints_jogo,
            COUNT(*) FILTER (WHERE km_pro > 0 AND km_adv > 0 AND km_pro > km_adv) AS jogos_correu_mais,
            COUNT(*) FILTER (WHERE km_pro > 0 AND km_adv > 0 AND km_pro > km_adv AND gp > gc) AS vit_correu_mais
          FROM ec_paired
          GROUP BY 1
        ),
        ej_agg AS (
          SELECT
            ej.id_clube,
            ROUND(AVG(ej.idade_na_partida), 1) AS idade_media,
            ROUND(
              CASE
                WHEN SUM(ej.minutos_jogados) IS NULL OR SUM(ej.minutos_jogados) = 0 THEN NULL
                ELSE SUM(CASE WHEN ej.idade_na_partida <= 21 THEN ej.minutos_jogados ELSE 0 END) * 100.0 / SUM(ej.minutos_jogados)
              END,
              1
            ) AS pct_min_sub21,
            ROUND(
              CASE
                WHEN SUM(ej.minutos_jogados) IS NULL OR SUM(ej.minutos_jogados) = 0 THEN NULL
                ELSE SUM(CASE WHEN ej.idade_na_partida <= 25 THEN ej.minutos_jogados ELSE 0 END) * 100.0 / SUM(ej.minutos_jogados)
              END,
              1
            ) AS pct_min_sub25
          FROM {t_ej} ej
          JOIN jogos_validos j ON j.id_jogo = ej.id_jogo
          WHERE ej.minutos_jogados > 0{filtro_clube_ej}
          GROUP BY 1
        )
        SELECT
          cl.id_clube,
          cl.clube,
          cl.pais,
          ea.* EXCLUDE (id_clube),
          ej.idade_media,
          ej.pct_min_sub21,
          ej.pct_min_sub25
        FROM ec_agg ea
        JOIN {t_cl} cl ON cl.id_clube = ea.id_clube
        LEFT JOIN ej_agg ej ON ej.id_clube = ea.id_clube
    """
    cache_k = f"col_avanc_v1_{campeonato_id}_{temporada}_{clube_id}"
    rows = db.query(sql, cache_key=cache_k)

    out = []
    for r in rows:
        jogos = int(_num(r.get("jogos")))
        if jogos <= 0:
            continue
        gp = int(_num(r.get("gols_pro")))
        gc = int(_num(r.get("gols_contra")))
        pts = int(_num(r.get("pontos")))
        jogos_xg = int(_num(r.get("jogos_xg")))
        jogos_xga = int(_num(r.get("jogos_xga")))
        jogos_xpts = int(_num(r.get("jogos_xpts")))
        xg_pro = _num(r.get("xg_pro"))
        xg_contra = _num(r.get("xg_contra"))
        gp_xg = _num(r.get("gp_com_xg"))
        gc_xga = _num(r.get("gc_com_xga"))

        xg_diff = (gp_xg - xg_pro) if jogos_xg >= 1 else None
        xg_efic = (gp_xg / xg_pro) if (jogos_xg >= 1 and xg_pro >= 2.0) else None
        xg_def_diff = (xg_contra - gc_xga) if jogos_xga >= 1 else None
        xg_pro_j = (xg_pro / jogos_xg) if jogos_xg >= 1 else None
        xg_contra_j = (xg_contra / jogos_xga) if jogos_xga >= 1 else None
        xg_saldo_j = (xg_pro_j - xg_contra_j) if (xg_pro_j is not None and xg_contra_j is not None) else None

        xpts_tot = r.get("xpts_total")
        xpts_j = (float(xpts_tot) / jogos_xpts) if (xpts_tot is not None and jogos_xpts >= 1) else None
        xpts_diff = (_num(r.get("pts_com_xg")) - float(xpts_tot)) if (xpts_tot is not None and jogos_xpts >= 1) else None

        sum_fin_xg = _num(r.get("sum_fin_xg"))
        xg_por_chute = (xg_pro / sum_fin_xg) if (jogos_xg >= 1 and sum_fin_xg >= 15) else None
        gc_cri = _num(r.get("sum_gc_criadas"))
        conv_gc = (_num(r.get("sum_gc_conv")) / gc_cri * 100.0) if gc_cri >= 5 else None
        ptf_tot = _num(r.get("sum_ptf_tot"))
        field_tilt = (_num(r.get("sum_ptf_pro")) / ptf_tot * 100.0) if ptf_tot >= 50 else None
        sum_passes_tot = _num(r.get("sum_passes_tot"))
        acerto_passe = (_num(r.get("sum_passes_c")) / sum_passes_tot * 100.0) if sum_passes_tot >= 100 else None
        def_ppda = _num(r.get("sum_def_ppda"))
        ppda = (_num(r.get("sum_passes_adv")) / def_ppda) if def_ppda >= 20 else None

        j_cm = int(_num(r.get("jogos_correu_mais")))
        pct_vit_cm = (_num(r.get("vit_correu_mais")) / j_cm * 100.0) if j_cm >= 3 else None

        out.append({
            "id_clube": int(r["id_clube"]),
            "clube": r.get("clube"),
            "url_escudo": db.img_clube(r["id_clube"]),
            "pais": r.get("pais") or r.get("pais_liga"),
            "id_campeonato": int(r["id_campeonato"]) if r.get("id_campeonato") is not None else None,
            "campeonato": r.get("campeonato"),
            "url_liga": db.img_liga(r.get("id_campeonato")),
            "divisao": int(_num(r.get("divisao"), 1)),
            "jogos": jogos,
            "vitorias": int(_num(r.get("vitorias"))),
            "empates": int(_num(r.get("empates"))),
            "derrotas": int(_num(r.get("derrotas"))),
            "pontos": pts,
            "ppg": _r(pts / jogos, 2),
            "aproveitamento_pct": _r(pts / (jogos * 3.0) * 100.0, 1),
            "gols_pro": gp,
            "gols_contra": gc,
            "gols_pro_jogo": _r(gp / jogos, 2),
            "gols_contra_jogo": _r(gc / jogos, 2),
            "xg_pro": _r(xg_pro, 2) if jogos_xg >= 1 else None,
            "xg_contra": _r(xg_contra, 2) if jogos_xga >= 1 else None,
            "xg_pro_jogo": _r(xg_pro_j, 2),
            "xg_contra_jogo": _r(xg_contra_j, 2),
            "xg_saldo_jogo": _r(xg_saldo_j, 2),
            "xg_diff": _r(xg_diff, 2),
            "xg_eficiencia": _r(xg_efic, 2),
            "xg_def_diff": _r(xg_def_diff, 2),
            "xgot_diff": _r(r.get("xgot_diff"), 2) if int(_num(r.get("jogos_xgot"))) >= 1 else None,
            "xg_por_chute": _r(xg_por_chute, 3),
            "xg_bola_rolando_jogo": _r(r.get("xg_bola_rolando_jogo"), 2),
            "xg_bola_parada_jogo": _r(r.get("xg_bola_parada_jogo"), 2),
            "xpts_jogo": _r(xpts_j, 2),
            "xpts_diff": _r(xpts_diff, 1),
            "rating_medio": _r(r.get("rating_medio"), 2),
            "posse_media": _r(r.get("posse_media"), 1),
            "field_tilt_pct": _r(field_tilt, 1),
            "finalizacoes_jogo": _r(r.get("finalizacoes_jogo"), 1),
            "finalizacoes_gol_jogo": _r(r.get("finalizacoes_gol_jogo"), 1),
            "grandes_chances_jogo": _r(r.get("grandes_chances_jogo"), 2),
            "conversao_gc_pct": _r(conv_gc, 1),
            "toques_area_jogo": _r(r.get("toques_area_jogo"), 1),
            "entradas_terco_final_jogo": _r(r.get("entradas_terco_final_jogo"), 1),
            "passes_certos_jogo": _r(r.get("passes_certos_jogo"), 1),
            "acerto_passe_pct": _r(acerto_passe, 1),
            "dribles_jogo": _r(r.get("dribles_jogo"), 1),
            "ppda": _r(ppda, 1),
            "desarmes_jogo": _r(r.get("desarmes_jogo"), 1),
            "interceptacoes_jogo": _r(r.get("interceptacoes_jogo"), 1),
            "recuperacoes_jogo": _r(r.get("recuperacoes_jogo"), 1),
            "defesas_jogo": _r(r.get("defesas_jogo"), 1),
            "gols_evitados": _r(r.get("gols_evitados"), 2),
            "km_jogo": _r(r.get("km_jogo"), 1),
            "sprints_jogo": _r(r.get("sprints_jogo"), 1),
            "jogos_correu_mais": j_cm,
            "pct_vit_correu_mais": _r(pct_vit_cm, 1),
            "idade_media": _r(r.get("idade_media"), 1),
            "pct_min_sub21": _r(r.get("pct_min_sub21"), 1),
            "pct_min_sub25": _r(r.get("pct_min_sub25"), 1),
        })
    return out


def _carregar_individual_recorte_sql(
    *,
    campeonato_id: int | None,
    temporada: str | None,
    clube_id: int | None,
) -> list[dict[str, Any]]:
    """Agrega estatísticas individuais EXATAS para o recorte selecionado (temporada/campeonato/clube)."""
    t_ej = db.tbl("estatisticas_jogadores")
    t_j = db.tbl("jogos")
    t_jog = db.tbl("jogadores")
    t_cl = db.tbl("clubes")
    indice_id = analytics_talentos.obter_indice_talentos()["por_id"]

    wheres = ["ej.id_jogador IS NOT NULL", "COALESCE(ej.minutos_jogados, 0) > 0"]
    if campeonato_id:
        wheres.append(f"j.id_campeonato = {db.sql_int(campeonato_id)}")
    if temporada:
        wheres.append(f"ej.temporada = {db.sql_str(temporada)}")
    if clube_id:
        wheres.append(f"ej.id_clube = {db.sql_int(clube_id)}")
    cond = " AND ".join(wheres)

    sql = f"""
        SELECT
          ej.id_jogador,
          COALESCE(ANY_VALUE(jog.nome_jogador), ANY_VALUE(ej.nome_jogador)) AS nome_jogador,
          list(ej.id_clube ORDER BY ej.data_partida DESC)[1] AS id_clube,
          COALESCE(ANY_VALUE(cl.clube), list(ej.clube ORDER BY ej.data_partida DESC)[1]) AS clube,
          list(j.id_campeonato ORDER BY ej.data_partida DESC)[1] AS id_campeonato,
          list(ej.campeonato ORDER BY ej.data_partida DESC)[1] AS campeonato,
          list(ej.posicao ORDER BY ej.data_partida DESC) FILTER (WHERE ej.posicao IS NOT NULL)[1] AS posicao,
          CAST(FLOOR(MAX(ej.idade_na_partida)) AS BIGINT) AS idade_recorte,
          list(ej.valor_mercado_estimado ORDER BY ej.data_partida DESC) FILTER (WHERE ej.valor_mercado_estimado IS NOT NULL)[1] AS valor_mercado,
          COUNT(*) AS jogos,
          SUM(COALESCE(ej.minutos_jogados, 0)) AS minutos,
          AVG(ej.rating) AS rating,
          SUM(COALESCE(ej.gols, 0)) AS gols,
          SUM(COALESCE(ej.gols_penalti, 0)) AS gols_penalti,
          SUM(COALESCE(ej.penaltis_perdidos, 0)) AS penaltis_perdidos,
          SUM(COALESCE(ej.xg, 0)) AS xg,
          SUM(CASE WHEN ej.xg IS NOT NULL THEN ej.minutos_jogados ELSE 0 END) AS min_xg,
          SUM(COALESCE(ej.xgot, 0)) AS xgot,
          SUM(CASE WHEN ej.xgot IS NOT NULL THEN ej.minutos_jogados ELSE 0 END) AS min_xgot,
          SUM(COALESCE(ej.assistencias, 0)) AS assistencias,
          SUM(COALESCE(ej.xa, 0)) AS xa,
          SUM(CASE WHEN ej.xa IS NOT NULL THEN ej.minutos_jogados ELSE 0 END) AS min_xa,
          SUM(COALESCE(ej.total_finalizacoes, 0)) AS finalizacoes,
          SUM(COALESCE(ej.finalizacoes_no_gol, 0)) AS finalizacoes_no_gol,
          SUM(COALESCE(ej.passes_decisivos, 0)) AS passes_decisivos,
          SUM(COALESCE(ej.grandes_chances_criadas, 0)) AS grandes_chances_criadas,
          SUM(COALESCE(ej.passes_certos, 0)) AS passes_certos,
          SUM(COALESCE(ej.total_passes, 0)) AS total_passes,
          SUM(COALESCE(ej.passes_terco_final_certos, 0)) AS passes_terco_final_certos,
          SUM(COALESCE(ej.passes_profundidade_certos, 0)) AS passes_profundidade_certos,
          SUM(COALESCE(ej.bolas_longas_certas, 0)) AS bolas_longas_certas,
          SUM(COALESCE(ej.perdas_posse, 0)) AS perdas_posse,
          SUM(COALESCE(ej.desarmado, 0)) AS desarmado,
          SUM(COALESCE(ej.dribles_certos, 0)) AS dribles_certos,
          SUM(COALESCE(ej.dribles_tentados, 0)) AS dribles_tentados,
          SUM(COALESCE(ej.conducoes_progressivas, 0)) AS conducoes_progressivas,
          SUM(COALESCE(ej.progressao_total_m, 0)) AS progressao_total_m,
          SUM(COALESCE(ej.total_desarmes, 0)) AS desarmes,
          SUM(COALESCE(ej.desarmes_ganhos, 0)) AS desarmes_ganhos,
          SUM(COALESCE(ej.interceptacoes, 0)) AS interceptacoes,
          SUM(COALESCE(ej.recuperacoes_bola, 0)) AS recuperacoes_bola,
          SUM(COALESCE(ej.cortes, 0)) AS cortes,
          SUM(COALESCE(ej.duelos_terrestres_ganhos, 0) + COALESCE(ej.duelos_aereos_ganhos, 0)) AS duelos_ganhos,
          SUM(COALESCE(ej.duelos_aereos_ganhos, 0)) AS duelos_aereos_ganhos,
          SUM(COALESCE(ej.duelos_terrestres_perdidos, 0) + COALESCE(ej.duelos_aereos_perdidos, 0)) AS duelos_perdidos,
          SUM(CASE WHEN ej.distancia_percorrida_km > 0 THEN ej.distancia_percorrida_km ELSE 0 END) AS sum_dist,
          SUM(CASE WHEN ej.distancia_percorrida_km > 0 THEN ej.minutos_jogados ELSE 0 END) AS min_dist,
          SUM(CASE WHEN ej.distancia_alta_velocidade_km IS NOT NULL THEN ej.distancia_alta_velocidade_km ELSE 0 END) AS sum_hsr,
          SUM(CASE WHEN ej.distancia_alta_velocidade_km IS NOT NULL THEN ej.minutos_jogados ELSE 0 END) AS min_hsr,
          SUM(CASE WHEN ej.distancia_sprint_km IS NOT NULL THEN ej.distancia_sprint_km ELSE 0 END) AS sum_spk,
          SUM(CASE WHEN ej.distancia_sprint_km IS NOT NULL THEN ej.minutos_jogados ELSE 0 END) AS min_spk,
          SUM(CASE WHEN ej.sprints IS NOT NULL THEN ej.sprints ELSE 0 END) AS sum_spr,
          SUM(CASE WHEN ej.sprints IS NOT NULL THEN ej.minutos_jogados ELSE 0 END) AS min_spr,
          MAX(ej.velocidade_maxima_kmh) AS vel_max,
          SUM(COALESCE(ej.defesas_goleiro, 0)) AS defesas,
          SUM(COALESCE(ej.gols_evitados, 0)) AS gols_evitados,
          SUM(COALESCE(ej.gols_sofridos, 0)) AS gols_sofridos
        FROM {t_ej} ej
        JOIN {t_j} j ON j.id_jogo = ej.id_jogo
        LEFT JOIN {t_jog} jog ON jog.id_jogador = ej.id_jogador
        LEFT JOIN {t_cl} cl ON cl.id_clube = ej.id_clube
        WHERE {cond}
        GROUP BY ej.id_jogador
    """
    rows = db.query(sql, cache_key=f"rank_ind_slice_v1_{campeonato_id}_{temporada}_{clube_id}")

    out = []
    for r in rows:
        mins = int(_num(r.get("minutos")))
        if mins <= 0:
            continue
        p90 = 90.0 / mins
        jid = int(r["id_jogador"])
        perf = indice_id.get(jid)
        idade = r.get("idade_recorte") if r.get("idade_recorte") is not None else (perf.get("idade") if perf else None)
        faixa = analytics_contexto.classificar_faixa_etaria(idade)
        gols = int(_num(r.get("gols")))
        gpen = int(_num(r.get("gols_penalti")))
        pperd = int(_num(r.get("penaltis_perdidos")))
        npg = max(0, gols - gpen)
        xg = _num(r.get("xg"))
        npxg = max(0.0, xg - 0.76 * (gpen + pperd))
        xgot = _num(r.get("xgot"))
        assist = int(_num(r.get("assistencias")))
        xa = _num(r.get("xa"))
        min_xg = _num(r.get("min_xg"))
        min_xgot = _num(r.get("min_xgot"))
        min_xa = _num(r.get("min_xa"))
        fin = _num(r.get("finalizacoes"))
        passes_c = _num(r.get("passes_certos"))
        passes_tot = _num(r.get("total_passes"))
        perdas = _num(r.get("perdas_posse")) + _num(r.get("desarmado"))
        drib_c = _num(r.get("dribles_certos"))
        drib_t = _num(r.get("dribles_tentados"))
        duel_g = _num(r.get("duelos_ganhos"))
        duel_p = _num(r.get("duelos_perdidos"))
        defesas = _num(r.get("defesas"))
        gsof = _num(r.get("gols_sofridos"))
        min_dist = _num(r.get("min_dist"))
        min_hsr = _num(r.get("min_hsr"))
        min_spk = _num(r.get("min_spk"))
        min_spr = _num(r.get("min_spr"))

        out.append({
            "id_jogador": jid,
            "nome_jogador": r.get("nome_jogador"),
            "url_foto": db.img_jogador(jid),
            "id_clube": int(r["id_clube"]) if r.get("id_clube") is not None else None,
            "clube": r.get("clube"),
            "url_escudo": db.img_clube(r.get("id_clube")),
            "id_campeonato": int(r["id_campeonato"]) if r.get("id_campeonato") is not None else None,
            "campeonato": r.get("campeonato"),
            "posicao": r.get("posicao") or "Meio-campista",
            "idade": int(idade) if idade is not None else None,
            "faixa_etaria": faixa,
            "em_treino": perf["em_treino"] if perf else (mins >= analytics_contexto.MIN_MINUTOS_TREINO),
            "jogos": int(_num(r.get("jogos"))),
            "minutos": mins,
            "rating": _r(r.get("rating"), 2),
            "score_atual": perf["score_atual"] if perf else None,
            "potencial": perf["potencial"] if perf else None,
            "valor_mercado": int(r["valor_mercado"]) if r.get("valor_mercado") else (perf.get("valor_mercado") if perf else None),
            "gols": gols,
            "xg": _r(xg, 2),
            "assistencias": assist,
            "xa": _r(xa, 2),
            "xg_diff": _r(gols - xg, 2) if min_xg >= 90 else None,
            "xg_eficiencia": _r(gols / xg, 2) if (min_xg >= 90 and xg >= 0.8) else None,
            "xgot_diff": _r(xgot - xg, 2) if (min_xgot >= 90 and min_xg >= 90 and xg > 0) else None,
            "gols_p90": _r(gols * p90, 2),
            "npg_p90": _r(npg * p90, 2),
            "xg_p90": _r(xg * p90, 2) if min_xg >= 90 else None,
            "npxg_p90": _r(npxg * p90, 2) if min_xg >= 90 else None,
            "ga_p90": _r((gols + assist) * p90, 2),
            "npxg_xa_p90": _r((npxg + xa) * p90, 2) if min_xg >= 90 else None,
            "xg_por_chute": _r(xg / fin, 3) if (fin >= 5 and min_xg >= 90) else None,
            "taxa_conversao_pct": _r(gols / fin * 100.0, 1) if fin >= 5 else None,
            "finalizacoes_p90": _r(fin * p90, 2),
            "finalizacoes_gol_p90": _r(_num(r.get("finalizacoes_no_gol")) * p90, 2),
            "assistencias_p90": _r(assist * p90, 2),
            "xa_p90": _r(xa * p90, 2) if min_xa >= 90 else None,
            "xa_diff": _r(assist - xa, 2) if min_xa >= 90 else None,
            "passes_decisivos_p90": _r(_num(r.get("passes_decisivos")) * p90, 2),
            "grandes_chances_p90": _r(_num(r.get("grandes_chances_criadas")) * p90, 2),
            "passes_certos_p90": _r(passes_c * p90, 1),
            "acerto_passe_pct": _r(passes_c / passes_tot * 100.0, 1) if passes_tot >= 40 else None,
            "passes_terco_final_p90": _r(_num(r.get("passes_terco_final_certos")) * p90, 1),
            "bolas_longas_p90": _r(_num(r.get("bolas_longas_certas")) * p90, 2),
            "retencao_posse_pct": _r(passes_c / (passes_c + perdas) * 100.0, 1) if (passes_c + perdas) >= 40 else None,
            "acoes_progressivas_p90": _r((_num(r.get("conducoes_progressivas")) + _num(r.get("passes_terco_final_certos")) + _num(r.get("passes_profundidade_certos"))) * p90, 2),
            "dribles_p90": _r(drib_c * p90, 2),
            "eficiencia_drible_pct": _r(drib_c / drib_t * 100.0, 1) if drib_t >= 10 else None,
            "conducoes_prog_p90": _r(_num(r.get("conducoes_progressivas")) * p90, 2),
            "progressao_m_p90": _r(_num(r.get("progressao_total_m")) * p90, 1),
            "acoes_defensivas_p90": _r((_num(r.get("desarmes_ganhos")) + _num(r.get("interceptacoes")) + _num(r.get("recuperacoes_bola"))) * p90, 2),
            "desarmes_p90": _r(_num(r.get("desarmes")) * p90, 2),
            "desarmes_ganhos_p90": _r(_num(r.get("desarmes_ganhos")) * p90, 2),
            "interceptacoes_p90": _r(_num(r.get("interceptacoes")) * p90, 2),
            "recuperacoes_p90": _r(_num(r.get("recuperacoes_bola")) * p90, 2),
            "cortes_p90": _r(_num(r.get("cortes")) * p90, 2),
            "duelos_ganhos_p90": _r(duel_g * p90, 2),
            "duelos_aereos_p90": _r(_num(r.get("duelos_aereos_ganhos")) * p90, 2),
            "pct_duelos": _r(duel_g / (duel_g + duel_p) * 100.0, 1) if (duel_g + duel_p) >= 20 else None,
            "distancia_km_p90": _r(_num(r.get("sum_dist")) * 90.0 / min_dist, 2) if min_dist >= 45 else None,
            "hsr_km_p90": _r(_num(r.get("sum_hsr")) * 90.0 / min_hsr, 2) if min_hsr >= 45 else None,
            "sprint_km_p90": _r(_num(r.get("sum_spk")) * 90.0 / min_spk, 2) if min_spk >= 45 else None,
            "sprints_p90": _r(_num(r.get("sum_spr")) * 90.0 / min_spr, 1) if min_spr >= 45 else None,
            "vel_max_kmh": _r(r.get("vel_max"), 1),
            "gols_evitados": _r(r.get("gols_evitados"), 2),
            "gols_evitados_p90": _r(_num(r.get("gols_evitados")) * p90, 2),
            "defesas_p90": _r(defesas * p90, 2),
            "save_pct": _r(defesas / (defesas + gsof) * 100.0, 1) if (defesas + gsof) >= 15 else None,
        })
    return out


def _flatten_atleta_indice(a: dict[str, Any]) -> dict[str, Any]:
    p90 = a.get("p90") or {}
    av = a.get("avancadas") or {}
    return {
        "id_jogador": a["id_jogador"],
        "nome_jogador": a["nome_jogador"],
        "url_foto": a["url_foto"],
        "id_clube": a["id_clube"],
        "clube": a["clube"],
        "url_escudo": a["url_escudo"],
        "id_campeonato": a["id_campeonato"],
        "campeonato": a["campeonato"],
        "posicao": a["posicao"],
        "idade": a["idade"],
        "faixa_etaria": a["faixa_etaria"],
        "em_treino": a["em_treino"],
        "jogos": a["jogos"],
        "minutos": a["minutos"],
        "rating": a["rating"],
        "score_atual": a["score_atual"],
        "potencial": a["potencial"],
        "valor_mercado": a["valor_mercado"],
        "gols": a["gols"],
        "xg": a["xg"],
        "assistencias": a["assistencias"],
        "xa": a["xa"],
        "xg_diff": av.get("xg_diff"),
        "xg_eficiencia": av.get("xg_eficiencia"),
        "xgot_diff": av.get("xgot_diff"),
        "gols_p90": p90.get("gols"),
        "npg_p90": p90.get("npg"),
        "xg_p90": p90.get("xg"),
        "npxg_p90": p90.get("npxg"),
        "ga_p90": p90.get("ga"),
        "npxg_xa_p90": p90.get("npxg_xa"),
        "xg_por_chute": av.get("xg_por_chute"),
        "taxa_conversao_pct": av.get("taxa_conversao_pct"),
        "finalizacoes_p90": p90.get("finalizacoes"),
        "finalizacoes_gol_p90": p90.get("finalizacoes_no_gol"),
        "assistencias_p90": p90.get("assistencias"),
        "xa_p90": p90.get("xa"),
        "xa_diff": av.get("xa_diff"),
        "passes_decisivos_p90": p90.get("passes_decisivos"),
        "grandes_chances_p90": p90.get("grandes_chances_criadas"),
        "passes_certos_p90": p90.get("passes_certos"),
        "acerto_passe_pct": p90.get("acerto_passe_pct"),
        "passes_terco_final_p90": p90.get("passes_terco_final"),
        "bolas_longas_p90": p90.get("bolas_longas_certas"),
        "retencao_posse_pct": av.get("retencao_posse_pct"),
        "acoes_progressivas_p90": p90.get("acoes_progressivas"),
        "dribles_p90": p90.get("dribles_certos"),
        "eficiencia_drible_pct": av.get("eficiencia_drible_pct"),
        "conducoes_prog_p90": p90.get("conducoes_progressivas"),
        "progressao_m_p90": p90.get("progressao_m"),
        "acoes_defensivas_p90": p90.get("acoes_defensivas"),
        "desarmes_p90": p90.get("desarmes"),
        "desarmes_ganhos_p90": p90.get("desarmes_ganhos"),
        "interceptacoes_p90": p90.get("interceptacoes"),
        "recuperacoes_p90": p90.get("recuperacoes_bola"),
        "cortes_p90": p90.get("cortes"),
        "duelos_ganhos_p90": p90.get("duelos_ganhos"),
        "duelos_aereos_p90": p90.get("duelos_aereos_ganhos"),
        "pct_duelos": p90.get("pct_duelos"),
        "distancia_km_p90": p90.get("distancia_km"),
        "hsr_km_p90": p90.get("hsr_km"),
        "sprint_km_p90": p90.get("sprint_km"),
        "sprints_p90": p90.get("sprints"),
        "vel_max_kmh": p90.get("vel_max_kmh"),
        "gols_evitados": a["gols_evitados"],
        "gols_evitados_p90": p90.get("gols_evitados"),
        "defesas_p90": p90.get("defesas"),
        "save_pct": av.get("save_pct"),
    }


def _opcoes_filtros_rankings(campeonato_id: int | None = None) -> dict[str, Any]:
    import queries_bq
    ligas = queries_bq.listar_ligas()
    clubes_map = analytics_contexto.obter_forca_clubes()
    liga_sel = next((l for l in ligas if campeonato_id and int(l["id_campeonato"]) == int(campeonato_id)), None)
    if liga_sel:
        temporadas = liga_sel.get("temporadas") or []
    else:
        temporadas = sorted({t for l in ligas for t in (l.get("temporadas") or [])}, reverse=True)

    clubes = [
        {"id_clube": c["id_clube"], "clube": c["clube"], "id_campeonato": c.get("id_campeonato"), "campeonato": c.get("campeonato")}
        for c in clubes_map.values()
        if (not campeonato_id or c.get("id_campeonato") == int(campeonato_id)) and c.get("clube")
    ]
    clubes.sort(key=lambda x: x["clube"])

    return {
        "ligas": ligas,
        "temporadas": temporadas,
        "clubes": clubes,
        "posicoes": ["Atacante", "Meio-campista", "Defensor", "Goleiro"],
    }


def consultar_rankings(
    *,
    escopo: str = "coletivo",
    metrica: str | None = None,
    ordem: str | None = None,
    temporada: str | None = None,
    campeonato_id: int | None = None,
    clube_id: int | None = None,
    posicao: str | None = None,
    jogador: str | None = None,
    faixa_etaria: str | None = None,
    min_minutos: int = 450,
    min_jogos: int = 5,
    apenas_treino: bool = False,
    pagina: int = 1,
) -> dict[str, Any]:
    eh_col = (escopo or "coletivo").lower() != "individual"
    catalogo = METRICAS_COLETIVO if eh_col else METRICAS_INDIVIDUAL
    mapa_m = _MAP_MET_COL if eh_col else _MAP_MET_IND

    chave_m = metrica if metrica in mapa_m else ("xg_diff" if eh_col else "xg_diff")
    meta_m = mapa_m[chave_m]
    dir_ord = (ordem or meta_m["ordem_padrao"]).lower()
    reverso = dir_ord != "asc"

    pag = max(1, int(pagina or 1))
    filtros = _opcoes_filtros_rankings(campeonato_id)

    if eh_col:
        dados = obter_metricas_coletivas_avancadas(
            campeonato_id=campeonato_id,
            temporada=temporada,
            clube_id=clube_id,
        )
        # Se o usuário filtrou um clube específico, não bloqueia por min_jogos
        ef_min_j = 1 if clube_id else max(1, int(min_jogos))
        filtrados = [
            d for d in dados
            if d["jogos"] >= ef_min_j and d.get(chave_m) is not None
        ]
        filtrados.sort(key=lambda d: (float(d[chave_m]), d["jogos"]), reverse=reverso)
    else:
        if temporada or campeonato_id or clube_id:
            base_ind = _carregar_individual_recorte_sql(
                campeonato_id=campeonato_id,
                temporada=temporada,
                clube_id=clube_id,
            )
        else:
            base_ind = [_flatten_atleta_indice(a) for a in analytics_talentos.obter_indice_talentos()["lista"]]

        q_jog = (jogador or "").strip().lower()
        ef_min_m = 0 if q_jog else max(0, int(min_minutos))
        filtrados = []
        for a in base_ind:
            if a["minutos"] < ef_min_m:
                continue
            if apenas_treino and not a.get("em_treino"):
                continue
            if posicao and a["posicao"] != posicao:
                continue
            if faixa_etaria and faixa_etaria != "todas":
                cod = (a.get("faixa_etaria") or {}).get("codigo")
                if faixa_etaria == "jovens" and cod not in ("sub21", "22_25"):
                    continue
                elif faixa_etaria in ("sub21", "22_25", "26_plus") and cod != faixa_etaria:
                    continue
            if q_jog and q_jog not in (a.get("nome_jogador") or "").lower() and q_jog not in (a.get("clube") or "").lower():
                continue
            if a.get(chave_m) is None:
                continue
            filtrados.append(a)

        filtrados.sort(key=lambda d: (float(d[chave_m]), d["minutos"]), reverse=reverso)

    total = len(filtrados)
    total_paginas = max(1, math.ceil(total / POR_PAGINA))
    pag = min(pag, total_paginas)
    ini = (pag - 1) * POR_PAGINA
    fim = ini + POR_PAGINA
    pagina_itens = []
    for idx, item in enumerate(filtrados[ini:fim], start=ini + 1):
        row_out = dict(item)
        row_out["rank"] = idx
        row_out["valor_metrica"] = item.get(chave_m)
        pagina_itens.append(row_out)

    # Máximo absoluto na amostra filtrada (para barra visual proporcional)
    vals_validos = [abs(float(x[chave_m])) for x in filtrados[:200] if x.get(chave_m) is not None]
    escala_max = max(vals_validos) if vals_validos else 1.0

    return {
        "escopo": "coletivo" if eh_col else "individual",
        "metrica": meta_m,
        "ordem": "desc" if reverso else "asc",
        "escala_max": round(escala_max, 3),
        "pagina": pag,
        "por_pagina": POR_PAGINA,
        "total": total,
        "total_paginas": total_paginas,
        "itens": pagina_itens,
        "catalogo_metricas": catalogo,
        "filtros": filtros,
    }


# =============================================================================
# 2. INTELIGÊNCIA DE DADOS FÍSICOS (CORRIDA × VITÓRIA + ZONAS DE VELOCIDADE)
# =============================================================================

def analise_fisica_coletiva(
    *,
    campeonato_id: int | None = None,
    temporada: str | None = None,
    clube_id: int | None = None,
    ordenar: str = "pct_vitoria_correu_mais",
    ordem: str = "desc",
    pagina: int = 1,
) -> dict[str, Any]:
    t_ec = db.tbl("estatisticas_coletivas")
    t_j = db.tbl("jogos")
    t_cl = db.tbl("clubes")

    wheres = [
        "ec.periodo = 'Completo'",
        "ec.distancia_percorrida_km IS NOT NULL",
        "ec.distancia_percorrida_km > 50",
        "j.gols_mandante IS NOT NULL",
        "j.gols_visitante IS NOT NULL",
    ]
    if campeonato_id:
        wheres.append(f"j.id_campeonato = {db.sql_int(campeonato_id)}")
    if temporada:
        wheres.append(f"j.temporada = {db.sql_str(temporada)}")
    cond = " AND ".join(wheres)

    sql_base = f"""
        WITH m AS (
          SELECT
            ec.id_jogo,
            ec.id_clube,
            j.id_campeonato,
            j.campeonato,
            j.pais,
            j.temporada,
            j.data_partida,
            ec.distancia_percorrida_km AS km,
            ec.sprints,
            CASE WHEN ec.id_clube = j.id_mandante THEN j.gols_mandante ELSE j.gols_visitante END AS gp,
            CASE WHEN ec.id_clube = j.id_mandante THEN j.gols_visitante ELSE j.gols_mandante END AS gc,
            CASE
              WHEN (CASE WHEN ec.id_clube = j.id_mandante THEN j.gols_mandante ELSE j.gols_visitante END) > (CASE WHEN ec.id_clube = j.id_mandante THEN j.gols_visitante ELSE j.gols_mandante END) THEN 3
              WHEN j.gols_mandante = j.gols_visitante THEN 1
              ELSE 0
            END AS pts
          FROM {t_ec} ec
          JOIN {t_j} j ON j.id_jogo = ec.id_jogo
          WHERE {cond}
        ),
        paired AS (
          SELECT
            a.*,
            b.km AS km_adv,
            b.sprints AS sprints_adv,
            (a.km - b.km) AS diff_km,
            (a.sprints - b.sprints) AS diff_sprints
          FROM m a
          JOIN m b ON b.id_jogo = a.id_jogo AND b.id_clube != a.id_clube
          {"WHERE a.id_clube = " + db.sql_int(clube_id) if clube_id else ""}
        )
    """

    sql_resumo = sql_base + """
        SELECT
          COUNT(DISTINCT id_jogo) AS jogos_unicos,
          COUNT(*) AS total_obs,
          AVG(km) AS media_km,
          AVG(sprints) AS media_sprints,
          COUNT(*) FILTER (WHERE km > km_adv) AS n_correu_mais,
          COUNT(*) FILTER (WHERE km > km_adv AND gp > gc) AS v_correu_mais,
          COUNT(*) FILTER (WHERE km > km_adv AND gp = gc) AS e_correu_mais,
          COUNT(*) FILTER (WHERE km > km_adv AND gp < gc) AS d_correu_mais,
          AVG(CASE WHEN km > km_adv THEN pts ELSE NULL END) AS ppg_correu_mais,
          COUNT(*) FILTER (WHERE km < km_adv) AS n_correu_menos,
          COUNT(*) FILTER (WHERE km < km_adv AND gp > gc) AS v_correu_menos,
          COUNT(*) FILTER (WHERE km < km_adv AND gp = gc) AS e_correu_menos,
          COUNT(*) FILTER (WHERE km < km_adv AND gp < gc) AS d_correu_menos,
          AVG(CASE WHEN km < km_adv THEN pts ELSE NULL END) AS ppg_correu_menos,
          COUNT(*) FILTER (WHERE sprints > sprints_adv) AS n_mais_sprints,
          COUNT(*) FILTER (WHERE sprints > sprints_adv AND gp > gc) AS v_mais_sprints,
          AVG(CASE WHEN sprints > sprints_adv THEN pts ELSE NULL END) AS ppg_mais_sprints,
          COUNT(*) FILTER (WHERE sprints < sprints_adv) AS n_menos_sprints,
          COUNT(*) FILTER (WHERE sprints < sprints_adv AND gp > gc) AS v_menos_sprints,
          AVG(CASE WHEN gp > gc THEN km ELSE NULL END) AS km_vitorias,
          AVG(CASE WHEN gp = gc THEN km ELSE NULL END) AS km_empates,
          AVG(CASE WHEN gp < gc THEN km ELSE NULL END) AS km_derrotas,
          AVG(CASE WHEN gp > gc THEN diff_km ELSE NULL END) AS diff_km_vitorias,
          AVG(CASE WHEN gp < gc THEN diff_km ELSE NULL END) AS diff_km_derrotas,
          AVG(CASE WHEN gp > gc THEN sprints ELSE NULL END) AS sprints_vitorias,
          AVG(CASE WHEN gp < gc THEN sprints ELSE NULL END) AS sprints_derrotas
        FROM paired
    """

    sql_clubes = sql_base + f"""
        SELECT
          p.id_clube,
          COALESCE(ANY_VALUE(cl.clube), CAST(p.id_clube AS VARCHAR)) AS clube,
          list(p.id_campeonato ORDER BY p.data_partida DESC)[1] AS id_campeonato,
          list(p.campeonato ORDER BY p.data_partida DESC)[1] AS campeonato,
          COUNT(*) AS jogos_fisicos,
          ROUND(AVG(p.km), 2) AS km_jogo,
          ROUND(AVG(p.km_adv), 2) AS km_adv_jogo,
          ROUND(AVG(p.diff_km), 2) AS diff_km_jogo,
          ROUND(AVG(p.sprints), 1) AS sprints_jogo,
          ROUND(AVG(p.diff_sprints), 1) AS diff_sprints_jogo,
          COUNT(*) FILTER (WHERE p.km > p.km_adv) AS jogos_correu_mais,
          COUNT(*) FILTER (WHERE p.km > p.km_adv AND p.gp > p.gc) AS vitorias_correu_mais,
          COUNT(*) FILTER (WHERE p.km > p.km_adv AND p.gp = p.gc) AS empates_correu_mais,
          COUNT(*) FILTER (WHERE p.km > p.km_adv AND p.gp < p.gc) AS derrotas_correu_mais,
          ROUND(
            CASE
              WHEN COUNT(*) FILTER (WHERE p.km > p.km_adv) = 0 THEN NULL
              ELSE SUM(CASE WHEN p.km > p.km_adv THEN p.pts ELSE 0 END) * 100.0 / (COUNT(*) FILTER (WHERE p.km > p.km_adv) * 3)
            END,
            1
          ) AS aprov_correu_mais,
          COUNT(*) FILTER (WHERE p.km < p.km_adv) AS jogos_correu_menos,
          COUNT(*) FILTER (WHERE p.km < p.km_adv AND p.gp > p.gc) AS vitorias_correu_menos,
          COUNT(*) FILTER (WHERE p.sprints > p.sprints_adv) AS jogos_mais_sprints,
          COUNT(*) FILTER (WHERE p.sprints > p.sprints_adv AND p.gp > p.gc) AS vitorias_mais_sprints,
          ROUND(AVG(CASE WHEN p.gp > p.gc THEN p.km ELSE NULL END), 2) AS km_em_vitorias,
          ROUND(AVG(CASE WHEN p.gp < p.gc THEN p.km ELSE NULL END), 2) AS km_em_derrotas
        FROM paired p
        LEFT JOIN {t_cl} cl ON cl.id_clube = p.id_clube
        GROUP BY p.id_clube
        HAVING COUNT(*) >= {1 if clube_id else 5}
    """

    sql_ligas = sql_base + """
        SELECT
          id_campeonato,
          ANY_VALUE(campeonato) AS campeonato,
          ANY_VALUE(pais) AS pais,
          COUNT(DISTINCT id_jogo) AS jogos,
          ROUND(AVG(km), 2) AS km_medio,
          ROUND(AVG(sprints), 1) AS sprints_medio,
          ROUND(
            CASE
              WHEN COUNT(*) FILTER (WHERE km > km_adv) = 0 THEN NULL
              ELSE COUNT(*) FILTER (WHERE km > km_adv AND gp > gc) * 100.0 / COUNT(*) FILTER (WHERE km > km_adv)
            END,
            1
          ) AS pct_vit_correu_mais,
          ROUND(
            CASE
              WHEN COUNT(*) FILTER (WHERE km < km_adv) = 0 THEN NULL
              ELSE COUNT(*) FILTER (WHERE km < km_adv AND gp > gc) * 100.0 / COUNT(*) FILTER (WHERE km < km_adv)
            END,
            1
          ) AS pct_vit_correu_menos,
          ROUND(
            CASE
              WHEN COUNT(*) FILTER (WHERE sprints > sprints_adv) = 0 THEN NULL
              ELSE COUNT(*) FILTER (WHERE sprints > sprints_adv AND gp > gc) * 100.0 / COUNT(*) FILTER (WHERE sprints > sprints_adv)
            END,
            1
          ) AS pct_vit_mais_sprints
        FROM paired
        GROUP BY 1
        HAVING COUNT(DISTINCT id_jogo) >= 10
        ORDER BY km_medio DESC
    """

    k_suf = f"{campeonato_id}_{temporada}_{clube_id}"
    par = db.run_parallel({
        "resumo": lambda: db.query(sql_resumo, cache_key=f"fis_res_v1_{k_suf}"),
        "clubes": lambda: db.query(sql_clubes, cache_key=f"fis_cl_v1_{k_suf}"),
        "ligas": lambda: db.query(sql_ligas, cache_key=f"fis_lg_v1_{k_suf}"),
        "filtros": lambda: _opcoes_filtros_rankings(campeonato_id),
    })

    rr = par["resumo"][0] if par["resumo"] else {}
    n_cm = int(_num(rr.get("n_correu_mais")))
    n_cl = int(_num(rr.get("n_correu_menos")))
    n_ms = int(_num(rr.get("n_mais_sprints")))
    n_ls = int(_num(rr.get("n_menos_sprints")))

    pct_v_cm = round(_num(rr.get("v_correu_mais")) / n_cm * 100.0, 1) if n_cm > 0 else 0.0
    pct_e_cm = round(_num(rr.get("e_correu_mais")) / n_cm * 100.0, 1) if n_cm > 0 else 0.0
    pct_d_cm = round(_num(rr.get("d_correu_mais")) / n_cm * 100.0, 1) if n_cm > 0 else 0.0
    pct_v_cl = round(_num(rr.get("v_correu_menos")) / n_cl * 100.0, 1) if n_cl > 0 else 0.0
    pct_v_ms = round(_num(rr.get("v_mais_sprints")) / n_ms * 100.0, 1) if n_ms > 0 else 0.0
    pct_v_ls = round(_num(rr.get("v_menos_sprints")) / n_ls * 100.0, 1) if n_ls > 0 else 0.0

    resumo_global = {
        "jogos_analisados": int(_num(rr.get("jogos_unicos"))),
        "total_observacoes": int(_num(rr.get("total_obs"))),
        "media_km": _r(rr.get("media_km"), 2),
        "media_sprints": _r(rr.get("media_sprints"), 1),
        "n_correu_mais": n_cm,
        "pct_vitoria_correu_mais": pct_v_cm,
        "pct_empate_correu_mais": pct_e_cm,
        "pct_derrota_correu_mais": pct_d_cm,
        "ppg_correu_mais": _r(rr.get("ppg_correu_mais"), 2),
        "n_correu_menos": n_cl,
        "pct_vitoria_correu_menos": pct_v_cl,
        "ppg_correu_menos": _r(rr.get("ppg_correu_menos"), 2),
        "delta_vitoria_corrida": round(pct_v_cm - pct_v_cl, 1),
        "pct_vitoria_mais_sprints": pct_v_ms,
        "pct_vitoria_menos_sprints": pct_v_ls,
        "delta_vitoria_sprints": round(pct_v_ms - pct_v_ls, 1),
        "ppg_mais_sprints": _r(rr.get("ppg_mais_sprints"), 2),
        "km_vitorias": _r(rr.get("km_vitorias"), 2),
        "km_empates": _r(rr.get("km_empates"), 2),
        "km_derrotas": _r(rr.get("km_derrotas"), 2),
        "diff_km_vitorias": _r(rr.get("diff_km_vitorias"), 2),
        "diff_km_derrotas": _r(rr.get("diff_km_derrotas"), 2),
        "sprints_vitorias": _r(rr.get("sprints_vitorias"), 1),
        "sprints_derrotas": _r(rr.get("sprints_derrotas"), 1),
    }

    clubes = []
    for c in par["clubes"]:
        jf = int(_num(c.get("jogos_fisicos")))
        jcm = int(_num(c.get("jogos_correu_mais")))
        jcl = int(_num(c.get("jogos_correu_menos")))
        jms = int(_num(c.get("jogos_mais_sprints")))
        pv_cm = round(_num(c.get("vitorias_correu_mais")) / jcm * 100.0, 1) if jcm > 0 else None
        pv_cl = round(_num(c.get("vitorias_correu_menos")) / jcl * 100.0, 1) if jcl > 0 else None
        pv_ms = round(_num(c.get("vitorias_mais_sprints")) / jms * 100.0, 1) if jms > 0 else None
        clubes.append({
            "id_clube": int(c["id_clube"]),
            "clube": c.get("clube"),
            "url_escudo": db.img_clube(c["id_clube"]),
            "id_campeonato": c.get("id_campeonato"),
            "campeonato": c.get("campeonato"),
            "jogos_fisicos": jf,
            "km_jogo": _r(c.get("km_jogo"), 2),
            "km_adv_jogo": _r(c.get("km_adv_jogo"), 2),
            "diff_km_jogo": _r(c.get("diff_km_jogo"), 2),
            "sprints_jogo": _r(c.get("sprints_jogo"), 1),
            "diff_sprints_jogo": _r(c.get("diff_sprints_jogo"), 1),
            "jogos_correu_mais": jcm,
            "pct_jogos_correu_mais": round(jcm / jf * 100.0, 1) if jf > 0 else 0.0,
            "vitorias_correu_mais": int(_num(c.get("vitorias_correu_mais"))),
            "empates_correu_mais": int(_num(c.get("empates_correu_mais"))),
            "derrotas_correu_mais": int(_num(c.get("derrotas_correu_mais"))),
            "pct_vitoria_correu_mais": pv_cm,
            "aprov_correu_mais": _r(c.get("aprov_correu_mais"), 1),
            "jogos_correu_menos": jcl,
            "pct_vitoria_correu_menos": pv_cl,
            "delta_vitoria_corrida": round(pv_cm - pv_cl, 1) if (pv_cm is not None and pv_cl is not None) else None,
            "pct_vitoria_mais_sprints": pv_ms,
            "km_em_vitorias": _r(c.get("km_em_vitorias"), 2),
            "km_em_derrotas": _r(c.get("km_em_derrotas"), 2),
        })

    campos_validos = {
        "pct_vitoria_correu_mais", "km_jogo", "diff_km_jogo", "sprints_jogo",
        "pct_jogos_correu_mais", "aprov_correu_mais", "delta_vitoria_corrida",
        "pct_vitoria_mais_sprints", "jogos_fisicos",
    }
    ord_key = ordenar if ordenar in campos_validos else "pct_vitoria_correu_mais"
    reverso = (ordem or "desc").lower() != "asc"
    clubes.sort(
        key=lambda x: (x.get(ord_key) is not None, float(x.get(ord_key) or -9999.0), x["jogos_fisicos"]),
        reverse=reverso,
    )

    total = len(clubes)
    total_pag = max(1, math.ceil(total / POR_PAGINA))
    pag = max(1, min(int(pagina or 1), total_pag))
    ini = (pag - 1) * POR_PAGINA

    por_liga = [
        {**lg, "url_logo": db.img_liga(lg.get("id_campeonato"))}
        for lg in par["ligas"]
    ]

    return {
        "resumo_global": resumo_global,
        "por_liga": por_liga,
        "clubes": clubes[ini:ini + POR_PAGINA],
        "pagina": pag,
        "por_pagina": POR_PAGINA,
        "total": total,
        "total_paginas": total_pag,
        "ordenar": ord_key,
        "ordem": "desc" if reverso else "asc",
        "filtros": par["filtros"],
    }


def analise_fisica_individual(
    *,
    campeonato_id: int | None = None,
    temporada: str | None = None,
    clube_id: int | None = None,
    posicao: str | None = None,
    busca: str | None = None,
    min_minutos: int = 270,
    ordenar: str = "distancia_km_p90",
    ordem: str = "desc",
    pagina: int = 1,
) -> dict[str, Any]:
    t_ej = db.tbl("estatisticas_jogadores")
    t_j = db.tbl("jogos")
    t_jog = db.tbl("jogadores")
    t_cl = db.tbl("clubes")

    wheres = [
        "ej.id_jogador IS NOT NULL",
        "ej.minutos_jogados > 0",
        "ej.distancia_percorrida_km IS NOT NULL",
        "ej.distancia_percorrida_km > 0",
    ]
    if campeonato_id:
        wheres.append(f"j.id_campeonato = {db.sql_int(campeonato_id)}")
    if temporada:
        wheres.append(f"ej.temporada = {db.sql_str(temporada)}")
    if clube_id:
        wheres.append(f"ej.id_clube = {db.sql_int(clube_id)}")
    cond = " AND ".join(wheres)

    sql = f"""
        SELECT
          ej.id_jogador,
          COALESCE(ANY_VALUE(jog.nome_jogador), ANY_VALUE(ej.nome_jogador)) AS nome_jogador,
          list(ej.id_clube ORDER BY ej.data_partida DESC)[1] AS id_clube,
          COALESCE(ANY_VALUE(cl.clube), list(ej.clube ORDER BY ej.data_partida DESC)[1]) AS clube,
          list(ej.campeonato ORDER BY ej.data_partida DESC)[1] AS campeonato,
          list(ej.posicao ORDER BY ej.data_partida DESC) FILTER (WHERE ej.posicao IS NOT NULL)[1] AS posicao,
          CAST(FLOOR(MAX(ej.idade_na_partida)) AS BIGINT) AS idade,
          COUNT(*) AS jogos_fisicos,
          SUM(ej.minutos_jogados) AS minutos,
          SUM(ej.distancia_percorrida_km) AS sum_dist,
          SUM(COALESCE(ej.distancia_caminhando_km, 0)) AS sum_walk,
          SUM(COALESCE(ej.distancia_trotando_km, 0)) AS sum_jog,
          SUM(COALESCE(ej.distancia_correndo_km, 0)) AS sum_run,
          SUM(COALESCE(ej.distancia_alta_velocidade_km, 0)) AS sum_hsr,
          SUM(COALESCE(ej.distancia_sprint_km, 0)) AS sum_spr_km,
          SUM(COALESCE(ej.corridas_alta_intensidade, 0)) AS sum_hi_runs,
          SUM(COALESCE(ej.sprints, 0)) AS sum_sprints,
          MAX(ej.velocidade_maxima_kmh) AS vel_max_kmh,
          AVG(ej.velocidade_media_kmh) AS vel_media_kmh
        FROM {t_ej} ej
        JOIN {t_j} j ON j.id_jogo = ej.id_jogo
        LEFT JOIN {t_jog} jog ON jog.id_jogador = ej.id_jogador
        LEFT JOIN {t_cl} cl ON cl.id_clube = ej.id_clube
        WHERE {cond}
        GROUP BY ej.id_jogador
        HAVING SUM(ej.minutos_jogados) >= 90
    """
    rows = db.query(sql, cache_key=f"fis_ind_v1_{campeonato_id}_{temporada}_{clube_id}")

    atletas = []
    por_pos_acc: dict[str, list[dict[str, float]]] = {}
    q = (busca or "").strip().lower()
    ef_min = 90 if q else max(90, int(min_minutos))

    for r in rows:
        mins = int(_num(r.get("minutos")))
        p90 = 90.0 / mins
        dist = _num(r.get("sum_dist"))
        walk = _num(r.get("sum_walk"))
        jog_km = _num(r.get("sum_jog"))
        run_km = _num(r.get("sum_run"))
        hsr = _num(r.get("sum_hsr"))
        spr_km = _num(r.get("sum_spr_km"))
        zonas_tot = walk + jog_km + run_km + hsr + spr_km
        pos = r.get("posicao") or "Meio-campista"

        item = {
            "id_jogador": int(r["id_jogador"]),
            "nome_jogador": r.get("nome_jogador"),
            "url_foto": db.img_jogador(r["id_jogador"]),
            "id_clube": r.get("id_clube"),
            "clube": r.get("clube"),
            "url_escudo": db.img_clube(r.get("id_clube")),
            "campeonato": r.get("campeonato"),
            "posicao": pos,
            "idade": int(r["idade"]) if r.get("idade") is not None else None,
            "jogos_fisicos": int(_num(r.get("jogos_fisicos"))),
            "minutos": mins,
            "distancia_km_p90": round(dist * p90, 2),
            "hsr_km_p90": round(hsr * p90, 2),
            "sprint_km_p90": round(spr_km * p90, 2),
            "corridas_alta_int_p90": round(_num(r.get("sum_hi_runs")) * p90, 1),
            "sprints_p90": round(_num(r.get("sum_sprints")) * p90, 1),
            "vel_max_kmh": _r(r.get("vel_max_kmh"), 1),
            "vel_media_kmh": _r(r.get("vel_media_kmh"), 2),
            "zonas_pct": {
                "caminhando": round(walk / zonas_tot * 100.0, 1) if zonas_tot > 0 else 0.0,
                "trotando": round(jog_km / zonas_tot * 100.0, 1) if zonas_tot > 0 else 0.0,
                "correndo": round(run_km / zonas_tot * 100.0, 1) if zonas_tot > 0 else 0.0,
                "alta_vel": round(hsr / zonas_tot * 100.0, 1) if zonas_tot > 0 else 0.0,
                "sprint": round(spr_km / zonas_tot * 100.0, 1) if zonas_tot > 0 else 0.0,
            } if zonas_tot > 0 else None,
        }
        if mins >= 270:
            por_pos_acc.setdefault(pos, []).append({
                "dist": item["distancia_km_p90"],
                "hsr": item["hsr_km_p90"],
                "spr_km": item["sprint_km_p90"],
                "sprints": item["sprints_p90"],
                "vel": item["vel_max_kmh"] or 0.0,
            })

        if mins < ef_min:
            continue
        if posicao and pos != posicao:
            continue
        if q and q not in (item["nome_jogador"] or "").lower() and q not in (item["clube"] or "").lower():
            continue
        atletas.append(item)

    benchmarks = []
    for pos_k in ["Atacante", "Meio-campista", "Defensor", "Goleiro"]:
        lst = por_pos_acc.get(pos_k) or []
        if not lst:
            continue
        n = len(lst)
        vels = [x["vel"] for x in lst if x["vel"] > 0]
        benchmarks.append({
            "posicao": pos_k,
            "atletas": n,
            "distancia_km_p90": round(sum(x["dist"] for x in lst) / n, 2),
            "hsr_km_p90": round(sum(x["hsr"] for x in lst) / n, 2),
            "sprint_km_p90": round(sum(x["spr_km"] for x in lst) / n, 2),
            "sprints_p90": round(sum(x["sprints"] for x in lst) / n, 1),
            "vel_max_media": round(sum(vels) / len(vels), 1) if vels else None,
        })

    campos_ok = {"distancia_km_p90", "hsr_km_p90", "sprint_km_p90", "sprints_p90", "corridas_alta_int_p90", "vel_max_kmh", "vel_media_kmh"}
    ord_k = ordenar if ordenar in campos_ok else "distancia_km_p90"
    reverso = (ordem or "desc").lower() != "asc"
    atletas.sort(key=lambda x: (x.get(ord_k) is not None, float(x.get(ord_k) or -9999.0), x["minutos"]), reverse=reverso)

    total = len(atletas)
    total_pag = max(1, math.ceil(total / POR_PAGINA))
    pag = max(1, min(int(pagina or 1), total_pag))
    ini = (pag - 1) * POR_PAGINA

    return {
        "benchmarks_posicao": benchmarks,
        "atletas": atletas[ini:ini + POR_PAGINA],
        "pagina": pag,
        "por_pagina": POR_PAGINA,
        "total": total,
        "total_paginas": total_pag,
        "ordenar": ord_k,
        "ordem": "desc" if reverso else "asc",
        "filtros": _opcoes_filtros_rankings(campeonato_id),
    }
