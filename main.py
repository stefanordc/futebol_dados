import argparse
import html
import json
import logging
import os
import random
import re
import shutil
import smtplib
import ssl
import subprocess
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path

from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException

try:
    import undetected_chromedriver as uc
except ImportError:
    uc = None

from motherduck_db import MotherDuckClient


# =============================================================================
# CONFIGURAÇÕES GERAIS
# =============================================================================

PASTA_CONFIG = Path(__file__).resolve().parent
ARQUIVO_CAMPEONATOS_PADRAO = PASTA_CONFIG / "campeonatos.json"
ARQUIVO_CLUBES_PADRAO = PASTA_CONFIG / "clubes.json"
ARQUIVO_RESUMO_COLETA = PASTA_CONFIG / "backups_logs" / "coleta_diaria_resumo.json"
DEFAULT_EMAIL = "stefanobrunofaria@gmail.com"

BASE_URL = "https://www.sofascore.com/api/v1"
BRASILIA_TZ = timezone(timedelta(hours=-3))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("scoutmatch_coleta")


# =============================================================================
# DICIONÁRIOS (PAÍSES/NACIONALIDADES PT-BR + COLUNAS SNAKE_CASE)
# =============================================================================

# Usado para nacionalidade dos jogadores e país dos clubes (país do campeonato vem direto do campeonatos.json)
MAPA_PAISES_PT = {
    # América do Sul
    "Argentina": "Argentina",
    "Bolivia": "Bolívia",
    "Brazil": "Brasil",
    "Chile": "Chile",
    "Colombia": "Colômbia",
    "Ecuador": "Equador",
    "French Guiana": "Guiana Francesa",
    "Guyana": "Guiana",
    "Paraguay": "Paraguai",
    "Peru": "Peru",
    "Suriname": "Suriname",
    "Uruguay": "Uruguai",
    "Venezuela": "Venezuela",
    # América do Norte, Central e Caribe
    "Antigua and Barbuda": "Antígua e Barbuda",
    "Aruba": "Aruba",
    "Barbados": "Barbados",
    "Belize": "Belize",
    "Bermuda": "Bermudas",
    "Canada": "Canadá",
    "Costa Rica": "Costa Rica",
    "Cuba": "Cuba",
    "Curacao": "Curaçao",
    "Curaçao": "Curaçao",
    "Dominica": "Dominica",
    "Dominican Republic": "República Dominicana",
    "El Salvador": "El Salvador",
    "Grenada": "Granada",
    "Guadeloupe": "Guadalupe",
    "Guatemala": "Guatemala",
    "Haiti": "Haiti",
    "Honduras": "Honduras",
    "Jamaica": "Jamaica",
    "Martinique": "Martinica",
    "Mexico": "México",
    "Montserrat": "Montserrat",
    "Nicaragua": "Nicarágua",
    "Panama": "Panamá",
    "Puerto Rico": "Porto Rico",
    "Saint Kitts and Nevis": "São Cristóvão e Névis",
    "Saint Lucia": "Santa Lúcia",
    "Saint Vincent and the Grenadines": "São Vicente e Granadinas",
    "Trinidad and Tobago": "Trinidad e Tobago",
    "USA": "Estados Unidos",
    "United States": "Estados Unidos",
    # Europa
    "Albania": "Albânia",
    "Andorra": "Andorra",
    "Armenia": "Armênia",
    "Austria": "Áustria",
    "Azerbaijan": "Azerbaijão",
    "Belarus": "Bielorrússia",
    "Belgium": "Bélgica",
    "Bosnia & Herzegovina": "Bósnia e Herzegovina",
    "Bosnia and Herzegovina": "Bósnia e Herzegovina",
    "Bulgaria": "Bulgária",
    "Croatia": "Croácia",
    "Cyprus": "Chipre",
    "Czech Republic": "República Tcheca",
    "Czechia": "República Tcheca",
    "Denmark": "Dinamarca",
    "England": "Inglaterra",
    "Estonia": "Estônia",
    "Faroe Islands": "Ilhas Faroé",
    "Finland": "Finlândia",
    "France": "França",
    "Georgia": "Geórgia",
    "Germany": "Alemanha",
    "Gibraltar": "Gibraltar",
    "Greece": "Grécia",
    "Hungary": "Hungria",
    "Iceland": "Islândia",
    "Ireland": "Irlanda",
    "Republic of Ireland": "Irlanda",
    "Israel": "Israel",
    "Italy": "Itália",
    "Kazakhstan": "Cazaquistão",
    "Kosovo": "Kosovo",
    "Latvia": "Letônia",
    "Liechtenstein": "Liechtenstein",
    "Lithuania": "Lituânia",
    "Luxembourg": "Luxemburgo",
    "Malta": "Malta",
    "Moldova": "Moldávia",
    "Monaco": "Mônaco",
    "Montenegro": "Montenegro",
    "Netherlands": "Holanda",
    "North Macedonia": "Macedônia do Norte",
    "Northern Ireland": "Irlanda do Norte",
    "Norway": "Noruega",
    "Poland": "Polônia",
    "Portugal": "Portugal",
    "Romania": "Romênia",
    "Russia": "Rússia",
    "San Marino": "San Marino",
    "Scotland": "Escócia",
    "Serbia": "Sérvia",
    "Slovakia": "Eslováquia",
    "Slovenia": "Eslovênia",
    "Spain": "Espanha",
    "Sweden": "Suécia",
    "Switzerland": "Suíça",
    "Turkey": "Turquia",
    "Türkiye": "Turquia",
    "Ukraine": "Ucrânia",
    "Wales": "País de Gales",
    # África
    "Algeria": "Argélia",
    "Angola": "Angola",
    "Benin": "Benin",
    "Botswana": "Botsuana",
    "Burkina Faso": "Burkina Faso",
    "Burundi": "Burundi",
    "Cameroon": "Camarões",
    "Cape Verde": "Cabo Verde",
    "Cape Verde Islands": "Cabo Verde",
    "Central African Republic": "República Centro-Africana",
    "Chad": "Chade",
    "Comoros": "Comores",
    "Congo": "Congo",
    "Congo Republic": "Congo",
    "DR Congo": "República Democrática do Congo",
    "Democratic Republic of the Congo": "República Democrática do Congo",
    "Côte d'Ivoire": "Costa do Marfim",
    "Ivory Coast": "Costa do Marfim",
    "Egypt": "Egito",
    "Equatorial Guinea": "Guiné Equatorial",
    "Eritrea": "Eritreia",
    "Eswatini": "Essuatíni",
    "Ethiopia": "Etiópia",
    "Gabon": "Gabão",
    "Gambia": "Gâmbia",
    "The Gambia": "Gâmbia",
    "Ghana": "Gana",
    "Guinea": "Guiné",
    "Guinea-Bissau": "Guiné-Bissau",
    "Guinea Bissau": "Guiné-Bissau",
    "Kenya": "Quênia",
    "Lesotho": "Lesoto",
    "Liberia": "Libéria",
    "Libya": "Líbia",
    "Madagascar": "Madagascar",
    "Malawi": "Malaui",
    "Mali": "Mali",
    "Mauritania": "Mauritânia",
    "Mauritius": "Maurício",
    "Mayotte": "Mayotte",
    "Morocco": "Marrocos",
    "Mozambique": "Moçambique",
    "Namibia": "Namíbia",
    "Niger": "Níger",
    "Nigeria": "Nigéria",
    "Reunion": "Reunião",
    "Réunion": "Reunião",
    "Rwanda": "Ruanda",
    "Sao Tome and Principe": "São Tomé e Príncipe",
    "Senegal": "Senegal",
    "Seychelles": "Seicheles",
    "Sierra Leone": "Serra Leoa",
    "Somalia": "Somália",
    "South Africa": "África do Sul",
    "South Sudan": "Sudão do Sul",
    "Sudan": "Sudão",
    "Tanzania": "Tanzânia",
    "Togo": "Togo",
    "Tunisia": "Tunísia",
    "Uganda": "Uganda",
    "Zambia": "Zâmbia",
    "Zimbabwe": "Zimbábue",
    # Ásia e Oceania
    "Afghanistan": "Afeganistão",
    "Australia": "Austrália",
    "Bahrain": "Bahrein",
    "Bangladesh": "Bangladesh",
    "China": "China",
    "Chinese Taipei": "Taiwan",
    "Fiji": "Fiji",
    "Guam": "Guam",
    "Hong Kong": "Hong Kong",
    "India": "Índia",
    "Indonesia": "Indonésia",
    "Iran": "Irã",
    "Iraq": "Iraque",
    "Japan": "Japão",
    "Jordan": "Jordânia",
    "Korea Republic": "Coreia do Sul",
    "Kuwait": "Kuwait",
    "Kyrgyzstan": "Quirguistão",
    "Lebanon": "Líbano",
    "Malaysia": "Malásia",
    "New Caledonia": "Nova Caledônia",
    "New Zealand": "Nova Zelândia",
    "North Korea": "Coreia do Norte",
    "Oman": "Omã",
    "Pakistan": "Paquistão",
    "Palestine": "Palestina",
    "Philippines": "Filipinas",
    "Qatar": "Catar",
    "Saudi Arabia": "Arábia Saudita",
    "Singapore": "Singapura",
    "South Korea": "Coreia do Sul",
    "Syria": "Síria",
    "Tahiti": "Polinésia Francesa",
    "Tajikistan": "Tajiquistão",
    "Thailand": "Tailândia",
    "Turkmenistan": "Turcomenistão",
    "United Arab Emirates": "Emirados Árabes Unidos",
    "Uzbekistan": "Uzbequistão",
    "Vietnam": "Vietnã",
    "Yemen": "Iêmen",
}

MAPA_POSICOES = {
    "G": "Goleiro",
    "D": "Defensor",
    "M": "Meio-campista",
    "F": "Atacante",
}

MAPA_PERIODOS = {
    "ALL": "Completo",
    "1ST": "1",
    "2ND": "2",
    "ET1": "Prorrogação 1",
    "ET2": "Prorrogação 2",
}

ORDEM_PERIODOS = {
    "Completo": 1,
    "1": 2,
    "2": 3,
    "Prorrogação 1": 4,
    "Prorrogação 2": 5,
}

# Coletivas em snake_case (rating -> distancia_percorrida_km -> sprints -> Gerais -> Ofensivos -> Defensivos)
MAPA_STATS_COLETIVAS = {
    # 1. Rating e Dados físicos
    "avgRating": ("rating", None),
    "kilometersCovered": ("distancia_percorrida_km", None),
    "kilometersCoveredOutfieldPlayers": ("distancia_percorrida_km", None),
    "numberOfSprints": ("sprints", None),
    # 2. Dados gerais
    "ballPossession": ("posse_bola_pct", None),
    "passes": ("total_passes", None),
    "accuratePasses": ("passes_certos", None),
    "totalOwnHalfPasses": ("passes_proprio_campo", None),
    "totalOppositionHalfPasses": ("passes_campo_adversario", None),
    "accurateLongBalls": ("bolas_longas_certas", "total_bolas_longas"),
    "duelWonPercent": ("duelos_ganhos_pct", None),
    "groundDuelsPercentage": ("duelos_terrestres_ganhos", "total_duelos_terrestres"),
    "aerialDuelsPercentage": ("duelos_aereos_ganhos", "total_duelos_aereos"),
    "throwIns": ("arremessos_laterais", None),
    "fouls": ("faltas_cometidas", None),
    "freeKicks": ("tiros_livres", None),
    "yellowCards": ("cartoes_amarelos", None),
    "redCards": ("cartoes_vermelhos", None),
    # 3. Dados ofensivos
    "expectedGoals": ("xg", None),
    "expectedGoalsOnTarget": ("xgot", None),
    "xgOnTarget": ("xgot", None),
    "xgOpenPlay": ("xg_bola_rolando", None),
    "xgSetPlay": ("xg_bola_parada", None),
    "xgNonPenalty": ("xg_sem_penaltis", None),
    "totalShotsOnGoal": ("total_finalizacoes", None),
    "shotsOnGoal": ("finalizacoes_no_gol", None),
    "shotsOffGoal": ("finalizacoes_fora", None),
    "blockedScoringAttempt": ("finalizacoes_bloqueadas", None),
    "hitWoodwork": ("bolas_na_trave", None),
    "totalShotsInsideBox": ("finalizacoes_dentro_area", None),
    "totalShotsOutsideBox": ("finalizacoes_fora_area", None),
    "bigChanceCreated": ("grandes_chances_criadas", None),
    "bigChanceScored": ("grandes_chances_convertidas", None),
    "bigChanceMissed": ("grandes_chances_perdidas", None),
    "cornerKicks": ("escanteios", None),
    "finalThirdEntries": ("entradas_terco_final", None),
    "finalThirdPhaseStatistic": ("passes_terco_final_certos", "total_passes_terco_final"),
    "touchesInOppBox": ("toques_area_adversaria", None),
    "accurateThroughBall": ("passes_profundidade_certos", None),
    "accurateCross": ("cruzamentos_certos", "total_cruzamentos"),
    "dribblesPercentage": ("dribles_certos", "total_dribles"),
    "fouledFinalThird": ("faltas_sofridas_terco_final", None),
    "offsides": ("impedimentos", None),
    "dispossessed": ("desarmado", None),
    # 4. Dados defensivos
    "totalTackle": ("desarmes", None),
    "wonTacklePercent": ("desarmes_ganhos", None),
    "interceptionWon": ("interceptacoes", None),
    "ballRecovery": ("recuperacoes_bola", None),
    "totalClearance": ("cortes", None),
    "errorsLeadToShot": ("erros_finalizacao", None),
    "errorsLeadToGoal": ("erros_gol", None),
    "goalkeeperSaves": ("defesas_goleiro", None),
    "diveSaves": ("grandes_defesas", None),
    "bigSaves": ("grandes_defesas", None),
    "goalsPrevented": ("gols_evitados", None),
    "penaltySaves": ("penaltis_defendidos", None),
    "highClaims": ("saidas_alto_seguras", None),
    "punches": ("socos_bola", None),
    "goalKicks": ("tiros_de_meta", None),
}

# Individuais em snake_case
MAPA_STATS_INDIVIDUAIS = {
    # Resumo
    "minutesPlayed": "minutos_jogados",
    "rating": "rating",
    "touches": "acoes_com_bola",
    "possessionLostCtrl": "perdas_posse",
    "wasFouled": "faltas_sofridas",
    "fouls": "faltas_cometidas",
    "totalOffside": "impedimentos",
    "dispossessed": "desarmado",
    "unsuccessfulTouch": "dominios_mal_sucedidos",
    "penaltyWon": "penaltis_sofridos",
    "penaltyConceded": "penaltis_cometidos",
    "ownGoals": "gols_contra",
    # Finalização
    "goals": "gols",
    "expectedGoals": "xg",
    "expectedGoalsOnTarget": "xgot",
    "goalAssist": "assistencias",
    "expectedAssists": "xa",
    "totalShots": "total_finalizacoes",
    "onTargetScoringAttempt": "finalizacoes_no_gol",
    "shotOffTarget": "finalizacoes_fora",
    "blockedScoringAttempt": "finalizacoes_bloqueadas",
    "hitWoodwork": "bolas_na_trave",
    "bigChanceCreated": "grandes_chances_criadas",
    "bigChanceMissed": "grandes_chances_perdidas",
    "penaltyMiss": "penaltis_perdidos",
    "penaltyScored": "gols_penalti",
    "penaltyShootoutGoal": "penaltis_disputa_convertidos",
    "penaltyShootoutMiss": "penaltis_disputa_perdidos",
    "shotValueNormalized": "valor_finalizacao",
    # Passes
    "totalPass": "total_passes",
    "accuratePass": "passes_certos",
    "keyPass": "passes_decisivos",
    "totalCross": "total_cruzamentos",
    "accurateCross": "cruzamentos_certos",
    "totalLongBalls": "total_bolas_longas",
    "accurateLongBalls": "bolas_longas_certas",
    "totalOwnHalfPasses": "total_passes_proprio_campo",
    "accurateOwnHalfPasses": "passes_proprio_campo_certos",
    "totalOppositionHalfPasses": "total_passes_campo_adversario",
    "accurateOppositionHalfPasses": "passes_campo_adversario_certos",
    "totalFinalThirdPasses": "total_passes_terco_final",
    "accurateFinalThirdPasses": "passes_terco_final_certos",
    "totalChippedPasses": "total_lancamentos",
    "accurateChippedPasses": "lancamentos_certos",
    "accurateThroughBall": "passes_profundidade_certos",
    "passValueNormalized": "valor_passe",
    # Dribles, Conduções e Duelos
    "totalContest": "dribles_tentados",
    "wonContest": "dribles_certos",
    "ballCarriesCount": "conducoes_bola",
    "progressiveBallCarriesCount": "conducoes_progressivas",
    "totalBallCarriesDistance": "distancia_conducoes_m",
    "totalProgressiveBallCarriesDistance": "distancia_conducoes_progressivas_m",
    "bestBallCarryProgression": "maior_progressao_conducao_m",
    "totalProgression": "progressao_total_m",
    "duelWon": "duelos_terrestres_ganhos",
    "duelLost": "duelos_terrestres_perdidos",
    "aerialWon": "duelos_aereos_ganhos",
    "aerialLost": "duelos_aereos_perdidos",
    "challengeLost": "dribles_sofridos",
    "dribbleValueNormalized": "valor_drible",
    # Defesa
    "totalTackle": "total_desarmes",
    "wonTackle": "desarmes_ganhos",
    "interceptionWon": "interceptacoes",
    "totalClearance": "cortes",
    "outfielderBlock": "bloqueios_defensivos",
    "ballRecovery": "recuperacoes_bola",
    "lastManTackle": "desarme_ultimo_homem",
    "clearanceOffLine": "cortes_em_cima_linha",
    "errorLeadToAShot": "erros_finalizacao",
    "errorLeadToAGoal": "erros_gol",
    "defensiveValueNormalized": "valor_defensivo",
    # Goleiro
    "saves": "defesas_goleiro",
    "savedShotsFromInsideTheBox": "defesas_dentro_area",
    "punches": "socos_bola",
    "runsOut": "total_saidas_gol",
    "successfulRunsOut": "saidas_gol_certas",
    "goodHighClaim": "saidas_alto_seguras",
    "crossNotClaimed": "cruzamentos_nao_interceptados",
    "totalKeeperSweeper": "total_acoes_goleiro_libero",
    "accurateKeeperSweeper": "acoes_goleiro_libero_certas",
    "goalsPrevented": "gols_evitados",
    "goalsConceded": "gols_sofridos",
    "penaltyFaced": "penaltis_enfrentados",
    "penaltySave": "penaltis_defendidos",
    "penaltyShootoutSave": "penaltis_disputa_defendidos",
    "keeperSaveValue": "valor_defesas_goleiro",
    "goalkeeperValueNormalized": "valor_goleiro",
    # Físico
    "distanceCovered": "distancia_percorrida_km",
    "kilometersCovered": "distancia_percorrida_km",
    "sprints": "sprints",
    "numberOfSprints": "sprints",
    "topSpeed": "velocidade_maxima_kmh",
    "maxSpeed": "velocidade_maxima_kmh",
    "averageSpeed": "velocidade_media_kmh",
    "walkingDistance": "distancia_caminhando_km",
    "joggingDistance": "distancia_trotando_km",
    "runningDistance": "distancia_correndo_km",
    "metersCoveredRunningKm": "distancia_correndo_km",
    "highSpeedRunningDistance": "distancia_alta_velocidade_km",
    "metersCoveredHighSpeedRunningKm": "distancia_alta_velocidade_km",
    "sprintingDistance": "distancia_sprint_km",
    "metersCoveredSprintingKm": "distancia_sprint_km",
    "highIntensityRuns": "corridas_alta_intensidade",
}

MAPA_DESFECHO_CHUTE = {
    "goal": "Gol",
    "save": "Defendido pelo goleiro",
    "miss": "Para fora",
    "block": "Bloqueado",
    "post": "Na trave",
}

MAPA_TIPO_GOL = {
    "regular": "Normal",
    "own": "Gol contra",
    "ownGoal": "Gol contra",
    "own-goal": "Gol contra",
    "penalty": "Pênalti",
}

MAPA_SITUACAO_CHUTE = {
    "assisted": "Com assistência",
    "regular": "Jogada normal",
    "set-piece": "Bola parada",
    "corner": "Escanteio",
    "free-kick": "Cobrança de falta",
    "penalty": "Pênalti",
    "shootout": "Disputa de pênaltis",
    "fast-break": "Contra-ataque",
    "throw-in-set-piece": "Cobrança de lateral",
}

MAPA_PARTE_CORPO = {
    "right-foot": "Pé direito",
    "left-foot": "Pé esquerdo",
    "head": "Cabeça",
    "other": "Outra parte do corpo",
}

MAPA_REGIAO_GOL = {
    "high-left": "Ângulo superior esquerdo",
    "high-centre": "Alto no centro",
    "high-right": "Ângulo superior direito",
    "low-left": "Canto inferior esquerdo",
    "low-centre": "Rasteiro no centro",
    "low-right": "Canto inferior direito",
    "left": "Fora à esquerda",
    "right": "Fora à direita",
    "high": "Por cima do gol",
    "close-left": "Rente à trave esquerda",
    "close-right": "Rente à trave direita",
    "close-high": "Rente ao travessão",
    "close-high-left": "Rente ao ângulo esquerdo",
    "close-high-right": "Rente ao ângulo direito",
    "left-post": "Trave esquerda",
    "right-post": "Trave direita",
    "crossbar": "Travessão",
}

TERMOS_STATUS_EXCLUIDOS = (
    "award",
    "walkover",
    "w.o",
    "cancel",
    "abandon",
    "postpon",
    "suspend",
    "interrupt",
    "forfeit",
    "retired",
    "default",
    "disqualif",
)

CHAVES_ID_CLUBE = ("id", "id_clube", "clube_id", "sofascore_id", "id_sofascore", "team_id")
CHAVES_NOME_CLUBE = ("nome", "name", "clube", "nome_clube", "nome_padronizado", "padronizado")


# =============================================================================
# UTILITÁRIOS E CARREGAMENTO DE CONFIGS (CAMPEONATOS.JSON + CLUBES.JSON)
# =============================================================================

def _to_int(valor):
    if valor in (None, ""):
        return None
    try:
        return int(float(valor))
    except (TypeError, ValueError):
        return None


def _to_float(valor):
    if valor in (None, ""):
        return None
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def _agora_brasilia_str() -> str:
    return datetime.now(BRASILIA_TZ).strftime("%Y-%m-%d %H:%M:%S")


def _formatar_duracao(segundos: float) -> str:
    seg = max(0, int(round(segundos)))
    h, resto = divmod(seg, 3600)
    m, s = divmod(resto, 60)
    if h > 0:
        return f"{h}h {m:02d}m {s:02d}s"
    return f"{m}m {s:02d}s"


def _para_snake_case(chave: str) -> str:
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", str(chave))
    s = re.sub(r"[^a-zA-Z0-9]+", "_", s).strip("_").lower()
    return s or "metrica_desconhecida"


def _definir_se_valido(destino: dict, coluna: str, valor):
    if valor is not None or coluna not in destino:
        destino[coluna] = valor


def url_escudo_clube(id_clube: int | None) -> str | None:
    if id_clube is None:
        return None
    return f"https://img.sofascore.com/api/v1/team/{id_clube}/image"


def url_foto_jogador(id_jogador: int | None) -> str | None:
    if id_jogador is None:
        return None
    return f"https://img.sofascore.com/api/v1/player/{id_jogador}/image"


def carregar_campeonatos(caminho: Path, filtro_torneios: set[int] | None = None) -> list[dict]:
    if not caminho.is_file():
        raise FileNotFoundError(f"Arquivo campeonatos.json não encontrado: {caminho}")
    with open(caminho, "r", encoding="utf-8-sig") as f:
        dados = json.load(f)
    if not isinstance(dados, dict):
        raise ValueError(f"Formato inválido em {caminho}: esperado objeto JSON na raiz.")

    tarefas = []
    for chave_torneio, bloco in dados.items():
        id_torneio = _to_int(chave_torneio)
        if id_torneio is None or not isinstance(bloco, dict):
            logger.warning("Entrada ignorada em campeonatos.json: %r", chave_torneio)
            continue
        if filtro_torneios and id_torneio not in filtro_torneios:
            continue

        nome_campeonato = str(bloco.get("campeonato") or "").strip()
        pais_campeonato = str(bloco.get("pais") or "").strip()
        divisao_raw = bloco.get("divisao")
        divisao_campeonato = _to_int(divisao_raw)
        if divisao_campeonato is None:
            logger.warning(
                "Campeonato %s (%d) sem 'divisao' válida no campeonatos.json (valor=%r); será gravado como None.",
                nome_campeonato, id_torneio, divisao_raw,
            )
        link_base = str(bloco.get("link_base") or "").strip()

        temporadas_encontradas = 0
        for chave_campo, valor_campo in bloco.items():
            if str(chave_campo).strip().isdigit():
                id_temporada = int(str(chave_campo).strip())
                nome_temporada = str(valor_campo).strip()
                tarefas.append({
                    "id_campeonato": id_torneio,
                    "campeonato": nome_campeonato,
                    "pais": pais_campeonato,
                    "divisao": divisao_campeonato,
                    "link_base": link_base,
                    "id_temporada": id_temporada,
                    "temporada": nome_temporada,
                })
                temporadas_encontradas += 1

        if temporadas_encontradas == 0:
            logger.warning("Campeonato %s (%d) sem nenhuma temporada cadastrada.", nome_campeonato, id_torneio)

    logger.info(
        "campeonatos.json carregado: %d temporada(s) em %d campeonato(s).",
        len(tarefas),
        len({t["id_campeonato"] for t in tarefas}),
    )
    return tarefas


def carregar_mapa_clubes(caminho: Path) -> dict[str, str]:
    if not caminho or not caminho.is_file():
        logger.error("Arquivo clubes.json NÃO encontrado em: %s", caminho)
        return {}
    try:
        with open(caminho, "r", encoding="utf-8-sig") as f:
            dados = json.load(f)
    except Exception as e:
        logger.error("Erro ao ler %s: %s", caminho, e)
        return {}

    mapa: dict[str, str] = {}

    def achar(item: dict, chaves: tuple[str, ...]):
        for c in chaves:
            if c in item and item[c] not in (None, ""):
                return item[c]
        return None

    if isinstance(dados, dict):
        for chave, valor in dados.items():
            if isinstance(valor, dict):
                nome = achar(valor, CHAVES_NOME_CLUBE)
                id_clube = achar(valor, CHAVES_ID_CLUBE) or chave
                if nome:
                    mapa[str(id_clube).strip()] = str(nome)
            elif isinstance(valor, (str, int)):
                chave_s, valor_s = str(chave).strip(), str(valor).strip()
                if chave_s.isdecimal() and not valor_s.isdecimal():
                    mapa[chave_s] = str(valor)
                elif valor_s.isdecimal() and not chave_s.isdecimal():
                    mapa[valor_s] = str(chave)
    elif isinstance(dados, list):
        for item in dados:
            if not isinstance(item, dict):
                continue
            id_clube = achar(item, CHAVES_ID_CLUBE)
            nome = achar(item, CHAVES_NOME_CLUBE)
            if id_clube is not None and nome:
                mapa[str(id_clube).strip()] = str(nome)

    logger.info("Padronização de clubes: %d IDs carregados de %s", len(mapa), caminho)
    return mapa


def resolver_nome_clube(
    clube_api: dict, clubes_map: dict[str, str], clubes_faltantes: set[str] | None = None
) -> str | None:
    id_clube = clube_api.get("id")
    nome_api = clube_api.get("name")
    if id_clube is not None:
        chave = str(id_clube).strip()
        if chave in clubes_map:
            return clubes_map[chave]
        if clubes_faltantes is not None:
            clubes_faltantes.add(f"{chave} ({nome_api or 'sem nome'})")
    return nome_api


def traduzir_pais_pt(
    nome_en: str | None, contexto: str = "pais", nao_mapeados: set[str] | None = None
) -> str | None:
    if not nome_en:
        return None
    limpo = str(nome_en).strip()
    if limpo in MAPA_PAISES_PT:
        return MAPA_PAISES_PT[limpo]
    if nao_mapeados is not None:
        nao_mapeados.add(f"{contexto}:{limpo}")
    return limpo


def _data_utc(ts):
    """Converte timestamp Unix em data UTC, inclusive negativo (antes de 1970).

    No Windows, datetime.fromtimestamp falha com [Errno 22] para valores negativos.
    """
    return (datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=int(ts))).date()


def _calcular_idade(nasc_ts, jogo_ts):
    if not nasc_ts or not jogo_ts:
        return None
    try:
        nasc = _data_utc(nasc_ts)
        jogo = _data_utc(jogo_ts)
        return round((jogo - nasc).days / 365.25, 2)
    except Exception:
        return None


def partida_finalizada(evento: dict) -> bool:
    """Aceita jogos finalizados em campo (Ended, AET, AP) e exclui W.O./tribunal."""
    ev = evento.get("event", evento) or {}
    status = ev.get("status") or {}
    tipo = (status.get("type") or "").strip().lower()
    desc = (status.get("description") or "").strip().lower()
    if any(termo in desc for termo in TERMOS_STATUS_EXCLUIDOS):
        return False
    return tipo == "finished" or desc in ("ended", "aet", "ap", "after extra time", "after penalties")


def partida_wo_ou_administrativa(
    meta: dict, jogadores: list[dict], finalizacoes: list[dict]
) -> bool:
    """Detecta placar administrativo/W.O. (sem parciais de 1T/2T, sem jogadores e sem chutes)."""
    sem_parciais = (
        meta.get("gols_mandante_1t") is None
        and meta.get("gols_mandante_2t") is None
        and meta.get("gols_visitante_1t") is None
        and meta.get("gols_visitante_2t") is None
    )
    return sem_parciais and (not jogadores) and (not finalizacoes)


def verificar_consistencia_gols(
    meta: dict, jogadores: list[dict], finalizacoes: list[dict]
) -> bool:
    """Revisor 1: valida separadamente gols do jogo (normal + prorrogação) e disputa de pênaltis."""
    gols_placar_jogo = (meta.get("gols_mandante") or 0) + (meta.get("gols_visitante") or 0)
    gols_contra = sum(_to_int(j.get("gols_contra")) or 0 for j in jogadores)
    gols_jogadores = sum(_to_int(j.get("gols")) or 0 for j in jogadores) + gols_contra

    chutes_jogo = [f for f in finalizacoes if f.get("situacao") != "Disputa de pênaltis"]
    chutes_disputa = [f for f in finalizacoes if f.get("situacao") == "Disputa de pênaltis"]

    gols_shotmap_jogo = sum(1 for f in chutes_jogo if f.get("desfecho") == "Gol")
    jogo_ok = (gols_placar_jogo == gols_jogadores) and (
        not chutes_jogo or (gols_shotmap_jogo == gols_placar_jogo)
    )

    pen_placar = (meta.get("gols_mandante_penaltis") or 0) + (meta.get("gols_visitante_penaltis") or 0)
    if pen_placar > 0 or chutes_disputa:
        pen_jogadores = sum(_to_int(j.get("penaltis_disputa_convertidos")) or 0 for j in jogadores)
        pen_shotmap = sum(1 for f in chutes_disputa if f.get("desfecho") == "Gol")
        pen_ok = (pen_placar == pen_jogadores) and (
            not chutes_disputa or (pen_shotmap == pen_placar)
        )
        return jogo_ok and pen_ok

    return jogo_ok


def dividir_em_lotes(lista: list, tamanho: int):
    for i in range(0, len(lista), tamanho):
        yield lista[i:i + tamanho]


# =============================================================================
# MOTOR PARALELO IN-BROWSER (FETCH EM LOTES COM CONCORRÊNCIA ADAPTATIVA)
# =============================================================================

JS_FETCH_BATCH = """
var urls = arguments[0];
var concurrency = Math.max(1, arguments[1] || 8);
var staggerMs = Math.max(0, arguments[2] || 60);
var modoXrw = (arguments.length > 4) ? arguments[3] : 'aleatorio';
var done = arguments[arguments.length - 1];

var results = new Array(urls.length);
var nextIndex = 0;

function sleep(ms) {
    return new Promise(function(r) { setTimeout(r, ms); });
}

async function worker(workerId) {
    if (staggerMs > 0 && workerId > 0) {
        await sleep(workerId * staggerMs);
    }
    while (true) {
        var idx = nextIndex++;
        if (idx >= urls.length) break;
        var url = urls[idx];
        var headers = {'Accept': '*/*'};
        if (modoXrw !== 'nenhum') {
            headers['X-Requested-With'] = Math.floor(Math.random() * 16777215).toString(16).padStart(6, '0');
        }
        try {
            var r = await fetch(url, {
                method: 'GET',
                headers: headers,
                credentials: 'include',
                cache: 'no-store'
            });
            var text = await r.text();
            results[idx] = {url: url, status: r.status, body: text};
        } catch (e) {
            results[idx] = {url: url, status: 0, body: String(e)};
        }
        if (staggerMs > 0) {
            await sleep(staggerMs);
        }
    }
}

var poolSize = Math.min(concurrency, urls.length);
var workers = [];
for (var i = 0; i < poolSize; i++) {
    workers.push(worker(i));
}
Promise.all(workers).then(function() { done(results); });
"""


def _modo_navegador():
    modo = os.environ.get("SOFASCORE_MODO", "navegador").strip().lower()
    return "uc" if modo == "uc" else "navegador"


def _porta_debug():
    valor = os.environ.get("SOFASCORE_PORTA", "9222").strip()
    return int(valor) if valor.isdigit() else 9222


def _pasta_perfil():
    return Path(os.environ.get("SOFASCORE_PERFIL") or (Path.home() / "sofascore_perfil"))


def _headless_ativo():
    valor = os.environ.get("SOFASCORE_HEADLESS", "1").strip().lower()
    return valor not in ("0", "false", "no", "nao", "não")


def _achar_navegador():
    candidatos = []
    env = os.environ.get("BROWSER_PATH", "").strip().strip('"')
    if env:
        candidatos.append(env)
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    local = os.environ.get("LOCALAPPDATA", "")
    candidatos += [
        rf"{pf}\BraveSoftware\Brave-Browser\Application\brave.exe",
        rf"{pf86}\BraveSoftware\Brave-Browser\Application\brave.exe",
        rf"{local}\BraveSoftware\Brave-Browser\Application\brave.exe",
        rf"{pf}\Google\Chrome\Application\chrome.exe",
        rf"{pf86}\Google\Chrome\Application\chrome.exe",
        rf"{local}\Google\Chrome\Application\chrome.exe",
        rf"{pf86}\Microsoft\Edge\Application\msedge.exe",
        rf"{pf}\Microsoft\Edge\Application\msedge.exe",
        "/usr/bin/google-chrome",
        "/usr/bin/google-chrome-stable",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
    ]
    for bin_name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        encontrado = shutil.which(bin_name)
        if encontrado:
            candidatos.append(encontrado)
    for caminho in candidatos:
        if caminho and os.path.isfile(caminho):
            return caminho
    return None


def _versao_chromium(porta):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{porta}/json/version", timeout=2) as r:
            info = json.loads(r.read().decode("utf-8"))
        m = re.search(r"/(\d+\.\d+\.\d+\.\d+)", info.get("Browser", ""))
        return m.group(1) if m else "desconhecida"
    except Exception:
        return None


def _garantir_navegador_depuracao():
    porta = _porta_debug()
    versao = _versao_chromium(porta)
    if versao:
        logger.info("Navegador com depuração já aberto na porta %d (Chromium %s).", porta, versao)
        return None, versao

    caminho = _achar_navegador()
    if not caminho:
        raise RuntimeError(
            "Nenhum navegador encontrado. Defina BROWSER_PATH com o caminho do "
            "brave.exe / chrome.exe / msedge.exe."
        )
    perfil = _pasta_perfil()
    perfil.mkdir(parents=True, exist_ok=True)
    logger.info("Abrindo navegador: %s (perfil: %s)", caminho, perfil)
    cmd_nav = [
        caminho,
        f"--remote-debugging-port={porta}",
        f"--user-data-dir={perfil}",
        "--no-first-run",
        "--no-default-browser-check",
        "--window-size=1280,900",
    ]
    if os.name != "nt" or _headless_ativo():
        if os.name != "nt":
            cmd_nav.extend(["--headless=new", "--no-sandbox", "--disable-dev-shm-usage"])
    cmd_nav.append("https://www.sofascore.com/")
    proc = subprocess.Popen(cmd_nav)
    for _ in range(80):
        time.sleep(0.5)
        versao = _versao_chromium(porta)
        if versao:
            return proc, versao
    raise RuntimeError(f"O navegador não respondeu na porta {porta}.")


def criar_driver_anexado():
    proc, versao = _garantir_navegador_depuracao()
    opcoes = webdriver.ChromeOptions()
    opcoes.add_experimental_option("debuggerAddress", f"127.0.0.1:{_porta_debug()}")
    opcoes.page_load_strategy = "eager"
    driver = None
    try:
        from selenium.webdriver.chrome.service import Service
        from webdriver_manager.chrome import ChromeDriverManager
        if re.match(r"^\d+\.\d+\.\d+\.\d+$", versao or ""):
            service = Service(ChromeDriverManager(driver_version=versao).install())
        else:
            service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=opcoes)
    except Exception as e:
        logger.warning("webdriver_manager falhou (%s). Tentando Selenium Manager.", str(e).splitlines()[0])
    if driver is None:
        driver = webdriver.Chrome(options=opcoes)
    driver.set_page_load_timeout(45)
    driver.implicitly_wait(0)
    return driver, proc


def criar_driver_chrome():
    if uc is None:
        raise RuntimeError("undetected-chromedriver não está instalado. Use SOFASCORE_MODO=navegador.")
    headless = _headless_ativo()
    options = uc.ChromeOptions()
    options.page_load_strategy = "eager"
    if headless:
        options.add_argument("--headless=new")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--lang=pt-BR")

    kwargs = {"options": options, "headless": headless}
    versao = os.environ.get("CHROME_VERSION_MAIN", "").strip()
    if versao.isdigit():
        kwargs["version_main"] = int(versao)
    try:
        driver = uc.Chrome(**kwargs)
    except Exception:
        for cache_dir in (
            Path.home() / "AppData" / "Roaming" / "undetected_chromedriver",
            Path.home() / ".local" / "share" / "undetected_chromedriver",
        ):
            if cache_dir.is_dir():
                shutil.rmtree(cache_dir, ignore_errors=True)
        driver = uc.Chrome(**kwargs)
    driver.set_page_load_timeout(45)
    driver.implicitly_wait(0)
    return driver


def _erro_de_sessao(excecao):
    texto = str(excecao).lower()
    return any(termo in texto for termo in (
        "invalid session id", "session not created", "no such window",
        "target window already closed", "chrome not reachable", "disconnected",
        "web view not found", "not connected to devtools",
    ))


def abrir_pagina_com_tolerancia(driver, url, timeout_s=30, tentativas=2):
    for tentativa in range(1, tentativas + 1):
        try:
            driver.set_page_load_timeout(timeout_s)
            driver.get(url)
            return True
        except TimeoutException:
            try:
                driver.execute_script("window.stop();")
            except Exception:
                pass
            if "sofascore.com" in (driver.current_url or "").lower():
                return True
        except WebDriverException as e:
            if _erro_de_sessao(e):
                break
        except Exception:
            pass
        if tentativa < tentativas:
            time.sleep(1.5)
    return False


def fechar_driver(driver):
    try:
        if driver:
            driver.quit()
    except Exception:
        pass


def _status_do_erro_json(dados):
    if isinstance(dados, dict) and isinstance(dados.get("error"), dict):
        return _to_int(dados["error"].get("code")) or 403
    return None


def _limpar_cookies_na_renovacao():
    """Por padrão NÃO apaga cookies (apagar zera a 'confiança' da sessão). SOFASCORE_LIMPAR_COOKIES=1 volta ao antigo."""
    valor = os.environ.get("SOFASCORE_LIMPAR_COOKIES", "0").strip().lower()
    return valor in ("1", "true", "sim", "yes")


class BloqueioSofascore(RuntimeError):
    """Bloqueio persistente (403/429 em tudo). Continuar só desperdiça tempo e piora o bloqueio."""


MENSAGEM_BLOQUEIO = (
    "O Sofascore está recusando TODAS as requisições (HTTP 403/429). Isso não é falta de pausa entre "
    "requisições: o bloqueio já acontece na primeira chamada.\n"
    "  Como diagnosticar (1 minuto):\n"
    "   1) Na janela do Brave aberta pelo script, cole na barra de endereço:\n"
    "      {url}\n"
    "      - Se aparecer erro/403 ali também  -> bloqueio do seu IP/rede. Espere algumas horas "
    "(geralmente some sozinho) ou teste outra rede (ex.: 4G do celular).\n"
    "      - Se aparecer o JSON normalmente  -> o problema é a forma como o script chama a API. "
    "Abra o DevTools (F12) > Network no site, veja os headers que o próprio site envia e "
    "rode de novo com SOFASCORE_XRW=nenhum.\n"
    "   2) Se o site pedir alguma verificação, resolva manualmente na janela e rode de novo."
)


class ClienteSofascoreTurbo:
    HOME_URL = "https://www.sofascore.com/"
    ORIGEM = "https://www.sofascore.com"

    def __init__(
        self,
        concorrencia: int = 8,
        stagger_ms: int = 60,
        rotacao_preventiva: int = 0,
        limite_bloqueios: int = 3,
    ):
        self.modo = _modo_navegador()
        self.stagger_ms_inicial = max(0, stagger_ms)
        self.limite_bloqueios = max(1, limite_bloqueios)
        self.bloqueios_consecutivos = 0
        self.modo_xrw = "nenhum" if os.environ.get("SOFASCORE_XRW", "").strip().lower() == "nenhum" else "aleatorio"
        self.driver = None
        self.proc = None
        self.concorrencia_inicial = max(1, concorrencia)
        self.concorrencia_atual = self.concorrencia_inicial
        self.stagger_ms_atual = max(0, stagger_ms)
        self.rotacao_preventiva = max(0, rotacao_preventiva)
        self._req_desde_rotacao = 0
        self.total_requests = 0
        self.total_rotacoes = 0
        self.total_throttles = 0
        self.total_urls_falhas = 0
        self._iniciar_navegador()

    def _iniciar_navegador(self):
        if self.modo == "navegador":
            self.driver, proc = criar_driver_anexado()
            if proc is not None:
                self.proc = proc
        else:
            self.driver = criar_driver_chrome()
        abrir_pagina_com_tolerancia(self.driver, self.HOME_URL)
        time.sleep(random.uniform(1.5, 2.5))

    def _garantir_origem(self):
        try:
            atual = self.driver.current_url or ""
        except Exception:
            atual = ""
        if not atual.startswith(self.ORIGEM):
            abrir_pagina_com_tolerancia(self.driver, self.HOME_URL)
            time.sleep(1.0)

    def renovar_sessao(self, motivo: str = ""):
        limpar = _limpar_cookies_na_renovacao()
        logger.info(
            "Renovando sessão do navegador (%s)%s...",
            motivo or "reativa", " com limpeza de cookies" if limpar else "",
        )
        if limpar:
            for cmd, params in (
                ("Network.clearBrowserCookies", {}),
                ("Network.clearBrowserCache", {}),
                ("Storage.clearDataForOrigin", {"origin": self.ORIGEM, "storageTypes": "all"}),
            ):
                try:
                    self.driver.execute_cdp_cmd(cmd, params)
                except Exception:
                    pass
        time.sleep(random.uniform(1.0, 2.0))
        abrir_pagina_com_tolerancia(self.driver, self.HOME_URL)
        time.sleep(random.uniform(2.5, 4.0))
        self._req_desde_rotacao = 0
        self.total_rotacoes += 1

    MAX_URLS_POR_CHAMADA = 60

    def _executar_chunk(self, chunk: list[str]) -> list[dict]:
        """Executa o fetch em lote; se o navegador cair, divide ao meio até isolar a URL culpada."""
        try:
            self._garantir_origem()
            self.driver.set_script_timeout(120)
            self.total_requests += len(chunk)
            self._req_desde_rotacao += len(chunk)
            res = self.driver.execute_async_script(
                JS_FETCH_BATCH, chunk, self.concorrencia_atual, self.stagger_ms_atual, self.modo_xrw,
            )
            if isinstance(res, list):
                return res
            return [{"url": u, "status": 0, "body": "resposta inválida do lote JS"} for u in chunk]
        except Exception as e:
            if not _erro_de_sessao(e):
                raise
            logger.warning("Navegador caiu em chamada com %d URL(s); reiniciando e isolando.", len(chunk))
            fechar_driver(self.driver)
            self._iniciar_navegador()
            if len(chunk) == 1:
                logger.warning("  URL que derruba o navegador (descartada): %s", chunk[0])
                return [{"url": chunk[0], "status": -1, "body": "navegador caiu nesta URL"}]
            meio = len(chunk) // 2
            return self._executar_chunk(chunk[:meio]) + self._executar_chunk(chunk[meio:])

    # Pausas longas (minutos) quando o Sofascore bloqueia tudo; esgotadas, a coleta é abortada.
    ESPERAS_BLOQUEIO_MIN = (5, 15, 30, 60)

    def fetch_json_batch(
        self, urls: list[str], tentativas: int = 4
    ) -> tuple[dict[str, dict], set[str], dict[str, str]]:
        for espera_min in (*self.ESPERAS_BLOQUEIO_MIN, None):
            try:
                sucessos, erros_404, falhas = self._fetch_json_batch(urls, tentativas)
                bloqueio_total = bool(falhas) and not sucessos and not erros_404 and all(
                    "403" in erro or "429" in erro for erro in falhas.values()
                )
                if not bloqueio_total:
                    self.total_urls_falhas += len(falhas)
                    return sucessos, erros_404, falhas
                url, erro = next(iter(falhas.items()))
                excecao = BloqueioSofascore(f"{erro}. " + MENSAGEM_BLOQUEIO.format(url=url))
            except BloqueioSofascore as e:
                excecao = e
            if espera_min is None:
                raise excecao
            logger.warning(
                "Sofascore bloqueando as requisições. Pausando %d min antes de tentar de novo (Ctrl+C para parar).",
                espera_min,
            )
            time.sleep(espera_min * 60)
            self.renovar_sessao("após pausa longa")
            self.bloqueios_consecutivos = 0

    def _fetch_json_batch(
        self, urls: list[str], tentativas: int
    ) -> tuple[dict[str, dict], set[str], dict[str, str]]:
        urls_unicas = list(dict.fromkeys(urls))
        if not urls_unicas:
            return {}, set(), {}

        sucessos: dict[str, dict] = {}
        erros_404: set[str] = set()
        ultimo_erro: dict[str, str] = {}
        pendentes = list(urls_unicas)
        falhas_definitivas: dict[str, str] = {}

        for tentativa in range(1, tentativas + 1):
            if not pendentes:
                break

            if self.rotacao_preventiva > 0 and self._req_desde_rotacao >= self.rotacao_preventiva:
                self.renovar_sessao(f"preventiva ({self._req_desde_rotacao} req)")

            try:
                resultados = []
                for i in range(0, len(pendentes), self.MAX_URLS_POR_CHAMADA):
                    resultados.extend(self._executar_chunk(pendentes[i:i + self.MAX_URLS_POR_CHAMADA]))
            except Exception as e:
                msg = str(e).splitlines()[0]
                logger.warning("Erro ao executar lote (tentativa %d/%d): %s", tentativa, tentativas, msg)
                if _erro_de_sessao(e):
                    fechar_driver(self.driver)
                    self._iniciar_navegador()
                else:
                    time.sleep(2.0 * tentativa)
                for u in pendentes:
                    ultimo_erro[u] = msg
                continue

            if not isinstance(resultados, list):
                for u in pendentes:
                    ultimo_erro[u] = "resposta inválida do lote JS"
                time.sleep(2.0 * tentativa)
                continue

            proximos = []
            teve_bloqueio = False
            qtd_bloqueadas = 0
            qtd_403 = 0
            qtd_429 = 0

            for item in resultados:
                if not isinstance(item, dict):
                    continue
                url = item.get("url")
                status = int(item.get("status") or 0)
                corpo = item.get("body") or ""

                if status == 200:
                    try:
                        dados = json.loads(corpo)
                    except ValueError:
                        ultimo_erro[url] = "resposta não é JSON"
                        proximos.append(url)
                        continue
                    cod_json = _status_do_erro_json(dados)
                    if cod_json == 404:
                        erros_404.add(url)
                    elif cod_json:
                        ultimo_erro[url] = f"HTTP {cod_json} (JSON)"
                        if cod_json in (403, 429):
                            teve_bloqueio = True
                            qtd_bloqueadas += 1
                            qtd_403 += cod_json == 403
                            qtd_429 += cod_json == 429
                        proximos.append(url)
                    else:
                        sucessos[url] = dados
                        ultimo_erro.pop(url, None)
                elif status == 404:
                    erros_404.add(url)
                    ultimo_erro.pop(url, None)
                elif status == -1:
                    falhas_definitivas[url] = corpo
                else:
                    ultimo_erro[url] = f"HTTP {status}"
                    if status in (403, 429):
                        teve_bloqueio = True
                        qtd_bloqueadas += 1
                        qtd_403 += status == 403
                        qtd_429 += status == 429
                    proximos.append(url)

            # Disjuntor: se 100% das respostas desta tentativa foram 403/429, conta como bloqueio total.
            qtd_respostas = sum(1 for it in resultados if isinstance(it, dict))
            if qtd_respostas > 0 and qtd_bloqueadas == qtd_respostas:
                self.bloqueios_consecutivos += 1
            else:
                self.bloqueios_consecutivos = 0
                # Recuperação gradual do ritmo após um lote limpo
                if not teve_bloqueio:
                    self.concorrencia_atual = min(self.concorrencia_inicial, self.concorrencia_atual + 1)
                    self.stagger_ms_atual = max(self.stagger_ms_inicial, self.stagger_ms_atual - 50)

            if self.bloqueios_consecutivos >= self.limite_bloqueios:
                exemplo = next(iter(pendentes), "")
                raise BloqueioSofascore(
                    f"{self.bloqueios_consecutivos} tentativas seguidas com 100% de bloqueio. "
                    + MENSAGEM_BLOQUEIO.format(url=exemplo)
                )

            pendentes = proximos
            if not pendentes or tentativa == tentativas:
                break

            if teve_bloqueio:
                self.total_throttles += 1
                self.concorrencia_atual = max(2, self.concorrencia_atual - 1)
                self.stagger_ms_atual = min(600, self.stagger_ms_atual + 100)
                espera = (10.0 * tentativa) * random.uniform(0.85, 1.2)
                logger.warning(
                    "Bloqueio em %d URL(s) (403=%d, 429=%d) | seguidos com 100%% bloqueado: %d/%d. "
                    "Ajustando ritmo para concorrência=%d, pausa=%dms e aguardando %.0fs...",
                    len(pendentes), qtd_403, qtd_429, self.bloqueios_consecutivos, self.limite_bloqueios,
                    self.concorrencia_atual, self.stagger_ms_atual, espera,
                )
                time.sleep(espera)
                self.renovar_sessao("HTTP 403/429 no lote")
            else:
                time.sleep(1.5 * tentativa)

        falhas = {u: ultimo_erro.get(u, "erro desconhecido") for u in pendentes}
        falhas.update(falhas_definitivas)
        return sucessos, erros_404, falhas

    def verificar_acesso(self, url_teste: str):
        """Teste rápido antes da coleta: falha em segundos em vez de queimar minutos por temporada."""
        logger.info("Teste de acesso à API: %s", url_teste)
        sucessos, erros_404, falhas = self.fetch_json_batch([url_teste], tentativas=2)
        if url_teste in sucessos or url_teste in erros_404:
            logger.info("Teste de acesso OK.")
            self.bloqueios_consecutivos = 0
            return
        erro = falhas.get(url_teste, "desconhecido")
        if "403" in erro or "429" in erro:
            raise BloqueioSofascore(f"Teste de acesso falhou ({erro}). " + MENSAGEM_BLOQUEIO.format(url=url_teste))
        logger.warning("Teste de acesso inconclusivo (%s). Seguindo com a coleta.", erro)

    def fetch_json(self, url: str) -> dict:
        sucessos, erros_404, falhas = self.fetch_json_batch([url])
        if url in sucessos:
            return sucessos[url]
        if url in erros_404:
            raise FileNotFoundError(f"HTTP 404 em {url}")
        raise RuntimeError(f"Falha ao buscar {url}: {falhas.get(url, 'desconhecido')}")

    def close(self):
        fechar_driver(self.driver)
        self.driver = None
        if self.proc is not None:
            try:
                self.proc.terminate()
            except Exception:
                pass
            self.proc = None


# =============================================================================
# DESCOBERTA COMPLETA DOS JOGOS FINALIZADOS (SEM TRAVA POR RODADA OU DATA)
# =============================================================================

def montar_url_rodada(id_torneio: int, id_temporada: int, info_rodada: dict) -> str:
    num = info_rodada.get("round")
    slug = (info_rodada.get("slug") or "").strip()
    prefixo = (info_rodada.get("prefix") or "").strip()
    base = f"{BASE_URL}/unique-tournament/{id_torneio}/season/{id_temporada}/events/round/{num}"
    if slug and prefixo:
        return f"{base}/slug/{slug}/prefix/{prefixo}"
    if slug:
        return f"{base}/slug/{slug}"
    return base


def _descobrir_via_paginacao_last(
    cliente: ClienteSofascoreTurbo, id_torneio: int, id_temporada: int
) -> list[int]:
    """Coleta todos os jogos finalizados via /events/last/{pagina} em lotes paralelos."""
    ids = []
    vistos = set()
    passo = 16
    for inicio in range(0, 80, passo):
        urls_lote = [
            f"{BASE_URL}/unique-tournament/{id_torneio}/season/{id_temporada}/events/last/{p}"
            for p in range(inicio, inicio + passo)
        ]
        sucessos, erros_404, _ = cliente.fetch_json_batch(urls_lote)
        chegou_ao_fim = False
        for url in urls_lote:
            if url in erros_404:
                chegou_ao_fim = True
                break
            resp = sucessos.get(url)
            if not resp:
                chegou_ao_fim = True
                break
            eventos = resp.get("events") or []
            if not eventos:
                chegou_ao_fim = True
                break
            for ev in eventos:
                id_j = _to_int(ev.get("id"))
                if id_j and id_j not in vistos and partida_finalizada(ev):
                    vistos.add(id_j)
                    ids.append(id_j)
            if not resp.get("hasNextPage"):
                chegou_ao_fim = True
                break
        if chegou_ao_fim:
            break
    return ids


def descobrir_jogos_temporada(
    cliente: ClienteSofascoreTurbo, tarefa: dict
) -> tuple[list[int], float]:
    t0 = time.monotonic()
    id_torneio = tarefa["id_campeonato"]
    id_temporada = tarefa["id_temporada"]

    url_rounds = f"{BASE_URL}/unique-tournament/{id_torneio}/season/{id_temporada}/rounds"
    try:
        resp_rounds = cliente.fetch_json(url_rounds)
        rodadas = resp_rounds.get("rounds") or []
    except FileNotFoundError:
        rodadas = []

    ids_finalizados = []
    vistos = set()

    if rodadas:
        urls_rodadas = [montar_url_rodada(id_torneio, id_temporada, r) for r in rodadas]
        sucessos, _, falhas = cliente.fetch_json_batch(urls_rodadas)
        if falhas:
            logger.warning(
                "  %s %s: %d rodada(s) falharam na descoberta.",
                tarefa["campeonato"], tarefa["temporada"], len(falhas),
            )
        for url_r in urls_rodadas:
            resp_ev = sucessos.get(url_r)
            if not resp_ev:
                continue
            for ev in resp_ev.get("events") or []:
                id_jogo = _to_int(ev.get("id"))
                if not id_jogo or id_jogo in vistos:
                    continue
                if not partida_finalizada(ev):
                    continue
                vistos.add(id_jogo)
                ids_finalizados.append(id_jogo)

    # Sempre complementa com /events/last/{pagina} (em ligas com fase regular + playoffs,
    # como MLS 2023-2026, o /rounds retorna só playoffs e omite ~500 jogos da temporada regular)
    ids_paginacao = _descobrir_via_paginacao_last(cliente, id_torneio, id_temporada)
    extras_pag = 0
    for id_jogo in ids_paginacao:
        if id_jogo not in vistos:
            vistos.add(id_jogo)
            ids_finalizados.append(id_jogo)
            extras_pag += 1

    if not rodadas:
        logger.info(
            "  %s %s: sem endpoint /rounds; descobertos %d jogo(s) via /events/last/.",
            tarefa["campeonato"], tarefa["temporada"], len(ids_finalizados),
        )
    elif extras_pag > 0:
        logger.info(
            "  %s %s: /events/last/ adicionou +%d jogo(s) ausentes no /rounds (total=%d).",
            tarefa["campeonato"], tarefa["temporada"], extras_pag, len(ids_finalizados),
        )

    return ids_finalizados, round(time.monotonic() - t0, 2)


# =============================================================================
# TEMPORADAS ENCERRADAS (não precisam ser redescobertas a cada execução)
# =============================================================================

ARQUIVO_TEMPORADAS_ENCERRADAS = Path(__file__).with_name("temporadas_encerradas.json")


def chave_temporada(tarefa: dict) -> str:
    return f"{tarefa['id_campeonato']}:{tarefa['id_temporada']}"


def temporada_antiga(tarefa: dict, tarefas: list[dict]) -> bool:
    """True se terminou antes do ano atual e há temporada mais nova do mesmo torneio."""
    def ano_final(t):
        anos = re.findall(r"\d{4}", str(t["temporada"]))
        return int(anos[-1]) if anos else 9999

    ano = ano_final(tarefa)
    return ano < datetime.now().year and any(
        t["id_campeonato"] == tarefa["id_campeonato"] and ano_final(t) > ano for t in tarefas
    )


def carregar_temporadas_encerradas() -> set[str]:
    try:
        return set(json.loads(ARQUIVO_TEMPORADAS_ENCERRADAS.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return set()


def salvar_temporadas_encerradas(chaves: set[str]):
    ARQUIVO_TEMPORADAS_ENCERRADAS.write_text(json.dumps(sorted(chaves), indent=1), encoding="utf-8")


# =============================================================================
# EXTRATORES E TRANSFORMADORES (DIMENSÕES CLUBES/JOGADORES + FATOS)
# =============================================================================

def _resolver_placar_jogo(score_obj: dict) -> tuple[int | None, int | None, int | None]:
    cur = _to_int(score_obj.get("current"))
    disp = _to_int(score_obj.get("display"))
    prorr = _to_int(score_obj.get("overtime"))
    pen = _to_int(score_obj.get("penalties"))

    if disp is not None:
        gols_jogo = disp
    elif cur is not None and pen is not None:
        gols_jogo = max(0, cur - pen)
    else:
        gols_jogo = cur

    return gols_jogo, prorr, pen


def extrair_metadados_partida_e_clubes(
    resposta_event: dict,
    resposta_lineups: dict | None,
    tarefa: dict,
    clubes_map: dict[str, str],
    clubes_faltantes: set[str],
    nao_mapeados: set[str],
    cadastrado_em: str,
) -> tuple[dict, list[dict]]:
    ev = resposta_event.get("event", resposta_event) or {}
    ts = ev.get("startTimestamp")
    dt_br = datetime.fromtimestamp(int(ts), tz=BRASILIA_TZ) if ts else None

    rodada_info = ev.get("roundInfo") or {}
    estadio = ev.get("venue") or {}
    arbitro = ev.get("referee") or {}
    casa = ev.get("homeTeam") or {}
    fora = ev.get("awayTeam") or {}
    placar_casa = ev.get("homeScore") or {}
    placar_fora = ev.get("awayScore") or {}

    gols_casa, prorr_casa, pen_casa = _resolver_placar_jogo(placar_casa)
    gols_fora, prorr_fora, pen_fora = _resolver_placar_jogo(placar_fora)

    formacao_casa = ((resposta_lineups or {}).get("home") or {}).get("formation")
    formacao_fora = ((resposta_lineups or {}).get("away") or {}).get("formation")

    rodada_num = rodada_info.get("round")
    fase = (
        rodada_info.get("name")
        or (f"Rodada {rodada_num}" if rodada_num is not None else "")
    )

    id_mandante = _to_int(casa.get("id"))
    id_visitante = _to_int(fora.get("id"))
    nome_mandante = resolver_nome_clube(casa, clubes_map, clubes_faltantes)
    nome_visitante = resolver_nome_clube(fora, clubes_map, clubes_faltantes)

    pais_casa_en = (casa.get("country") or {}).get("name")
    pais_fora_en = (fora.get("country") or {}).get("name")

    dim_clubes = []
    for cid, nome_c, pais_en in (
        (id_mandante, nome_mandante, pais_casa_en),
        (id_visitante, nome_visitante, pais_fora_en),
    ):
        if cid is None:
            continue
        dim_clubes.append({
            "id_clube": cid,
            "clube": nome_c,
            "pais": traduzir_pais_pt(pais_en, "pais_clube", nao_mapeados),
            "url_escudo": url_escudo_clube(cid),
            "cadastrado_em": cadastrado_em,
        })

    meta = {
        "id_jogo": _to_int(ev.get("id")),
        "data_partida": dt_br.strftime("%Y-%m-%d") if dt_br else None,
        "hora_brasilia": dt_br.strftime("%H:%M") if dt_br else None,
        "timestamp_inicio": _to_int(ts),
        "id_campeonato": tarefa["id_campeonato"],
        "campeonato": tarefa["campeonato"],
        "pais": tarefa["pais"],
        "divisao": tarefa["divisao"],
        "id_temporada": tarefa["id_temporada"],
        "temporada": tarefa["temporada"],
        "fase_rodada": fase,
        "id_mandante": id_mandante,
        "mandante": nome_mandante,
        "formacao_mandante": formacao_casa,
        "gols_mandante": gols_casa,
        "gols_mandante_1t": _to_int(placar_casa.get("period1")),
        "gols_mandante_2t": _to_int(placar_casa.get("period2")),
        "gols_mandante_prorrogacao": prorr_casa,
        "gols_mandante_penaltis": pen_casa,
        "id_visitante": id_visitante,
        "visitante": nome_visitante,
        "formacao_visitante": formacao_fora,
        "gols_visitante": gols_fora,
        "gols_visitante_1t": _to_int(placar_fora.get("period1")),
        "gols_visitante_2t": _to_int(placar_fora.get("period2")),
        "gols_visitante_prorrogacao": prorr_fora,
        "gols_visitante_penaltis": pen_fora,
        "estadio": (estadio.get("stadium") or {}).get("name") or estadio.get("name"),
        "arbitro": arbitro.get("name"),
        "cadastrado_em": cadastrado_em,
    }
    return meta, dim_clubes


def extrair_tecnicos(resposta_managers: dict | None, meta: dict) -> list[dict]:
    if not resposta_managers:
        return []
    linhas = []
    pares = (
        ("Casa", meta["id_mandante"], meta["mandante"], resposta_managers.get("homeManager")),
        ("Fora", meta["id_visitante"], meta["visitante"], resposta_managers.get("awayManager")),
    )
    for mando, id_clube, clube, tec in pares:
        if not isinstance(tec, dict):
            continue
        linhas.append({
            "id_jogo": meta["id_jogo"],
            "data_partida": meta["data_partida"],
            "campeonato": meta["campeonato"],
            "temporada": meta["temporada"],
            "mando": mando,
            "id_clube": id_clube,
            "clube": clube,
            "id_tecnico": _to_int(tec.get("id")),
            "nome_tecnico": tec.get("name"),
            "cadastrado_em": meta["cadastrado_em"],
        })
    return linhas


def _calcular_rating_medio_clube(jogadores: list[dict], mando: str) -> float | None:
    notas = [
        float(j["rating"])
        for j in jogadores
        if j.get("mando") == mando and j.get("rating") is not None
    ]
    if not notas:
        return None
    return round(sum(notas) / len(notas), 2)


def extrair_estatisticas_coletivas(
    resposta_stats: dict | None, meta: dict, jogadores: list[dict] | None = None
) -> tuple[list[dict], set[str]]:
    if not resposta_stats:
        return [], set()

    linhas = []
    nao_mapeadas = set()

    for bloco in resposta_stats.get("statistics", []) or []:
        periodo_api = bloco.get("period") or ""
        periodo_pt = MAPA_PERIODOS.get(periodo_api, periodo_api)

        linha_casa = {
            "id_jogo": meta["id_jogo"],
            "data_partida": meta["data_partida"],
            "campeonato": meta["campeonato"],
            "temporada": meta["temporada"],
            "mando": "Casa",
            "id_clube": meta["id_mandante"],
            "clube": meta["mandante"],
            "periodo": periodo_pt,
        }
        linha_fora = {
            "id_jogo": meta["id_jogo"],
            "data_partida": meta["data_partida"],
            "campeonato": meta["campeonato"],
            "temporada": meta["temporada"],
            "mando": "Fora",
            "id_clube": meta["id_visitante"],
            "clube": meta["visitante"],
            "periodo": periodo_pt,
        }

        chaves_vistas = set()

        for grupo in bloco.get("groups", []) or []:
            for item in grupo.get("statisticsItems", []) or []:
                chave = item.get("key") or item.get("name") or ""
                if chave in chaves_vistas:
                    continue
                chaves_vistas.add(chave)

                if chave in MAPA_STATS_COLETIVAS:
                    col_valor, col_total = MAPA_STATS_COLETIVAS[chave]
                else:
                    nao_mapeadas.add(f"coletiva:{chave}")
                    col_valor = _para_snake_case(chave)
                    col_total = f"total_{col_valor}" if item.get("homeTotal") is not None else None

                val_casa = _to_float(item.get("homeValue"))
                val_fora = _to_float(item.get("awayValue"))
                tot_casa = _to_float(item.get("homeTotal"))
                tot_fora = _to_float(item.get("awayTotal"))

                _definir_se_valido(linha_casa, col_valor, val_casa)
                _definir_se_valido(linha_fora, col_valor, val_fora)

                if col_total:
                    _definir_se_valido(linha_casa, col_total, tot_casa)
                    _definir_se_valido(linha_fora, col_total, tot_fora)

                if chave == "wonTacklePercent":
                    _definir_se_valido(
                        linha_casa,
                        "desarmes_ganhos_pct",
                        round((val_casa / tot_casa) * 100, 1)
                        if val_casa is not None and tot_casa and tot_casa > 0
                        else None,
                    )
                    _definir_se_valido(
                        linha_fora,
                        "desarmes_ganhos_pct",
                        round((val_fora / tot_fora) * 100, 1)
                        if val_fora is not None and tot_fora and tot_fora > 0
                        else None,
                    )

        if periodo_pt == "Completo" and jogadores:
            if linha_casa.get("rating") is None:
                linha_casa["rating"] = _calcular_rating_medio_clube(jogadores, "Casa")
            if linha_fora.get("rating") is None:
                linha_fora["rating"] = _calcular_rating_medio_clube(jogadores, "Fora")

        linha_casa["cadastrado_em"] = meta["cadastrado_em"]
        linha_fora["cadastrado_em"] = meta["cadastrado_em"]

        linhas.append(linha_casa)
        linhas.append(linha_fora)

    linhas.sort(key=lambda r: (ORDEM_PERIODOS.get(r["periodo"], 99), 0 if r["mando"] == "Casa" else 1))
    return linhas, nao_mapeadas


def extrair_jogadores_lineups(
    resposta_lineups: dict | None, meta: dict
) -> tuple[list[dict], list[dict], set[str]]:
    """Retorna (estatisticas_jogadores_partida, dim_jogadores_unicos, nao_mapeadas)."""
    if not resposta_lineups:
        return [], [], set()

    linhas_stats = []
    dim_jogadores = []
    nao_mapeadas = set()

    lados = (
        ("Casa", "home", meta["id_mandante"], meta["mandante"]),
        ("Fora", "away", meta["id_visitante"], meta["visitante"]),
    )

    for mando, lado_api, id_clube, clube in lados:
        dados_lado = resposta_lineups.get(lado_api) or {}
        for entrada in dados_lado.get("players", []) or []:
            stats = entrada.get("statistics") or {}
            minutos = _to_int(stats.get("minutesPlayed")) or 0
            if minutos <= 0:
                continue

            jogador = entrada.get("player") or {}
            id_jogador = _to_int(jogador.get("id"))
            nome_jogador = jogador.get("name")
            pos_codigo = entrada.get("position") or jogador.get("position") or ""
            pos_pt = MAPA_POSICOES.get(pos_codigo, pos_codigo)

            nasc_ts = jogador.get("dateOfBirthTimestamp")
            data_nasc = _data_utc(nasc_ts).isoformat() if nasc_ts else None
            idade_jogo = _calcular_idade(nasc_ts, meta.get("timestamp_inicio"))

            mercado = jogador.get("proposedMarketValueRaw") or {}
            valor_mercado = _to_int(mercado.get("value")) or _to_int(jogador.get("proposedMarketValue"))
            moeda_mercado = mercado.get("currency") or jogador.get("marketValueCurrency")
            nac_en = (jogador.get("country") or {}).get("name")
            nacionalidade_pt = traduzir_pais_pt(nac_en, "nacionalidade", nao_mapeadas)

            if id_jogador is not None:
                dim_jogadores.append({
                    "id_jogador": id_jogador,
                    "nome_jogador": nome_jogador,
                    "nacionalidade": nacionalidade_pt,
                    "data_nascimento": data_nasc,
                    "url_foto": url_foto_jogador(id_jogador),
                    "cadastrado_em": meta["cadastrado_em"],
                })

            linha = {
                "id_jogo": meta["id_jogo"],
                "data_partida": meta["data_partida"],
                "campeonato": meta["campeonato"],
                "temporada": meta["temporada"],
                "mando": mando,
                "id_clube": id_clube,
                "clube": clube,
                "id_jogador": id_jogador,
                "nome_jogador": nome_jogador,
                "camisa": _to_int(entrada.get("shirtNumber") or jogador.get("jerseyNumber")),
                "posicao": pos_pt,
                "titular": "Não" if entrada.get("substitute") else "Sim",
                "capitao": "Sim" if entrada.get("captain") else "Não",
                "altura_cm": _to_int(jogador.get("height")),
                "data_nascimento": data_nasc,
                "idade_na_partida": idade_jogo,
                "nacionalidade": nacionalidade_pt,
                "valor_mercado_estimado": valor_mercado,
                "moeda_mercado": moeda_mercado,
            }

            for chave, valor in stats.items():
                if chave in ("ratingVersions", "statisticsType"):
                    continue
                if isinstance(valor, (dict, list)) or valor is None:
                    continue
                if chave in MAPA_STATS_INDIVIDUAIS:
                    col_db = MAPA_STATS_INDIVIDUAIS[chave]
                else:
                    nao_mapeadas.add(f"individual:{chave}")
                    col_db = _para_snake_case(chave)
                _definir_se_valido(linha, col_db, valor)

            linha["cadastrado_em"] = meta["cadastrado_em"]
            linhas_stats.append(linha)

    return linhas_stats, dim_jogadores, nao_mapeadas


def extrair_finalizacoes(resposta_shotmap: dict | None, meta: dict) -> list[dict]:
    if not isinstance(resposta_shotmap, dict):
        return []

    chutes = resposta_shotmap.get("shotmap") or resposta_shotmap.get("shots") or []
    linhas = []
    for chute in chutes:
        if not isinstance(chute, dict):
            continue
        jogador = chute.get("player") or {}
        eh_casa = bool(chute.get("isHome"))
        coord_jog = chute.get("playerCoordinates") or {}
        coord_gol = chute.get("goalMouthCoordinates") or {}
        desenho = chute.get("draw") or {}
        inicio = desenho.get("start") or {}
        fim = desenho.get("end") or {}

        desfecho_api = chute.get("shotType") or ""
        tipo_gol_api = chute.get("goalType")
        situacao_api = chute.get("situation") or ""
        parte_api = chute.get("bodyPart") or ""
        regiao_api = chute.get("goalMouthLocation") or ""

        linhas.append({
            "id_jogo": meta["id_jogo"],
            "id_finalizacao": _to_int(chute.get("id")),
            "data_partida": meta["data_partida"],
            "campeonato": meta["campeonato"],
            "temporada": meta["temporada"],
            "mando": "Casa" if eh_casa else "Fora",
            "id_clube": meta["id_mandante"] if eh_casa else meta["id_visitante"],
            "clube": meta["mandante"] if eh_casa else meta["visitante"],
            "id_jogador": _to_int(jogador.get("id")),
            "nome_jogador": jogador.get("name"),
            "minuto": _to_int(chute.get("time")),
            "acrescimo": _to_int(chute.get("addedTime")),
            "segundos_jogo": _to_int(chute.get("timeSeconds")),
            "desfecho": MAPA_DESFECHO_CHUTE.get(desfecho_api, desfecho_api),
            "tipo_gol": MAPA_TIPO_GOL.get(tipo_gol_api, tipo_gol_api) if tipo_gol_api else None,
            "situacao": MAPA_SITUACAO_CHUTE.get(situacao_api, situacao_api),
            "parte_do_corpo": MAPA_PARTE_CORPO.get(parte_api, parte_api),
            "regiao_no_gol": MAPA_REGIAO_GOL.get(regiao_api, regiao_api),
            "xg": _to_float(chute.get("xg")),
            "xgot": _to_float(chute.get("xgot")),
            "coord_jogador_x": _to_float(coord_jog.get("x")),
            "coord_jogador_y": _to_float(coord_jog.get("y")),
            "coord_jogador_z": _to_float(coord_jog.get("z")),
            "coord_gol_y": _to_float(coord_gol.get("y")),
            "coord_gol_z": _to_float(coord_gol.get("z")),
            "trajetoria_inicio_x": _to_float(inicio.get("x")),
            "trajetoria_inicio_y": _to_float(inicio.get("y")),
            "trajetoria_fim_x": _to_float(fim.get("x")),
            "trajetoria_fim_y": _to_float(fim.get("y")),
            "cadastrado_em": meta["cadastrado_em"],
        })

    linhas.sort(key=lambda r: (r["minuto"] or 0, r["acrescimo"] or 0, r["segundos_jogo"] or 0))
    return linhas


# =============================================================================
# COLETA EM LOTE DE MÚLTIPLOS JOGOS
# =============================================================================

def coletar_lote_jogos(
    cliente: ClienteSofascoreTurbo,
    ids_lote: list[int],
    tarefa: dict,
    clubes_map: dict[str, str],
) -> tuple[list[dict], list[dict], list[str], float]:
    t0 = time.monotonic()
    urls_por_jogo = {}
    todas_urls = []

    for id_jogo in ids_lote:
        mapa = {
            "event": f"{BASE_URL}/event/{id_jogo}",
            "lineups": f"{BASE_URL}/event/{id_jogo}/lineups",
            "statistics": f"{BASE_URL}/event/{id_jogo}/statistics",
            "shotmap": f"{BASE_URL}/event/{id_jogo}/shotmap",
            "managers": f"{BASE_URL}/event/{id_jogo}/managers",
        }
        urls_por_jogo[id_jogo] = mapa
        todas_urls.extend(mapa.values())

    sucessos, erros_404, falhas_urls = cliente.fetch_json_batch(todas_urls)
    timestamp_coleta = _agora_brasilia_str()
    tempo_lote = time.monotonic() - t0
    tempo_medio_jogo = round(tempo_lote / max(1, len(ids_lote)), 3)

    coletados = []
    falhas = []
    ignorados_wo = []

    for id_jogo in ids_lote:
        mapa = urls_por_jogo[id_jogo]
        resp_event = sucessos.get(mapa["event"])
        if not resp_event:
            motivo = falhas_urls.get(mapa["event"]) or (
                "HTTP 404" if mapa["event"] in erros_404 else "sem resposta"
            )
            falhas.append({
                "campeonato": f"{tarefa['campeonato']} {tarefa['temporada']}",
                "id_jogo": id_jogo,
                "erro": f"/event: {motivo}",
            })
            continue

        if not partida_finalizada(resp_event):
            continue

        nao_mapeados = set()
        clubes_faltantes = set()
        avisos = []
        for nome in ("lineups", "statistics", "shotmap", "managers"):
            u = mapa[nome]
            if u in erros_404:
                avisos.append(f"{nome}:404")
            elif u in falhas_urls:
                avisos.append(f"{nome}:{falhas_urls[u]}")

        resp_lineups = sucessos.get(mapa["lineups"])
        resp_stats = sucessos.get(mapa["statistics"])
        resp_shotmap = sucessos.get(mapa["shotmap"])
        resp_managers = sucessos.get(mapa["managers"])

        meta, dim_clubes = extrair_metadados_partida_e_clubes(
            resp_event, resp_lineups, tarefa, clubes_map, clubes_faltantes, nao_mapeados, timestamp_coleta
        )
        estatisticas_jogadores, dim_jogadores, nao_map_ind = extrair_jogadores_lineups(resp_lineups, meta)
        finalizacoes = extrair_finalizacoes(resp_shotmap, meta)

        if partida_wo_ou_administrativa(meta, estatisticas_jogadores, finalizacoes):
            rotulo_wo = f"{id_jogo} ({meta['mandante']} {meta['gols_mandante']}x{meta['gols_visitante']} {meta['visitante']})"
            ignorados_wo.append(rotulo_wo)
            logger.info("  Jogo ignorado (W.O. / placar administrativo sem dados em campo): %s", rotulo_wo)
            continue

        tecnicos = extrair_tecnicos(resp_managers, meta)
        coletivas, nao_map_col = extrair_estatisticas_coletivas(
            resp_stats, meta, jogadores=estatisticas_jogadores
        )

        nao_mapeados.update(nao_map_col)
        nao_mapeados.update(nao_map_ind)

        coletados.append({
            "id_jogo": id_jogo,
            "tempo_jogo_s": tempo_medio_jogo,
            "gols_consistentes": verificar_consistencia_gols(meta, estatisticas_jogadores, finalizacoes),
            "avisos": avisos,
            "nao_mapeados": sorted(nao_mapeados),
            "clubes_faltantes": sorted(clubes_faltantes),
            "partida": meta,
            "dim_clubes": dim_clubes,
            "dim_jogadores": dim_jogadores,
            "tecnicos": tecnicos,
            "coletivas": coletivas,
            "estatisticas_jogadores": estatisticas_jogadores,
            "finalizacoes": finalizacoes,
        })

    return coletados, falhas, ignorados_wo, round(tempo_lote, 2)


# =============================================================================
# FLUXO PRINCIPAL MULTI-CAMPEONATOS / MULTI-TEMPORADAS -> MOTHERDUCK
# =============================================================================

def logar_resumo_execucao(
    bq: MotherDuckClient,
    tarefas: list[dict],
    ids_iniciais: int,
    novos_jogos: int,
    novos_clubes: int,
    novos_jogadores: int,
    pulados_duplicidade: int,
    ignorados_wo: list[str],
    total_finalizados_api: int,
    falhas: list[dict],
    inconsistencias_gols: list[str],
    clubes_map: dict[str, str],
    caminho_clubes: Path,
    clubes_faltantes: set[str],
    nao_mapeados: set[str],
    tempo_descoberta: float,
    tempo_coleta: float,
    tempo_gravacao_bq: float,
    tempo_global: float,
    total_req: int,
    total_rotacoes: int,
    total_throttles: int,
    concorrencia_ini: int,
    concorrencia_fim: int,
):
    media_jogo = (tempo_coleta / novos_jogos) if novos_jogos > 0 else 0.0
    req_min = round((total_req / tempo_global) * 60, 1) if tempo_global > 0 else 0.0
    camps_sem_div = sorted({
        f"{t['id_campeonato']} ({t['campeonato']})"
        for t in tarefas
        if t.get("divisao") is None
    })

    logger.info("======================================================================")
    logger.info("RESUMO DA COLETA -> MOTHERDUCK (%s.%s)", bq.project_id, bq.dataset_id)
    logger.info("  Campeonatos / temporadas no escopo : %d / %d", len({t["id_campeonato"] for t in tarefas}), len(tarefas))
    logger.info("  Jogos já existentes no MotherDuck  : %d", ids_iniciais)
    logger.info("  Finalizados encontrados na API     : %d", total_finalizados_api)
    logger.info("  Bloqueados pela trava (duplicados) : %d", pulados_duplicidade)
    logger.info("  Descartados (W.O./administrativo)  : %d", len(ignorados_wo))
    logger.info("  Novos gravados no MotherDuck       : +%d jogos | +%d clubes | +%d jogadores", novos_jogos, novos_clubes, novos_jogadores)
    logger.info("  Falhas na execução                 : %d", len(falhas))
    logger.info("  Tempos (desc / coleta / MD / total): %s / %s / %s / %s (%.2fs/jogo)",
                _formatar_duracao(tempo_descoberta),
                _formatar_duracao(tempo_coleta),
                _formatar_duracao(tempo_gravacao_bq),
                _formatar_duracao(tempo_global),
                media_jogo)
    logger.info("  Requisições / ritmo / 403-429 / rot: %d (%.1f req/min) | conc %d->%d | %d / %d",
                total_req, req_min, concorrencia_ini, concorrencia_fim, total_throttles, total_rotacoes)

    if camps_sem_div:
        logger.warning("  [AUDITORIA] Campeonatos sem 'divisao' no campeonatos.json: %s", ", ".join(camps_sem_div))
    if inconsistencias_gols:
        logger.warning("  [AUDITORIA] Divergência de gols em %d jogo(s): %s", len(inconsistencias_gols), ", ".join(inconsistencias_gols[:20]))
    if clubes_faltantes:
        logger.warning("  [AUDITORIA] %d clube(s) fora de %s: %s", len(clubes_faltantes), caminho_clubes.name, ", ".join(sorted(clubes_faltantes)[:25]))
    elif not clubes_map:
        logger.warning("  [AUDITORIA] Arquivo clubes.json não carregado: %s", caminho_clubes)
    if nao_mapeados:
        logger.warning("  [AUDITORIA] Métricas/países sem tradução PT-BR: %s", ", ".join(sorted(nao_mapeados)[:30]))
    if falhas:
        logger.warning("  [AUDITORIA] Primeiras falhas: %s", "; ".join(f"{f['campeonato']} #{f['id_jogo']}: {f['erro']}" for f in falhas[:10]))

    try:
        totais_bq = bq.resumo_tabelas()
        logger.info("  Contagem atual no MotherDuck (%s.%s):", bq.project_id, bq.dataset_id)
        for tab, qtd in totais_bq.items():
            logger.info("    - %-24s: %d", tab, qtd)
        dups = bq.auditar_duplicatas()
        total_dups = sum(dups.values())
        if total_dups == 0:
            logger.info("  [AUDITORIA DUPLICATAS] OK — 0 registros duplicados em todas as 8 tabelas.")
        else:
            logger.error("  [AUDITORIA DUPLICATAS] ATENÇÃO — %d duplicata(s) detectada(s): %s", total_dups, dups)
    except Exception as exc:
        logger.warning("  Não foi possível consultar o resumo/auditoria no MotherDuck: %s", exc)
    logger.info("======================================================================")


def _adquirir_trava_execucao(caminho_lock: Path) -> Path:
    """Impede duas execuções simultâneas do coletor gravando no BigQuery ao mesmo tempo."""
    if caminho_lock.is_file():
        try:
            pid_antigo = int(caminho_lock.read_text(encoding="utf-8").strip())
            res = subprocess.run(
                ["tasklist", "/FI", f"PID eq {pid_antigo}"],
                capture_output=True, text=True, timeout=10,
            )
            if str(pid_antigo) in (res.stdout or ""):
                raise RuntimeError(
                    f"Já existe outra coleta em execução (PID {pid_antigo}). "
                    f"Aguarde ela terminar para evitar inserções concorrentes."
                )
        except RuntimeError:
            raise
        except Exception:
            pass
    caminho_lock.write_text(str(os.getpid()), encoding="utf-8")
    return caminho_lock


def executar_coleta_campeonatos(
    caminho_campeonatos: Path,
    caminho_clubes: Path,
    projeto_bq: str | None,
    dataset_bq: str | None,
    filtro_torneios: set[int] | None,
    lote_jogos: int,
    concorrencia: int,
    stagger_ms: int,
    pausa_lote: float,
    rotacao_preventiva: int,
    limite_por_temporada: int | None,
    limpar_banco: bool,
):
    lock_file = _adquirir_trava_execucao(PASTA_CONFIG / ".coleta_bq.lock")
    try:
        _executar_coleta_campeonatos_protegido(
            caminho_campeonatos=caminho_campeonatos,
            caminho_clubes=caminho_clubes,
            projeto_bq=projeto_bq,
            dataset_bq=dataset_bq,
            filtro_torneios=filtro_torneios,
            lote_jogos=lote_jogos,
            concorrencia=concorrencia,
            stagger_ms=stagger_ms,
            pausa_lote=pausa_lote,
            rotacao_preventiva=rotacao_preventiva,
            limite_por_temporada=limite_por_temporada,
            limpar_banco=limpar_banco,
        )
    finally:
        try:
            lock_file.unlink(missing_ok=True)
        except OSError:
            pass


def _salvar_resumo_coleta(resumo: dict) -> None:
    try:
        ARQUIVO_RESUMO_COLETA.parent.mkdir(parents=True, exist_ok=True)
        ARQUIVO_RESUMO_COLETA.write_text(
            json.dumps(resumo, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception as exc:
        logger.warning("Não foi possível salvar resumo da coleta em %s: %s", ARQUIVO_RESUMO_COLETA, exc)


def _fmt_data_br(data_iso: str | None) -> str:
    s = str(data_iso or "").strip()[:10]
    if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
        a, m, d = s.split("-")
        return f"{d}/{m}/{a}"
    return s or "—"


def _formatar_linha_jogo_email(j: dict) -> str:
    data_br = _fmt_data_br(j.get("data_partida"))
    mandante = str(j.get("mandante") or "—").strip()
    visitante = str(j.get("visitante") or "—").strip()
    gm = j.get("gols_mandante")
    gv = j.get("gols_visitante")
    placar = f"{gm}x{gv}" if gm is not None and gv is not None else "—x—"
    return f"{data_br} | {mandante} | {placar} | {visitante}"


def enviar_email_coleta(modo_teste: bool = False) -> int:
    try:
        from motherduck_db import _carregar_env_local
        _carregar_env_local()
    except Exception:
        pass
    gmail_user = (os.environ.get("GMAIL_USER") or DEFAULT_EMAIL).strip()
    email_to = (os.environ.get("EMAIL_TO") or gmail_user).strip()
    app_password = "".join((os.environ.get("GMAIL_APP_PASSWORD") or "").split())

    if not app_password:
        logger.warning("GMAIL_APP_PASSWORD não configurado; envio de e-mail ignorado.")
        return 0

    repo = (os.environ.get("GITHUB_REPOSITORY") or "stefanordc/futebol_dados").strip()
    run_id = (os.environ.get("GITHUB_RUN_ID") or "").strip()
    run_url = f"https://github.com/{repo}/actions/runs/{run_id}" if run_id else ""
    step_outcome = (os.environ.get("COLETA_STEP_OUTCOME") or "").strip().lower()
    job_status = (os.environ.get("JOB_STATUS") or "").strip().lower()
    agora_brt = datetime.now(BRASILIA_TZ).strftime("%d/%m/%Y %H:%M:%S (BRT)")

    resumo: dict = {}
    if ARQUIVO_RESUMO_COLETA.is_file():
        try:
            resumo = json.loads(ARQUIVO_RESUMO_COLETA.read_text(encoding="utf-8"))
        except Exception:
            resumo = {}

    if modo_teste:
        assunto = "[TESTE OK] Coleta Diária Futebol em Dados — E-mail ativo"
        exemplos = [
            {"data_partida": "2026-12-25", "mandante": "Flamengo", "gols_mandante": 3, "gols_visitante": 2, "visitante": "Palmeiras"},
        ]
        linhas_ex = [_formatar_linha_jogo_email(x) for x in exemplos]
        corpo_txt = "\n".join([
            "Teste de notificação da coleta diária (main.py) concluído com sucesso!",
            f"Data/hora: {agora_brt}",
            f"Remetente/Destino: {gmail_user} -> {email_to}",
            "",
            "Exemplo do formato que será enviado diariamente às 04h (Brasília):",
            *linhas_ex,
            *([f"\nExecução no GitHub Actions: {run_url}"] if run_url else []),
        ])
        corpo_html = f"""
        <div style="font-family:Segoe UI,Arial,sans-serif;max-width:660px;margin:0 auto;color:#1f2937;">
          <div style="background:#0f766e;color:#fff;padding:16px 20px;border-radius:10px 10px 0 0;">
            <h2 style="margin:0;font-size:18px;">Futebol em Dados — Teste da Coleta Diária</h2>
          </div>
          <div style="border:1px solid #e5e7eb;border-top:none;padding:20px;border-radius:0 0 10px 10px;background:#fff;">
            <p style="margin-top:0;"><strong>Tudo certo!</strong> O envio automático de e-mail da coleta diária (04h BRT) está funcionando.</p>
            <p><strong>Data/hora:</strong> {html.escape(agora_brt)}</p>
            <p><strong>Formato dos jogos inseridos:</strong><br>
            <code>{html.escape(linhas_ex[0])}</code></p>
            {f'<p><a href="{html.escape(run_url)}" style="display:inline-block;padding:10px 16px;background:#0f766e;color:#fff;text-decoration:none;border-radius:6px;">Ver execução no GitHub Actions</a></p>' if run_url else ''}
          </div>
        </div>
        """
    else:
        status_res = str(resumo.get("status") or "").lower()
        sucesso = (
            status_res == "sucesso"
            and step_outcome not in ("failure", "cancelled")
            and job_status not in ("failure", "cancelled")
        )
        novos_jogos = int(resumo.get("novos_jogos") or 0)
        novos_clubes = int(resumo.get("novos_clubes") or 0)
        novos_jogadores = int(resumo.get("novos_jogadores") or 0)
        total_banco = resumo.get("total_jogos_banco")
        duracao_txt = _formatar_duracao(float(resumo.get("duracao_s") or 0))
        falhas_n = int(resumo.get("falhas_count") or 0)
        erro_msg = str(resumo.get("erro") or "").strip()
        if not sucesso and not erro_msg:
            erro_msg = f"Workflow finalizou com status '{step_outcome or job_status or status_res or 'erro'}'."
        jogos_ins = resumo.get("jogos_inseridos") or []

        if sucesso:
            assunto = (
                f"[Futebol em Dados] Coleta diária: +{novos_jogos} novo(s) jogo(s) inserido(s)"
                if novos_jogos > 0
                else "[Futebol em Dados] Coleta diária concluída (0 novos jogos)"
            )
            cor_header = "#13b27c" if novos_jogos > 0 else "#0f766e"
            titulo_header = f"Coleta Diária Concluída — +{novos_jogos} jogo(s) novo(s)"
        else:
            assunto = f"[ALERTA] Coleta diária Futebol em Dados ({status_res or 'erro'}) — +{novos_jogos} jogo(s)"
            cor_header = "#b91c1c"
            titulo_header = "Alerta na Coleta Diária — Futebol em Dados"

        linhas_jogos_txt = [_formatar_linha_jogo_email(j) for j in jogos_ins]
        linhas_txt = [
            f"Futebol em Dados — Relatório da Coleta Diária ({agora_brt})",
            f"Status: {'SUCESSO' if sucesso else 'ALERTA / ERRO'}",
            f"Novos jogos inseridos no banco: {novos_jogos}",
            f"Novos clubes: {novos_clubes} | Novos jogadores: {novos_jogadores}",
            *([f"Total de jogos no banco: {total_banco}"] if total_banco is not None else []),
            f"Duração: {duracao_txt} | Falhas de coleta: {falhas_n}",
        ]
        if erro_msg:
            linhas_txt.append(f"Detalhes do alerta/erro: {erro_msg}")
        linhas_txt.append("")
        if linhas_jogos_txt:
            linhas_txt.append("Jogos novos inseridos (Data | Mandante | Placar | Visitante):")
            linhas_txt.extend(linhas_jogos_txt)
        else:
            linhas_txt.append("Nenhum jogo novo precisou ser inserido nesta execução.")
        if run_url:
            linhas_txt.append(f"\nLog no GitHub Actions: {run_url}")
        corpo_txt = "\n".join(linhas_txt)

        if jogos_ins:
            linhas_html = "".join(
                f"<tr>"
                f"<td style='padding:6px 10px;border-bottom:1px solid #e5e7eb;white-space:nowrap;'>{html.escape(_fmt_data_br(j.get('data_partida')))}</td>"
                f"<td style='padding:6px 10px;border-bottom:1px solid #e5e7eb;font-weight:600;'>{html.escape(str(j.get('mandante') or '—'))}</td>"
                f"<td style='padding:6px 10px;border-bottom:1px solid #e5e7eb;text-align:center;font-weight:700;white-space:nowrap;'>{html.escape(str(j.get('gols_mandante') if j.get('gols_mandante') is not None else '—'))}x{html.escape(str(j.get('gols_visitante') if j.get('gols_visitante') is not None else '—'))}</td>"
                f"<td style='padding:6px 10px;border-bottom:1px solid #e5e7eb;font-weight:600;'>{html.escape(str(j.get('visitante') or '—'))}</td>"
                f"</tr>"
                for j in jogos_ins
            )
            bloco_jogos_html = (
                "<h3 style='margin:16px 0 8px;font-size:15px;'>Jogos novos inseridos</h3>"
                "<table style='width:100%;border-collapse:collapse;font-size:13px;'>"
                "<thead><tr style='background:#f3f4f6;'>"
                "<th style='padding:8px 10px;text-align:left;'>Data</th>"
                "<th style='padding:8px 10px;text-align:left;'>Mandante</th>"
                "<th style='padding:8px 10px;text-align:center;'>Placar</th>"
                "<th style='padding:8px 10px;text-align:left;'>Visitante</th>"
                "</tr></thead><tbody>"
                f"{linhas_html}</tbody></table>"
                "<div style='margin-top:12px;padding:10px 12px;background:#f9fafb;border:1px solid #e5e7eb;border-radius:6px;font-family:Consolas,monospace;font-size:12px;white-space:pre-line;'>"
                f"{html.escape(chr(10).join(linhas_jogos_txt))}</div>"
            )
        else:
            bloco_jogos_html = "<p style='color:#4b5563;'>Nenhum jogo novo foi inserido no banco nesta execução.</p>"

        corpo_html = f"""
        <div style="font-family:Segoe UI,Arial,sans-serif;max-width:700px;margin:0 auto;color:#1f2937;">
          <div style="background:{cor_header};color:#fff;padding:16px 20px;border-radius:10px 10px 0 0;">
            <h2 style="margin:0;font-size:18px;">{html.escape(titulo_header)}</h2>
          </div>
          <div style="border:1px solid #e5e7eb;border-top:none;padding:20px;border-radius:0 0 10px 10px;background:#fff;">
            <p style="margin-top:0;">
              <strong>Data/hora:</strong> {html.escape(agora_brt)}<br>
              <strong>Novos jogos inseridos:</strong> {novos_jogos}<br>
              <strong>Novos clubes / jogadores:</strong> +{novos_clubes} clubes · +{novos_jogadores} jogadores<br>
              {f'<strong>Total no banco:</strong> {int(total_banco):,} jogos<br>'.replace(',', '.') if total_banco is not None else ''}
              <strong>Duração:</strong> {html.escape(duracao_txt)} · <strong>Falhas:</strong> {falhas_n}
            </p>
            {f"<p style='color:#b91c1c;background:#fef2f2;border:1px solid #fecaca;padding:10px 12px;border-radius:6px;'><strong>Detalhes:</strong> {html.escape(erro_msg)}</p>" if erro_msg else ""}
            {bloco_jogos_html}
            {f'<p style="margin-top:18px;"><a href="{html.escape(run_url)}" style="display:inline-block;padding:10px 16px;background:{cor_header};color:#fff;text-decoration:none;border-radius:6px;">Ver log no GitHub Actions</a></p>' if run_url else ''}
          </div>
        </div>
        """

    msg = EmailMessage()
    msg["Subject"] = assunto
    msg["From"] = gmail_user
    msg["To"] = email_to
    msg.set_content(corpo_txt)
    msg.add_alternative(corpo_html, subtype="html")

    ctx = ssl.create_default_context()
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ctx, timeout=30) as smtp:
        smtp.login(gmail_user, app_password)
        smtp.send_message(msg)
    logger.info("E-mail de relatório da coleta enviado para %s (%s).", email_to, assunto)
    return 0


def _executar_coleta_campeonatos_protegido(
    caminho_campeonatos: Path,
    caminho_clubes: Path,
    projeto_bq: str | None,
    dataset_bq: str | None,
    filtro_torneios: set[int] | None,
    lote_jogos: int,
    concorrencia: int,
    stagger_ms: int,
    pausa_lote: float,
    rotacao_preventiva: int,
    limite_por_temporada: int | None,
    limpar_banco: bool,
):
    t_global = time.monotonic()
    inicio_brt = datetime.now(BRASILIA_TZ).strftime("%d/%m/%Y %H:%M:%S (BRT)")
    jogos_inseridos_detalhe: list[dict] = []
    erro_fatal_msg = ""

    tarefas = carregar_campeonatos(caminho_campeonatos, filtro_torneios=filtro_torneios)
    if not tarefas:
        logger.warning("Nenhuma temporada selecionada para coleta. Encerrando.")
        _salvar_resumo_coleta({
            "status": "sucesso",
            "inicio_brt": inicio_brt,
            "fim_brt": datetime.now(BRASILIA_TZ).strftime("%d/%m/%Y %H:%M:%S (BRT)"),
            "duracao_s": round(time.monotonic() - t_global, 2),
            "novos_jogos": 0,
            "novos_clubes": 0,
            "novos_jogadores": 0,
            "total_jogos_banco": None,
            "falhas_count": 0,
            "jogos_inseridos": [],
            "erro": "Nenhuma temporada selecionada para coleta.",
        })
        return

    clubes_map = carregar_mapa_clubes(caminho_clubes)

    bq = MotherDuckClient(project_id=projeto_bq, dataset_id=dataset_bq)
    if limpar_banco:
        logger.info("Limpando tabelas de dados no MotherDuck (--limpar-banco)...")
        bq.limpar_tabelas_dados()

    estado = bq.carregar_estado_existente()
    bq.sincronizar_campeonatos(tarefas, estado["campeonatos"])

    # Prioridade máxima para nomes customizados já salvos no MotherDuck (`clubes`)
    for cid_bq, info_clube in estado["clubes"].items():
        if info_clube.get("clube"):
            clubes_map[str(cid_bq)] = str(info_clube["clube"])

    ids_existentes = estado["ids_jogos"]
    ids_iniciais = len(ids_existentes)

    falhas = []
    ignorados_wo_global = []
    inconsistencias_gols = []
    clubes_faltantes_global = set()
    nao_mapeados_global = set()
    total_finalizados_api = 0
    total_pulados_duplicidade = 0
    total_novos_jogos = 0
    total_novos_clubes = 0
    total_novos_jogadores = 0
    tempo_descoberta_total = 0.0
    tempo_coleta_total = 0.0
    tempo_gravacao_bq_total = 0.0

    cliente = ClienteSofascoreTurbo(
        concorrencia=concorrencia,
        stagger_ms=stagger_ms,
        rotacao_preventiva=rotacao_preventiva,
    )

    # Com o banco recém-limpo, o registro de temporadas já coletadas não vale mais.
    if limpar_banco:
        salvar_temporadas_encerradas(set())
    encerradas = carregar_temporadas_encerradas()

    bloqueado = False
    try:
        try:
            t0_teste = tarefas[0]
            cliente.verificar_acesso(
                f"{BASE_URL}/unique-tournament/{t0_teste['id_campeonato']}/season/{t0_teste['id_temporada']}/rounds"
            )
        except BloqueioSofascore as e:
            logger.error("COLETA ABORTADA ANTES DE COMEÇAR.\n  %s", e)
            falhas.append({"campeonato": "teste de acesso", "id_jogo": 0, "erro": "bloqueio 403/429"})
            bloqueado = True

        for idx_t, tarefa in enumerate(tarefas, start=1):
            if bloqueado:
                break
            rotulo_div = f"Div {tarefa['divisao']}" if tarefa["divisao"] is not None else "Sem div"
            rotulo = f"{tarefa['campeonato']} ({tarefa['pais']} | {rotulo_div}) - {tarefa['temporada']}"
            logger.info(
                "=== [%d/%d] %s | Torneio=%d Temporada=%d ===",
                idx_t, len(tarefas), rotulo, tarefa["id_campeonato"], tarefa["id_temporada"],
            )

            if chave_temporada(tarefa) in encerradas:
                logger.info("  Temporada encerrada e já completa: pulando (use --revisar-encerradas para conferir).")
                continue
            falhas_antes = len(falhas)
            urls_falhas_antes = cliente.total_urls_falhas

            try:
                ids_api, t_desc = descobrir_jogos_temporada(cliente, tarefa)
                tempo_descoberta_total += t_desc
            except KeyboardInterrupt:
                logger.warning("Interrompido pelo usuário durante descoberta.")
                break
            except BloqueioSofascore as e:
                logger.error("COLETA ABORTADA por bloqueio do Sofascore.\n  %s", e)
                falhas.append({"campeonato": rotulo, "id_jogo": 0, "erro": "bloqueio 403/429"})
                bloqueado = True
                break
            except Exception as e:
                logger.error("Erro ao descobrir jogos de %s: %s", rotulo, e)
                falhas.append({"campeonato": rotulo, "id_jogo": 0, "erro": f"descoberta: {e}"})
                continue

            total_finalizados_api += len(ids_api)
            pendentes = [i for i in ids_api if i not in ids_existentes]
            pulados = len(ids_api) - len(pendentes)
            total_pulados_duplicidade += pulados

            if limite_por_temporada is not None and limite_por_temporada > 0:
                pendentes = pendentes[:limite_por_temporada]

            logger.info(
                "  Finalizados na API: %d (%.1fs) | Já cadastrados no MotherDuck: %d | Novos a coletar: %d",
                len(ids_api), t_desc, pulados, len(pendentes),
            )

            # Só marca como encerrada se nada falhou (nem descoberta, nem coleta).
            pode_encerrar = (
                bool(ids_api) and limite_por_temporada is None and temporada_antiga(tarefa, tarefas)
            )

            if not pendentes:
                if pode_encerrar and cliente.total_urls_falhas == urls_falhas_antes:
                    encerradas.add(chave_temporada(tarefa))
                    salvar_temporadas_encerradas(encerradas)
                continue

            lotes = list(dividir_em_lotes(pendentes, max(1, lote_jogos)))
            t_col_temp = time.monotonic()
            novos_temporada = []
            processados = 0
            interrompido = False

            for idx_lote, ids_lote in enumerate(lotes, start=1):
                try:
                    coletados, falhas_lote, wo_lote, tempo_lote = coletar_lote_jogos(
                        cliente, ids_lote, tarefa, clubes_map
                    )
                    novos_temporada.extend(coletados)
                    falhas.extend(falhas_lote)
                    ignorados_wo_global.extend(wo_lote)
                    processados += len(ids_lote)

                    for reg in coletados:
                        nao_mapeados_global.update(reg.get("nao_mapeados") or [])
                        clubes_faltantes_global.update(reg.get("clubes_faltantes") or [])
                        if not reg.get("gols_consistentes", True):
                            inconsistencias_gols.append(str(reg["id_jogo"]))

                    decorrido = time.monotonic() - t_col_temp
                    media_s = decorrido / max(1, processados)
                    eta_s = media_s * (len(pendentes) - processados)
                    logger.info(
                        "  Lote %d/%d (%d/%d novos) | %.1fs (%.2fs/jogo) | Falhas: %d | ETA temp: %s",
                        idx_lote, len(lotes), processados, len(pendentes),
                        tempo_lote, tempo_lote / max(1, len(ids_lote)),
                        len(falhas_lote), _formatar_duracao(eta_s),
                    )
                except KeyboardInterrupt:
                    logger.warning("Interrompido pelo usuário. Gravando jogos já coletados desta temporada no BigQuery...")
                    interrompido = True
                    break
                except BloqueioSofascore as e:
                    logger.error(
                        "COLETA ABORTADA por bloqueio do Sofascore. Gravando o que já foi coletado desta temporada...\n  %s", e
                    )
                    for id_j in ids_lote:
                        falhas.append({"campeonato": rotulo, "id_jogo": id_j, "erro": "bloqueio 403/429"})
                    interrompido = True
                    bloqueado = True
                    break
                except Exception as e:
                    for id_j in ids_lote:
                        falhas.append({"campeonato": rotulo, "id_jogo": id_j, "erro": str(e)})
                    logger.error("  Erro no lote %d/%d de %s: %s", idx_lote, len(lotes), rotulo, e)

                if pausa_lote > 0 and idx_lote < len(lotes):
                    time.sleep(pausa_lote)

            tempo_coleta_total += time.monotonic() - t_col_temp

            if novos_temporada:
                t_bq = time.monotonic()
                ids_antes_lote = set(estado["ids_jogos"])
                ins_j, ins_c, ins_jg = bq.persistir_lote_coletado(estado, novos_temporada)
                dur_bq = time.monotonic() - t_bq
                tempo_gravacao_bq_total += dur_bq
                total_novos_jogos += ins_j
                total_novos_clubes += ins_c
                total_novos_jogadores += ins_jg

                clubes_estado = estado.get("clubes") or {}
                for reg in novos_temporada:
                    jid_reg = reg.get("id_jogo")
                    if jid_reg is None:
                        continue
                    jid_int = int(jid_reg)
                    if jid_int not in ids_antes_lote and jid_int in estado["ids_jogos"]:
                        ids_antes_lote.add(jid_int)
                        p = reg.get("partida") or {}
                        id_m = p.get("id_mandante")
                        id_v = p.get("id_visitante")
                        mand = (clubes_estado.get(int(id_m), {}).get("clube") if id_m is not None else None) or p.get("mandante")
                        vis = (clubes_estado.get(int(id_v), {}).get("clube") if id_v is not None else None) or p.get("visitante")
                        jogos_inseridos_detalhe.append({
                            "id_jogo": jid_int,
                            "data_partida": str(p.get("data_partida") or ""),
                            "campeonato": str(p.get("campeonato") or tarefa.get("campeonato") or ""),
                            "mandante": str(mand or ""),
                            "gols_mandante": p.get("gols_mandante"),
                            "gols_visitante": p.get("gols_visitante"),
                            "visitante": str(vis or ""),
                        })

                logger.info(
                    "  Temporada gravada no MotherDuck (%s.%s): +%d jogos, +%d clubes, +%d jogadores | Acumulado: %d jogos, %d clubes, %d jogadores (%.1fs).",
                    bq.project_id, bq.dataset_id, ins_j, ins_c, ins_jg,
                    len(estado["ids_jogos"]), len(estado["clubes"]), len(estado["jogadores"]), dur_bq,
                )

            if interrompido:
                break

            if (pode_encerrar and len(falhas) == falhas_antes
                    and cliente.total_urls_falhas == urls_falhas_antes):
                encerradas.add(chave_temporada(tarefa))
                salvar_temporadas_encerradas(encerradas)
    finally:
        total_req_sessao = cliente.total_requests
        total_rotacoes = cliente.total_rotacoes
        total_throttles = cliente.total_throttles
        conc_final = cliente.concorrencia_atual
        cliente.close()

    jogos_inseridos_detalhe.sort(key=lambda j: (j.get("data_partida") or "", j.get("mandante") or ""))
    _salvar_resumo_coleta({
        "status": "bloqueado" if bloqueado else "sucesso",
        "inicio_brt": inicio_brt,
        "fim_brt": datetime.now(BRASILIA_TZ).strftime("%d/%m/%Y %H:%M:%S (BRT)"),
        "duracao_s": round(time.monotonic() - t_global, 2),
        "novos_jogos": total_novos_jogos,
        "novos_clubes": total_novos_clubes,
        "novos_jogadores": total_novos_jogadores,
        "total_jogos_banco": len(estado["ids_jogos"]),
        "falhas_count": len(falhas),
        "jogos_inseridos": jogos_inseridos_detalhe,
        "erro": "Coleta interrompida por bloqueio 403/429 do Sofascore." if bloqueado else erro_fatal_msg,
    })

    logar_resumo_execucao(
        bq=bq,
        tarefas=tarefas,
        ids_iniciais=ids_iniciais,
        novos_jogos=total_novos_jogos,
        novos_clubes=total_novos_clubes,
        novos_jogadores=total_novos_jogadores,
        pulados_duplicidade=total_pulados_duplicidade,
        ignorados_wo=ignorados_wo_global,
        total_finalizados_api=total_finalizados_api,
        falhas=falhas,
        inconsistencias_gols=inconsistencias_gols,
        clubes_map=clubes_map,
        caminho_clubes=caminho_clubes,
        clubes_faltantes=clubes_faltantes_global,
        nao_mapeados=nao_mapeados_global,
        tempo_descoberta=tempo_descoberta_total,
        tempo_coleta=tempo_coleta_total,
        tempo_gravacao_bq=tempo_gravacao_bq_total,
        tempo_global=time.monotonic() - t_global,
        total_req=total_req_sessao,
        total_rotacoes=total_rotacoes,
        total_throttles=total_throttles,
        concorrencia_ini=concorrencia,
        concorrencia_fim=conc_final,
    )
    bq.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="ScoutMatch — Coleta incremental multi-campeonatos/temporadas no Sofascore direto para o MotherDuck"
    )
    parser.add_argument("--campeonatos", default=str(ARQUIVO_CAMPEONATOS_PADRAO), help="Caminho do campeonatos.json")
    parser.add_argument("--clubes", default=str(ARQUIVO_CLUBES_PADRAO), help="Caminho do clubes.json")
    parser.add_argument("--projeto", default=None, help="Identificador de origem (padrão: motherduck)")
    parser.add_argument("--dataset", default=None, help="Database no MotherDuck (padrão: .env / futebol)")
    parser.add_argument(
        "--torneios",
        default="",
        help="Opcional: filtrar IDs de torneios separados por vírgula (ex.: 325,52). Vazio = todos do JSON.",
    )
    parser.add_argument("--lote-jogos", type=int, default=20, help="Jogos buscados por lote paralelo (padrão: 20; acima disso o navegador pode cair)")
    parser.add_argument("--concorrencia", type=int, default=2, help="Requisições simultâneas no navegador (padrão: 2)")
    parser.add_argument("--stagger-ms", type=int, default=500, help="Intervalo em ms entre requisições no lote (padrão: 500)")
    parser.add_argument("--pausa-lote", type=float, default=3.0, help="Pausa em segundos entre lotes (padrão: 3)")
    parser.add_argument("--rotacao-preventiva", type=int, default=0, help="Renovar sessão a cada N req (0 = só em 403/429)")
    parser.add_argument("--limite-por-temporada", type=int, default=None, help="Opcional: limita a N jogos novos por temporada")
    parser.add_argument("--limpar-banco", action="store_true", help="Apaga os dados das tabelas de jogos/clubes/jogadores/stats no BigQuery antes de começar (mantém continentes e paises)")
    parser.add_argument("--revisar-encerradas", action="store_true", help="Redescobre também as temporadas antigas já marcadas como completas")
    parser.add_argument("--enviar-email", action="store_true", help="Envia o e-mail de relatório da última execução salva")
    parser.add_argument("--testar-email", action="store_true", help="Envia um e-mail de teste rápido para validar o SMTP")
    args = parser.parse_args()

    if args.testar_email:
        raise SystemExit(enviar_email_coleta(modo_teste=True))
    if args.enviar_email:
        raise SystemExit(enviar_email_coleta(modo_teste=False))

    if args.revisar_encerradas:
        ARQUIVO_TEMPORADAS_ENCERRADAS.unlink(missing_ok=True)

    filtro_ids = None
    if args.torneios.strip():
        filtro_ids = {int(x.strip()) for x in args.torneios.split(",") if x.strip().isdigit()}

    try:
        executar_coleta_campeonatos(
            caminho_campeonatos=Path(args.campeonatos),
            caminho_clubes=Path(args.clubes),
            projeto_bq=args.projeto,
            dataset_bq=args.dataset,
            filtro_torneios=filtro_ids,
            lote_jogos=args.lote_jogos,
            concorrencia=args.concorrencia,
            stagger_ms=args.stagger_ms,
            pausa_lote=args.pausa_lote,
            rotacao_preventiva=args.rotacao_preventiva,
            limite_por_temporada=args.limite_por_temporada,
            limpar_banco=args.limpar_banco,
        )
    except Exception as exc:
        _salvar_resumo_coleta({
            "status": "erro",
            "inicio_brt": datetime.now(BRASILIA_TZ).strftime("%d/%m/%Y %H:%M:%S (BRT)"),
            "fim_brt": datetime.now(BRASILIA_TZ).strftime("%d/%m/%Y %H:%M:%S (BRT)"),
            "duracao_s": 0.0,
            "novos_jogos": 0,
            "novos_clubes": 0,
            "novos_jogadores": 0,
            "total_jogos_banco": None,
            "falhas_count": 1,
            "jogos_inseridos": [],
            "erro": f"{type(exc).__name__}: {exc}",
        })
        raise
    finally:
        if os.name == "nt":
            try:
                import winsound

                # Bipe de 1000 Hz por 500 ms
                winsound.Beep(1000, 500)
            except Exception:
                pass