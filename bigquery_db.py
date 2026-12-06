"""Camada de acesso direto ao BigQuery (REST API v2 + Batch Load NDJSON compactado).

Projetada para funcionar 100% no BigQuery Sandbox (gratuito, sem billing, onde DML
INSERT/UPDATE/DELETE e streaming inserts são bloqueados) sem exigir pacotes externos
além da biblioteca padrão do Python e do CLI `gcloud` autenticado.

Estrutura do dataset `futebol` (projeto `futebol-515411`, região `southamerica-east1`):
  - continentes              (dimensão de referência)
  - paises                   (dimensão de referência)
  - campeonatos              (dimensão com `divisao` logo após `pais`)
  - clubes                   (dimensão de clubes - IDs Sofascore)
  - jogadores                (dimensão de jogadores - IDs Sofascore)
  - jogos                    (partidas com `pais` e `divisao` logo após `pais`)
  - tecnicos                 (técnicos por partida)
  - estatisticas_coletivas   (estatísticas coletivas por período)
  - estatisticas_jogadores   (estatísticas individuais por partida)
  - finalizacoes             (shotmap / finalizações por partida)
"""
from __future__ import annotations

import argparse
import gzip
import json
import logging
import os
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

try:
    import httpx
except ImportError:
    httpx = None

logger = logging.getLogger("bigquery_db")

DIR = Path(__file__).resolve().parent
BRASILIA_TZ = timezone(timedelta(hours=-3))
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

DEFAULT_PROJECT_ID = "futebol-515411"
DEFAULT_DATASET_ID = "futebol"
DEFAULT_LOCATION = "southamerica-east1"
DEFAULT_ACCOUNT = "stefanobrunofaria@gmail.com"


def _carregar_env_local(caminho_env: Path | None = None) -> None:
    """Carrega variáveis de .env sem sobrescrever variáveis já definidas no ambiente."""
    env_path = caminho_env or (DIR / ".env")
    if not env_path.is_file():
        return
    try:
        for linha in env_path.read_text(encoding="utf-8").splitlines():
            linha = linha.strip()
            if not linha or linha.startswith("#") or "=" not in linha:
                continue
            chave, valor = linha.split("=", 1)
            chave = chave.strip()
            valor = valor.strip().strip('"').strip("'")
            if chave and chave not in os.environ:
                os.environ[chave] = valor
    except OSError:
        pass


_carregar_env_local()


def agora_brasilia_str() -> str:
    return datetime.now(BRASILIA_TZ).strftime("%Y-%m-%d %H:%M:%S")


# =============================================================================
# DADOS DE REFERÊNCIA: CONTINENTES E PAÍSES (PT-BR)
# =============================================================================

CONTINENTES_SEED: list[tuple[int, str]] = [
    (1, "Europa"),
    (2, "Ásia"),
    (3, "África"),
    (4, "América do Sul"),
    (5, "América do Norte"),
    (6, "América Central"),
    (7, "Oceania"),
    (8, "Internacional"),
]

# Formato: (id, continente_id, nome_pt_br)
PAISES_SEED: list[tuple[int, int, str]] = [
    (1, 2, "Afeganistão"),
    (2, 1, "Albânia"),
    (3, 1, "Alemanha"),
    (4, 1, "Andorra"),
    (5, 3, "Angola"),
    (6, 6, "Antígua e Barbuda"),
    (7, 4, "Argentina"),
    (8, 3, "Argélia"),
    (9, 2, "Armênia"),
    (10, 6, "Aruba"),
    (11, 2, "Arábia Saudita"),
    (12, 7, "Austrália"),
    (13, 2, "Azerbaijão"),
    (14, 6, "Bahamas"),
    (15, 2, "Bahrein"),
    (16, 2, "Bangladesh"),
    (17, 6, "Barbados"),
    (18, 6, "Belize"),
    (19, 3, "Benin"),
    (20, 5, "Bermudas"),
    (21, 1, "Bielorrússia"),
    (22, 4, "Bolívia"),
    (23, 3, "Botsuana"),
    (24, 4, "Brasil"),
    (25, 2, "Brunei"),
    (26, 1, "Bulgária"),
    (27, 3, "Burkina Faso"),
    (28, 3, "Burundi"),
    (29, 2, "Butão"),
    (30, 1, "Bélgica"),
    (31, 1, "Bósnia e Herzegovina"),
    (32, 3, "Cabo Verde"),
    (33, 3, "Camarões"),
    (34, 2, "Camboja"),
    (35, 5, "Canadá"),
    (36, 2, "Catar"),
    (37, 2, "Cazaquistão"),
    (38, 3, "Chade"),
    (39, 4, "Chile"),
    (40, 2, "China"),
    (41, 1, "Chipre"),
    (42, 4, "Colômbia"),
    (43, 3, "Comores"),
    (44, 3, "Congo"),
    (45, 2, "Coreia do Norte"),
    (46, 2, "Coreia do Sul"),
    (47, 6, "Costa Rica"),
    (48, 3, "Costa do Marfim"),
    (49, 1, "Croácia"),
    (50, 6, "Cuba"),
    (51, 6, "Curaçao"),
    (52, 1, "Dinamarca"),
    (53, 3, "Djibuti"),
    (54, 6, "Dominica"),
    (55, 3, "Egito"),
    (56, 6, "El Salvador"),
    (57, 2, "Emirados Árabes Unidos"),
    (58, 4, "Equador"),
    (59, 3, "Eritreia"),
    (60, 1, "Escócia"),
    (61, 1, "Eslováquia"),
    (62, 1, "Eslovênia"),
    (63, 1, "Espanha"),
    (64, 3, "Essuatíni"),
    (65, 5, "Estados Unidos"),
    (66, 1, "Estônia"),
    (67, 3, "Etiópia"),
    (68, 7, "Fiji"),
    (69, 2, "Filipinas"),
    (70, 1, "Finlândia"),
    (71, 1, "França"),
    (72, 3, "Gabão"),
    (73, 3, "Gana"),
    (74, 1, "Geórgia"),
    (75, 1, "Gibraltar"),
    (76, 6, "Granada"),
    (77, 5, "Groenlândia"),
    (78, 1, "Grécia"),
    (79, 6, "Guadalupe"),
    (80, 7, "Guam"),
    (81, 6, "Guatemala"),
    (82, 4, "Guiana"),
    (83, 4, "Guiana Francesa"),
    (84, 3, "Guiné"),
    (85, 3, "Guiné Equatorial"),
    (86, 3, "Guiné-Bissau"),
    (87, 3, "Gâmbia"),
    (88, 6, "Haiti"),
    (89, 1, "Holanda"),
    (90, 6, "Honduras"),
    (91, 2, "Hong Kong"),
    (92, 1, "Hungria"),
    (93, 6, "Ilhas Cayman"),
    (94, 7, "Ilhas Cook"),
    (95, 1, "Ilhas Faroé"),
    (96, 7, "Ilhas Marianas do Norte"),
    (97, 7, "Ilhas Marshall"),
    (98, 7, "Ilhas Salomão"),
    (99, 6, "Ilhas Turks e Caicos"),
    (100, 6, "Ilhas Virgens Americanas"),
    (101, 6, "Ilhas Virgens Britânicas"),
    (102, 2, "Indonésia"),
    (103, 1, "Inglaterra"),
    (104, 2, "Iraque"),
    (105, 1, "Irlanda"),
    (106, 1, "Irlanda do Norte"),
    (107, 2, "Irã"),
    (108, 1, "Islândia"),
    (109, 2, "Israel"),
    (110, 1, "Itália"),
    (111, 2, "Iêmen"),
    (112, 6, "Jamaica"),
    (113, 2, "Japão"),
    (114, 2, "Jordânia"),
    (115, 7, "Kiribati"),
    (116, 1, "Kosovo"),
    (117, 2, "Kuwait"),
    (118, 2, "Laos"),
    (119, 3, "Lesoto"),
    (120, 1, "Letônia"),
    (121, 3, "Libéria"),
    (122, 1, "Liechtenstein"),
    (123, 1, "Lituânia"),
    (124, 1, "Luxemburgo"),
    (125, 2, "Líbano"),
    (126, 3, "Líbia"),
    (127, 2, "Macau"),
    (128, 1, "Macedônia do Norte"),
    (129, 3, "Madagascar"),
    (130, 3, "Malaui"),
    (131, 2, "Maldivas"),
    (132, 3, "Mali"),
    (133, 1, "Malta"),
    (134, 2, "Malásia"),
    (135, 3, "Marrocos"),
    (136, 6, "Martinica"),
    (137, 3, "Mauritânia"),
    (138, 3, "Maurício"),
    (139, 2, "Mianmar"),
    (140, 7, "Micronésia"),
    (141, 1, "Moldávia"),
    (142, 2, "Mongólia"),
    (143, 1, "Montenegro"),
    (144, 6, "Montserrat"),
    (145, 3, "Moçambique"),
    (146, 5, "México"),
    (147, 1, "Mônaco"),
    (148, 3, "Namíbia"),
    (149, 7, "Nauru"),
    (150, 2, "Nepal"),
    (151, 6, "Nicarágua"),
    (152, 3, "Nigéria"),
    (153, 1, "Noruega"),
    (154, 7, "Nova Caledônia"),
    (155, 7, "Nova Zelândia"),
    (156, 3, "Níger"),
    (157, 2, "Omã"),
    (158, 7, "Palau"),
    (159, 2, "Palestina"),
    (160, 6, "Panamá"),
    (161, 7, "Papua-Nova Guiné"),
    (162, 2, "Paquistão"),
    (163, 4, "Paraguai"),
    (164, 1, "País de Gales"),
    (165, 4, "Peru"),
    (166, 7, "Polinésia Francesa"),
    (167, 1, "Polônia"),
    (168, 6, "Porto Rico"),
    (169, 1, "Portugal"),
    (170, 2, "Quirguistão"),
    (171, 3, "Quênia"),
    (172, 1, "Reino Unido"),
    (173, 3, "República Centro-Africana"),
    (174, 3, "República Democrática do Congo"),
    (175, 6, "República Dominicana"),
    (176, 1, "República Tcheca"),
    (177, 3, "Reunião"),
    (178, 1, "Romênia"),
    (179, 3, "Ruanda"),
    (180, 1, "Rússia"),
    (181, 7, "Samoa"),
    (182, 7, "Samoa Americana"),
    (183, 1, "San Marino"),
    (184, 6, "Santa Lúcia"),
    (185, 3, "Seicheles"),
    (186, 3, "Senegal"),
    (187, 3, "Serra Leoa"),
    (188, 2, "Singapura"),
    (189, 3, "Somália"),
    (190, 2, "Sri Lanka"),
    (191, 3, "Sudão"),
    (192, 3, "Sudão do Sul"),
    (193, 4, "Suriname"),
    (194, 1, "Suécia"),
    (195, 1, "Suíça"),
    (196, 6, "São Cristóvão e Névis"),
    (197, 6, "São Martinho"),
    (198, 3, "São Tomé e Príncipe"),
    (199, 6, "São Vicente e Granadinas"),
    (200, 1, "Sérvia"),
    (201, 2, "Síria"),
    (202, 2, "Tailândia"),
    (203, 2, "Taiwan"),
    (204, 2, "Tajiquistão"),
    (205, 3, "Tanzânia"),
    (206, 2, "Timor-Leste"),
    (207, 3, "Togo"),
    (208, 7, "Tonga"),
    (209, 6, "Trinidad e Tobago"),
    (210, 3, "Tunísia"),
    (211, 2, "Turcomenistão"),
    (212, 1, "Turquia"),
    (213, 7, "Tuvalu"),
    (214, 1, "Ucrânia"),
    (215, 3, "Uganda"),
    (216, 4, "Uruguai"),
    (217, 2, "Uzbequistão"),
    (218, 7, "Vanuatu"),
    (219, 1, "Vaticano"),
    (220, 4, "Venezuela"),
    (221, 2, "Vietnã"),
    (222, 3, "Zimbábue"),
    (223, 3, "Zâmbia"),
    (224, 3, "África do Sul"),
    (225, 1, "Áustria"),
    (226, 2, "Índia"),
    (227, 6, "Bonaire"),
    (228, 3, "Mayotte"),
]

MAPA_CONTINENTES_POR_ID: dict[int, str] = dict(CONTINENTES_SEED)
MAPA_PAISES_INFO: dict[str, tuple[int, int, str]] = {
    nome.lower(): (pid, cid, MAPA_CONTINENTES_POR_ID[cid])
    for pid, cid, nome in PAISES_SEED
}


def resolver_pais_referencia(nome_pais: str | None) -> tuple[int | None, str | None]:
    """Retorna (pais_id, continente) para um nome de país em PT-BR."""
    if not nome_pais:
        return None, None
    chave = str(nome_pais).strip().lower()
    info = MAPA_PAISES_INFO.get(chave)
    if info:
        return info[0], info[2]
    return None, None


# =============================================================================
# SCHEMAS OFICIAIS DAS TABELAS NO BIGQUERY
# =============================================================================

def _f(name: str, field_type: str, mode: str = "NULLABLE") -> dict[str, str]:
    return {"name": name, "type": field_type, "mode": mode}


SCHEMAS_TABELAS: dict[str, list[dict[str, str]]] = {
    "continentes": [
        _f("id", "INT64", "REQUIRED"),
        _f("nome", "STRING", "REQUIRED"),
        _f("cadastrado_em", "DATETIME"),
    ],
    "paises": [
        _f("id", "INT64", "REQUIRED"),
        _f("continente_id", "INT64"),
        _f("continente", "STRING"),
        _f("nome", "STRING", "REQUIRED"),
        _f("cadastrado_em", "DATETIME"),
    ],
    "campeonatos": [
        _f("id_campeonato", "INT64", "REQUIRED"),
        _f("campeonato", "STRING", "REQUIRED"),
        _f("pais_id", "INT64"),
        _f("pais", "STRING"),
        _f("divisao", "INT64"),
        _f("continente", "STRING"),
        _f("link_base", "STRING"),
        _f("cadastrado_em", "DATETIME"),
    ],
    "clubes": [
        _f("id_clube", "INT64", "REQUIRED"),
        _f("clube", "STRING"),
        _f("pais", "STRING"),
        _f("url_escudo", "STRING"),
        _f("cadastrado_em", "DATETIME"),
    ],
    "jogadores": [
        _f("id_jogador", "INT64", "REQUIRED"),
        _f("nome_jogador", "STRING"),
        _f("nacionalidade", "STRING"),
        _f("data_nascimento", "DATE"),
        _f("url_foto", "STRING"),
        _f("cadastrado_em", "DATETIME"),
    ],
    "jogos": [
        _f("id_jogo", "INT64", "REQUIRED"),
        _f("data_partida", "DATE"),
        _f("hora_brasilia", "STRING"),
        _f("timestamp_inicio", "INT64"),
        _f("id_campeonato", "INT64"),
        _f("campeonato", "STRING"),
        _f("pais", "STRING"),
        _f("divisao", "INT64"),
        _f("id_temporada", "INT64"),
        _f("temporada", "STRING"),
        _f("fase_rodada", "STRING"),
        _f("id_mandante", "INT64"),
        _f("mandante", "STRING"),
        _f("formacao_mandante", "STRING"),
        _f("gols_mandante", "INT64"),
        _f("gols_mandante_1t", "INT64"),
        _f("gols_mandante_2t", "INT64"),
        _f("gols_mandante_prorrogacao", "INT64"),
        _f("gols_mandante_penaltis", "INT64"),
        _f("id_visitante", "INT64"),
        _f("visitante", "STRING"),
        _f("formacao_visitante", "STRING"),
        _f("gols_visitante", "INT64"),
        _f("gols_visitante_1t", "INT64"),
        _f("gols_visitante_2t", "INT64"),
        _f("gols_visitante_prorrogacao", "INT64"),
        _f("gols_visitante_penaltis", "INT64"),
        _f("estadio", "STRING"),
        _f("arbitro", "STRING"),
        _f("cadastrado_em", "DATETIME"),
    ],
    "tecnicos": [
        _f("id_jogo", "INT64", "REQUIRED"),
        _f("data_partida", "DATE"),
        _f("campeonato", "STRING"),
        _f("temporada", "STRING"),
        _f("mando", "STRING"),
        _f("id_clube", "INT64"),
        _f("clube", "STRING"),
        _f("id_tecnico", "INT64"),
        _f("nome_tecnico", "STRING"),
        _f("cadastrado_em", "DATETIME"),
    ],
    "estatisticas_coletivas": [
        _f("id_jogo", "INT64", "REQUIRED"),
        _f("data_partida", "DATE"),
        _f("campeonato", "STRING"),
        _f("temporada", "STRING"),
        _f("mando", "STRING"),
        _f("id_clube", "INT64"),
        _f("clube", "STRING"),
        _f("periodo", "STRING"),
        # 1. Rating e Dados físicos
        _f("rating", "FLOAT64"),
        _f("distancia_percorrida_km", "FLOAT64"),
        _f("sprints", "INT64"),
        # 2. Dados gerais
        _f("posse_bola_pct", "FLOAT64"),
        _f("total_passes", "INT64"),
        _f("passes_certos", "INT64"),
        _f("passes_proprio_campo", "INT64"),
        _f("passes_campo_adversario", "INT64"),
        _f("bolas_longas_certas", "INT64"),
        _f("total_bolas_longas", "INT64"),
        _f("duelos_ganhos_pct", "FLOAT64"),
        _f("duelos_terrestres_ganhos", "INT64"),
        _f("total_duelos_terrestres", "INT64"),
        _f("duelos_aereos_ganhos", "INT64"),
        _f("total_duelos_aereos", "INT64"),
        _f("arremessos_laterais", "INT64"),
        _f("faltas_cometidas", "INT64"),
        _f("tiros_livres", "INT64"),
        _f("cartoes_amarelos", "INT64"),
        _f("cartoes_vermelhos", "INT64"),
        # 3. Dados ofensivos
        _f("xg", "FLOAT64"),
        _f("xgot", "FLOAT64"),
        _f("xg_bola_rolando", "FLOAT64"),
        _f("xg_bola_parada", "FLOAT64"),
        _f("xg_sem_penaltis", "FLOAT64"),
        _f("total_finalizacoes", "INT64"),
        _f("finalizacoes_no_gol", "INT64"),
        _f("finalizacoes_fora", "INT64"),
        _f("finalizacoes_bloqueadas", "INT64"),
        _f("bolas_na_trave", "INT64"),
        _f("finalizacoes_dentro_area", "INT64"),
        _f("finalizacoes_fora_area", "INT64"),
        _f("grandes_chances_criadas", "INT64"),
        _f("grandes_chances_convertidas", "INT64"),
        _f("grandes_chances_perdidas", "INT64"),
        _f("escanteios", "INT64"),
        _f("entradas_terco_final", "INT64"),
        _f("passes_terco_final_certos", "INT64"),
        _f("total_passes_terco_final", "INT64"),
        _f("toques_area_adversaria", "INT64"),
        _f("passes_profundidade_certos", "INT64"),
        _f("cruzamentos_certos", "INT64"),
        _f("total_cruzamentos", "INT64"),
        _f("dribles_certos", "INT64"),
        _f("total_dribles", "INT64"),
        _f("faltas_sofridas_terco_final", "INT64"),
        _f("impedimentos", "INT64"),
        _f("desarmado", "INT64"),
        # 4. Dados defensivos
        _f("desarmes", "INT64"),
        _f("desarmes_ganhos", "INT64"),
        _f("desarmes_ganhos_pct", "FLOAT64"),
        _f("interceptacoes", "INT64"),
        _f("recuperacoes_bola", "INT64"),
        _f("cortes", "INT64"),
        _f("erros_finalizacao", "INT64"),
        _f("erros_gol", "INT64"),
        _f("defesas_goleiro", "INT64"),
        _f("grandes_defesas", "INT64"),
        _f("gols_evitados", "FLOAT64"),
        _f("penaltis_defendidos", "INT64"),
        _f("saidas_alto_seguras", "INT64"),
        _f("socos_bola", "INT64"),
        _f("tiros_de_meta", "INT64"),
        _f("cadastrado_em", "DATETIME"),
    ],
    "estatisticas_jogadores": [
        # Identificação e metadados na partida
        _f("id_jogo", "INT64", "REQUIRED"),
        _f("data_partida", "DATE"),
        _f("campeonato", "STRING"),
        _f("temporada", "STRING"),
        _f("mando", "STRING"),
        _f("id_clube", "INT64"),
        _f("clube", "STRING"),
        _f("id_jogador", "INT64"),
        _f("nome_jogador", "STRING"),
        _f("camisa", "INT64"),
        _f("posicao", "STRING"),
        _f("titular", "STRING"),
        _f("capitao", "STRING"),
        _f("data_nascimento", "DATE"),
        _f("idade_na_partida", "FLOAT64"),
        _f("altura_cm", "INT64"),
        _f("nacionalidade", "STRING"),
        _f("valor_mercado_estimado", "INT64"),
        _f("moeda_mercado", "STRING"),
        # Principais / Resumo
        _f("minutos_jogados", "INT64"),
        _f("rating", "FLOAT64"),
        _f("distancia_percorrida_km", "FLOAT64"),
        _f("sprints", "INT64"),
        _f("acoes_com_bola", "INT64"),
        _f("perdas_posse", "INT64"),
        _f("faltas_sofridas", "INT64"),
        _f("faltas_cometidas", "INT64"),
        _f("impedimentos", "INT64"),
        _f("desarmado", "INT64"),
        _f("dominios_mal_sucedidos", "INT64"),
        _f("penaltis_sofridos", "INT64"),
        _f("penaltis_cometidos", "INT64"),
        _f("gols_contra", "INT64"),
        # Finalização
        _f("gols", "INT64"),
        _f("xg", "FLOAT64"),
        _f("xgot", "FLOAT64"),
        _f("assistencias", "INT64"),
        _f("xa", "FLOAT64"),
        _f("total_finalizacoes", "INT64"),
        _f("finalizacoes_no_gol", "INT64"),
        _f("finalizacoes_fora", "INT64"),
        _f("finalizacoes_bloqueadas", "INT64"),
        _f("bolas_na_trave", "INT64"),
        _f("grandes_chances_criadas", "INT64"),
        _f("grandes_chances_perdidas", "INT64"),
        _f("penaltis_perdidos", "INT64"),
        _f("gols_penalti", "INT64"),
        _f("penaltis_disputa_convertidos", "INT64"),
        _f("penaltis_disputa_perdidos", "INT64"),
        _f("valor_finalizacao", "FLOAT64"),
        # Passes
        _f("total_passes", "INT64"),
        _f("passes_certos", "INT64"),
        _f("passes_decisivos", "INT64"),
        _f("total_cruzamentos", "INT64"),
        _f("cruzamentos_certos", "INT64"),
        _f("total_bolas_longas", "INT64"),
        _f("bolas_longas_certas", "INT64"),
        _f("total_passes_proprio_campo", "INT64"),
        _f("passes_proprio_campo_certos", "INT64"),
        _f("total_passes_campo_adversario", "INT64"),
        _f("passes_campo_adversario_certos", "INT64"),
        _f("total_passes_terco_final", "INT64"),
        _f("passes_terco_final_certos", "INT64"),
        _f("total_lancamentos", "INT64"),
        _f("lancamentos_certos", "INT64"),
        _f("passes_profundidade_certos", "INT64"),
        _f("valor_passe", "FLOAT64"),
        # Dribles, Conduções e Duelos
        _f("dribles_tentados", "INT64"),
        _f("dribles_certos", "INT64"),
        _f("conducoes_bola", "INT64"),
        _f("conducoes_progressivas", "INT64"),
        _f("distancia_conducoes_m", "FLOAT64"),
        _f("distancia_conducoes_progressivas_m", "FLOAT64"),
        _f("maior_progressao_conducao_m", "FLOAT64"),
        _f("progressao_total_m", "FLOAT64"),
        _f("duelos_terrestres_ganhos", "INT64"),
        _f("duelos_terrestres_perdidos", "INT64"),
        _f("duelos_aereos_ganhos", "INT64"),
        _f("duelos_aereos_perdidos", "INT64"),
        _f("dribles_sofridos", "INT64"),
        _f("valor_drible", "FLOAT64"),
        # Defesa
        _f("total_desarmes", "INT64"),
        _f("desarmes_ganhos", "INT64"),
        _f("interceptacoes", "INT64"),
        _f("cortes", "INT64"),
        _f("bloqueios_defensivos", "INT64"),
        _f("recuperacoes_bola", "INT64"),
        _f("desarme_ultimo_homem", "INT64"),
        _f("cortes_em_cima_linha", "INT64"),
        _f("erros_finalizacao", "INT64"),
        _f("erros_gol", "INT64"),
        _f("valor_defensivo", "FLOAT64"),
        # Goleiro
        _f("defesas_goleiro", "INT64"),
        _f("defesas_dentro_area", "INT64"),
        _f("socos_bola", "INT64"),
        _f("total_saidas_gol", "INT64"),
        _f("saidas_gol_certas", "INT64"),
        _f("saidas_alto_seguras", "INT64"),
        _f("cruzamentos_nao_interceptados", "INT64"),
        _f("total_acoes_goleiro_libero", "INT64"),
        _f("acoes_goleiro_libero_certas", "INT64"),
        _f("gols_evitados", "FLOAT64"),
        _f("gols_sofridos", "INT64"),
        _f("penaltis_enfrentados", "INT64"),
        _f("penaltis_defendidos", "INT64"),
        _f("penaltis_disputa_defendidos", "INT64"),
        _f("valor_defesas_goleiro", "FLOAT64"),
        _f("valor_goleiro", "FLOAT64"),
        # Físico
        _f("velocidade_maxima_kmh", "FLOAT64"),
        _f("velocidade_media_kmh", "FLOAT64"),
        _f("distancia_caminhando_km", "FLOAT64"),
        _f("distancia_trotando_km", "FLOAT64"),
        _f("distancia_correndo_km", "FLOAT64"),
        _f("distancia_alta_velocidade_km", "FLOAT64"),
        _f("distancia_sprint_km", "FLOAT64"),
        _f("corridas_alta_intensidade", "INT64"),
        _f("cadastrado_em", "DATETIME"),
    ],
    "finalizacoes": [
        _f("id_jogo", "INT64", "REQUIRED"),
        _f("id_finalizacao", "INT64"),
        _f("data_partida", "DATE"),
        _f("campeonato", "STRING"),
        _f("temporada", "STRING"),
        _f("mando", "STRING"),
        _f("id_clube", "INT64"),
        _f("clube", "STRING"),
        _f("id_jogador", "INT64"),
        _f("nome_jogador", "STRING"),
        _f("minuto", "INT64"),
        _f("acrescimo", "INT64"),
        _f("segundos_jogo", "INT64"),
        _f("desfecho", "STRING"),
        _f("tipo_gol", "STRING"),
        _f("situacao", "STRING"),
        _f("parte_do_corpo", "STRING"),
        _f("regiao_no_gol", "STRING"),
        _f("xg", "FLOAT64"),
        _f("xgot", "FLOAT64"),
        _f("coord_jogador_x", "FLOAT64"),
        _f("coord_jogador_y", "FLOAT64"),
        _f("coord_jogador_z", "FLOAT64"),
        _f("coord_gol_y", "FLOAT64"),
        _f("coord_gol_z", "FLOAT64"),
        _f("trajetoria_inicio_x", "FLOAT64"),
        _f("trajetoria_inicio_y", "FLOAT64"),
        _f("trajetoria_fim_x", "FLOAT64"),
        _f("trajetoria_fim_y", "FLOAT64"),
        _f("cadastrado_em", "DATETIME"),
    ],
}

ORDEM_TABELAS: tuple[str, ...] = tuple(SCHEMAS_TABELAS.keys())
TABELAS_DADOS: tuple[str, ...] = (
    "campeonatos",
    "clubes",
    "jogadores",
    "jogos",
    "tecnicos",
    "estatisticas_coletivas",
    "estatisticas_jogadores",
    "finalizacoes",
)


def _coagir_valor(valor: Any, bq_type: str) -> Any:
    if valor is None or valor == "":
        return None
    if bq_type == "INT64":
        if isinstance(valor, bool):
            return int(valor)
        if isinstance(valor, int):
            return valor
        try:
            fval = float(valor)
            return int(round(fval))
        except (TypeError, ValueError):
            return None
    if bq_type == "FLOAT64":
        try:
            return float(valor)
        except (TypeError, ValueError):
            return None
    if bq_type == "BOOL":
        if isinstance(valor, bool):
            return valor
        s = str(valor).strip().lower()
        if s in ("true", "1", "sim", "yes"):
            return True
        if s in ("false", "0", "nao", "não", "no"):
            return False
        return None
    if bq_type == "DATE":
        s = str(valor).strip()
        if len(s) >= 10:
            return s[:10]
        return None
    if bq_type == "DATETIME":
        s = str(valor).strip()
        return s or None
    return str(valor)


def sanitizar_linhas_para_schema(
    linhas: list[dict[str, Any]],
    schema_fields: list[dict[str, str]],
    incluir_extras: bool = False,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Garante tipos compatíveis com o schema BigQuery e opcionalmente expande colunas extras."""
    campos = [dict(f) for f in schema_fields]
    mapa_tipos = {f["name"]: f["type"] for f in campos}

    if incluir_extras:
        extras_tipos: dict[str, str] = {}
        for row in linhas:
            for k, v in row.items():
                if k in mapa_tipos or v is None or v == "":
                    continue
                if isinstance(v, bool):
                    t = "BOOL"
                elif isinstance(v, int):
                    t = "INT64"
                elif isinstance(v, float):
                    t = "FLOAT64"
                else:
                    t = "STRING"
                atual = extras_tipos.get(k)
                if atual is None:
                    extras_tipos[k] = t
                elif atual != t:
                    if {atual, t} == {"INT64", "FLOAT64"}:
                        extras_tipos[k] = "FLOAT64"
                    else:
                        extras_tipos[k] = "STRING"
        for k, t in extras_tipos.items():
            campos.append(_f(k, t))
            mapa_tipos[k] = t

    sanitizadas: list[dict[str, Any]] = []
    for row in linhas:
        obj: dict[str, Any] = {}
        for nome_col, bq_type in mapa_tipos.items():
            if nome_col in row:
                val = _coagir_valor(row[nome_col], bq_type)
                if val is not None:
                    obj[nome_col] = val
        sanitizadas.append(obj)
    return sanitizadas, campos


# =============================================================================
# CLIENTE BIGQUERY REST API V2 (STDLIB + GCLOUD TOKEN)
# =============================================================================

def localizar_gcloud() -> str:
    for nome in ("gcloud.cmd", "gcloud"):
        achado = shutil.which(nome)
        if achado:
            return achado
    candidatos = [
        Path.home() / "google-cloud-sdk" / "bin" / "gcloud",
        Path("/snap/bin/gcloud"),
        Path("/usr/local/bin/gcloud"),
        Path("/usr/bin/gcloud"),
        Path.home() / r"AppData\Local\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd",
        Path(r"C:\Program Files (x86)\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd"),
        Path(r"C:\Program Files\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd"),
    ]
    for c in candidatos:
        if c.is_file():
            return str(c)
    raise FileNotFoundError(
        "CLI 'gcloud' (Google Cloud SDK) não encontrada. Instale o Google Cloud SDK e autentique."
    )


class BigQueryClient:
    BASE_API = "https://bigquery.googleapis.com/bigquery/v2"
    UPLOAD_API = "https://bigquery.googleapis.com/upload/bigquery/v2"

    def __init__(
        self,
        project_id: str | None = None,
        dataset_id: str | None = None,
        location: str | None = None,
        account: str | None = None,
    ):
        self.project_id = project_id or os.environ.get("BQ_PROJECT_ID") or DEFAULT_PROJECT_ID
        self.dataset_id = dataset_id or os.environ.get("BQ_DATASET") or DEFAULT_DATASET_ID
        self.location = location or os.environ.get("BQ_LOCATION") or DEFAULT_LOCATION
        self.account = account if account is not None else os.environ.get("BQ_ACCOUNT", DEFAULT_ACCOUNT)
        self.gcloud_bin = localizar_gcloud()
        self._token: str | None = None
        self._token_ts: float = 0.0
        self._token_lock = threading.Lock()
        self._http = (
            httpx.Client(
                http2=False,
                timeout=httpx.Timeout(120.0, connect=15.0),
                limits=httpx.Limits(max_connections=20, max_keepalive_connections=12),
            )
            if httpx is not None
            else None
        )

    def _obter_token(self, forcar: bool = False) -> str:
        with self._token_lock:
            agora = time.monotonic()
            if not forcar and self._token and (agora - self._token_ts) < 2400:
                return self._token
            cmd = [self.gcloud_bin, "auth", "print-access-token"]
            if self.account:
                cmd.append(f"--account={self.account}")
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=45,
                creationflags=_NO_WINDOW,
            )
            if res.returncode != 0 or not res.stdout.strip():
                conta_txt = f" {self.account}" if self.account else ""
                raise RuntimeError(
                    f"Falha ao obter token do Google Cloud ({self.account or 'conta padrão'}).\n"
                    f"Rode no terminal: gcloud auth login{conta_txt}\n"
                    f"Detalhe: {res.stderr.strip() or res.stdout.strip()}"
                )
            self._token = res.stdout.strip()
            self._token_ts = agora
            return self._token

    def _request(
        self,
        method: str,
        url: str,
        body: bytes | None = None,
        content_type: str = "application/json; charset=UTF-8",
        timeout: int = 120,
        allow_404: bool = False,
    ) -> dict[str, Any] | None:
        for tentativa in range(1, 4):
            token = self._obter_token(forcar=(tentativa > 1))
            headers = {"Authorization": f"Bearer {token}"}
            if body is not None:
                headers["Content-Type"] = content_type

            if self._http is not None:
                try:
                    resp = self._http.request(
                        method, url, content=body, headers=headers, timeout=float(timeout)
                    )
                    if resp.status_code == 404 and allow_404:
                        return None
                    if resp.status_code == 401 and tentativa < 3:
                        continue
                    if resp.status_code in (429, 500, 502, 503, 504) and tentativa < 3:
                        time.sleep(1.5 * tentativa)
                        continue
                    if resp.status_code >= 400:
                        raise RuntimeError(f"BigQuery HTTP {resp.status_code} em {method} {url}: {resp.text}")
                    txt = resp.text
                    return json.loads(txt) if txt.strip() else {}
                except httpx.HTTPError as exc:
                    if tentativa < 3:
                        time.sleep(1.5 * tentativa)
                        continue
                    raise RuntimeError(f"Erro de rede ao acessar BigQuery ({url}): {exc}") from exc

            req = urllib.request.Request(url, data=body, headers=headers, method=method)
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    raw = resp.read().decode("utf-8")
                    return json.loads(raw) if raw.strip() else {}
            except urllib.error.HTTPError as exc:
                err_body = exc.read().decode("utf-8", errors="replace")
                if exc.code == 404 and allow_404:
                    return None
                if exc.code == 401 and tentativa < 3:
                    continue
                if exc.code in (429, 500, 502, 503, 504) and tentativa < 3:
                    time.sleep(2.0 * tentativa)
                    continue
                raise RuntimeError(f"BigQuery HTTP {exc.code} em {method} {url}: {err_body}") from exc
            except urllib.error.URLError as exc:
                if tentativa < 3:
                    time.sleep(2.0 * tentativa)
                    continue
                raise RuntimeError(f"Erro de rede ao acessar BigQuery ({url}): {exc}") from exc
        return None

    # -------------------------------------------------------------------------
    # Datasets e Tabelas
    # -------------------------------------------------------------------------

    def listar_datasets(self) -> list[str]:
        url = f"{self.BASE_API}/projects/{self.project_id}/datasets?all=true&maxResults=200"
        data = self._request("GET", url) or {}
        return [d["datasetReference"]["datasetId"] for d in data.get("datasets", [])]

    def apagar_dataset(self, dataset_id: str, delete_contents: bool = True) -> None:
        qs = "?deleteContents=true" if delete_contents else ""
        url = f"{self.BASE_API}/projects/{self.project_id}/datasets/{dataset_id}{qs}"
        self._request("DELETE", url, allow_404=True)

    def garantir_dataset(self, dataset_id: str | None = None) -> None:
        ds = dataset_id or self.dataset_id
        url_get = f"{self.BASE_API}/projects/{self.project_id}/datasets/{ds}"
        if self._request("GET", url_get, allow_404=True) is not None:
            return
        payload = {
            "datasetReference": {"projectId": self.project_id, "datasetId": ds},
            "location": self.location,
            "description": "Base analítica de futebol (Sofascore) - ScoutMatch",
        }
        url_post = f"{self.BASE_API}/projects/{self.project_id}/datasets"
        self._request("POST", url_post, body=json.dumps(payload).encode("utf-8"))
        logger.info("Dataset BigQuery criado: %s.%s (%s)", self.project_id, ds, self.location)

    def obter_tabela(self, table_id: str, dataset_id: str | None = None) -> dict[str, Any] | None:
        ds = dataset_id or self.dataset_id
        url = f"{self.BASE_API}/projects/{self.project_id}/datasets/{ds}/tables/{table_id}"
        return self._request("GET", url, allow_404=True)

    def apagar_tabela(self, table_id: str, dataset_id: str | None = None) -> None:
        ds = dataset_id or self.dataset_id
        url = f"{self.BASE_API}/projects/{self.project_id}/datasets/{ds}/tables/{table_id}"
        self._request("DELETE", url, allow_404=True)

    def criar_tabela(
        self,
        table_id: str,
        schema_fields: list[dict[str, str]],
        dataset_id: str | None = None,
        recriar: bool = False,
    ) -> None:
        ds = dataset_id or self.dataset_id
        existente = self.obter_tabela(table_id, ds)
        if existente is not None:
            if not recriar:
                return
            self.apagar_tabela(table_id, ds)
        payload = {
            "tableReference": {
                "projectId": self.project_id,
                "datasetId": ds,
                "tableId": table_id,
            },
            "schema": {"fields": schema_fields},
        }
        url = f"{self.BASE_API}/projects/{self.project_id}/datasets/{ds}/tables"
        self._request("POST", url, body=json.dumps(payload).encode("utf-8"))

    # -------------------------------------------------------------------------
    # Queries (SELECT) e Load Jobs (NDJSON Gzipped)
    # -------------------------------------------------------------------------

    def consultar(self, sql: str, timeout_ms: int = 30000) -> list[dict[str, Any]]:
        url = f"{self.BASE_API}/projects/{self.project_id}/queries"
        payload = {
            "query": sql,
            "useLegacySql": False,
            "location": self.location,
            "timeoutMs": timeout_ms,
            "maxResults": 10000,
        }
        resp = self._request("POST", url, body=json.dumps(payload).encode("utf-8")) or {}
        job_id = (resp.get("jobReference") or {}).get("jobId")

        while not resp.get("jobComplete", False):
            time.sleep(0.5)
            qurl = (
                f"{self.BASE_API}/projects/{self.project_id}/queries/{job_id}"
                f"?location={urllib.parse.quote(self.location)}&maxResults=10000"
            )
            resp = self._request("GET", qurl) or {}

        schema_fields = (resp.get("schema") or {}).get("fields") or []
        colunas = [(f["name"], f["type"], f.get("mode", "NULLABLE")) for f in schema_fields]

        def _conv(v: Any, ctype: str) -> Any:
            if v is None:
                return None
            if ctype in ("INTEGER", "INT64"):
                return int(v)
            if ctype in ("FLOAT", "FLOAT64", "NUMERIC", "BIGNUMERIC"):
                return float(v)
            if ctype in ("BOOLEAN", "BOOL"):
                return str(v).lower() == "true"
            return v

        def _decodificar_pagina(rows_raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
            saida = []
            for r in rows_raw:
                vals = r.get("f") or []
                obj: dict[str, Any] = {}
                for (cname, ctype, cmode), cell in zip(colunas, vals):
                    v = cell.get("v")
                    if cmode == "REPEATED":
                        obj[cname] = [_conv(item.get("v"), ctype) for item in (v or [])]
                    else:
                        obj[cname] = _conv(v, ctype)
                saida.append(obj)
            return saida

        resultados = _decodificar_pagina(resp.get("rows") or [])
        page_token = resp.get("pageToken")
        while page_token and job_id:
            qurl = (
                f"{self.BASE_API}/projects/{self.project_id}/queries/{job_id}"
                f"?location={urllib.parse.quote(self.location)}"
                f"&maxResults=10000&pageToken={urllib.parse.quote(page_token)}"
            )
            page = self._request("GET", qurl) or {}
            resultados.extend(_decodificar_pagina(page.get("rows") or []))
            page_token = page.get("pageToken")
        return resultados

    def carregar_ndjson(
        self,
        table_id: str,
        linhas: list[dict[str, Any]],
        *,
        write_disposition: str = "WRITE_APPEND",
        schema_fields: list[dict[str, str]] | None = None,
        permitir_novas_colunas: bool = False,
        dataset_id: str | None = None,
    ) -> int:
        """Executa Batch Load Job (NDJSON compactado em gzip) — 100% gratuito no Sandbox."""
        ds = dataset_id or self.dataset_id
        schema_base = schema_fields or SCHEMAS_TABELAS[table_id]

        if not linhas:
            if write_disposition == "WRITE_TRUNCATE":
                self.criar_tabela(table_id, schema_base, dataset_id=ds, recriar=True)
            return 0

        sanitizadas, campos_finais = sanitizar_linhas_para_schema(
            linhas, schema_base, incluir_extras=permitir_novas_colunas
        )

        ndjson_bytes = "\n".join(
            json.dumps(r, ensure_ascii=False) for r in sanitizadas
        ).encode("utf-8")
        gz_bytes = gzip.compress(ndjson_bytes, compresslevel=5)

        load_cfg: dict[str, Any] = {
            "destinationTable": {
                "projectId": self.project_id,
                "datasetId": ds,
                "tableId": table_id,
            },
            "schema": {"fields": campos_finais},
            "sourceFormat": "NEWLINE_DELIMITED_JSON",
            "writeDisposition": write_disposition,
            "createDisposition": "CREATE_IF_NEEDED",
            "ignoreUnknownValues": True,
        }
        if permitir_novas_colunas and write_disposition == "WRITE_APPEND":
            load_cfg["schemaUpdateOptions"] = ["ALLOW_FIELD_ADDITION"]

        metadata = {
            "configuration": {"load": load_cfg},
            "jobReference": {
                "projectId": self.project_id,
                "location": self.location,
            },
        }

        boundary = f"bq_boundary_{uuid.uuid4().hex}"
        parte_meta = (
            f"--{boundary}\r\n"
            f"Content-Type: application/json; charset=UTF-8\r\n\r\n"
            f"{json.dumps(metadata, ensure_ascii=False)}\r\n"
        ).encode("utf-8")
        parte_dados = (
            f"--{boundary}\r\n"
            f"Content-Type: application/octet-stream\r\n\r\n"
        ).encode("utf-8") + gz_bytes + f"\r\n--{boundary}--\r\n".encode("utf-8")

        corpo = parte_meta + parte_dados
        url = f"{self.UPLOAD_API}/projects/{self.project_id}/jobs?uploadType=multipart"
        job = self._request(
            "POST",
            url,
            body=corpo,
            content_type=f"multipart/related; boundary={boundary}",
            timeout=300,
        ) or {}

        job_id = (job.get("jobReference") or {}).get("jobId")
        if not job_id:
            raise RuntimeError(f"Load job para {ds}.{table_id} não retornou jobId: {job}")

        status = job.get("status") or {}
        while status.get("state") != "DONE":
            time.sleep(0.8)
            poll_url = (
                f"{self.BASE_API}/projects/{self.project_id}/jobs/{job_id}"
                f"?location={urllib.parse.quote(self.location)}"
            )
            job = self._request("GET", poll_url) or {}
            status = job.get("status") or {}

        if status.get("errorResult"):
            erros = status.get("errors") or [status["errorResult"]]
            detalhes = "; ".join(e.get("message", str(e)) for e in erros[:5])
            raise RuntimeError(f"Falha no load BigQuery de {ds}.{table_id}: {detalhes}")

        return len(sanitizadas)

    # -------------------------------------------------------------------------
    # Inicialização, Seed de Referência e Reset
    # -------------------------------------------------------------------------

    def popular_referencias(self, forcar: bool = False) -> tuple[int, int]:
        """Garante que continentes e paises estejam populados."""
        ts = agora_brasilia_str()
        cont_info = self.obter_tabela("continentes")
        pais_info = self.obter_tabela("paises")
        cont_rows = int((cont_info or {}).get("numRows") or 0)
        pais_rows = int((pais_info or {}).get("numRows") or 0)

        n_cont = cont_rows
        n_pais = pais_rows

        if forcar or cont_rows == 0:
            linhas_cont = [
                {"id": cid, "nome": nome, "cadastrado_em": ts}
                for cid, nome in CONTINENTES_SEED
            ]
            n_cont = self.carregar_ndjson(
                "continentes", linhas_cont, write_disposition="WRITE_TRUNCATE"
            )
            logger.info("Tabela %s.continentes populada com %d registros.", self.dataset_id, n_cont)

        if forcar or pais_rows == 0:
            linhas_pais = [
                {
                    "id": pid,
                    "continente_id": cid,
                    "continente": MAPA_CONTINENTES_POR_ID[cid],
                    "nome": nome,
                    "cadastrado_em": ts,
                }
                for pid, cid, nome in PAISES_SEED
            ]
            n_pais = self.carregar_ndjson(
                "paises", linhas_pais, write_disposition="WRITE_TRUNCATE"
            )
            logger.info("Tabela %s.paises populada com %d registros.", self.dataset_id, n_pais)

        return n_cont, n_pais

    def garantir_estrutura(self) -> None:
        """Cria dataset e todas as tabelas que ainda não existam, populando continentes/paises."""
        self.garantir_dataset()
        for tabela in ORDEM_TABELAS:
            self.criar_tabela(tabela, SCHEMAS_TABELAS[tabela], recriar=False)
        self.popular_referencias(forcar=False)

    def limpar_tabelas_dados(self) -> None:
        """Recria vazias todas as tabelas de dados, mantendo continentes e paises."""
        self.garantir_dataset()
        for tabela in TABELAS_DADOS:
            self.criar_tabela(tabela, SCHEMAS_TABELAS[tabela], recriar=True)
        self.popular_referencias(forcar=False)
        logger.info("Tabelas de dados recriadas vazias em %s.%s.", self.project_id, self.dataset_id)

    def resetar_projeto_completo(self) -> dict[str, int]:
        """Apaga TODOS os datasets/tabelas do projeto e recria a nova estrutura limpa."""
        datasets_antigos = self.listar_datasets()
        for ds in datasets_antigos:
            logger.info("Apagando dataset antigo no BigQuery: %s.%s ...", self.project_id, ds)
            self.apagar_dataset(ds, delete_contents=True)

        self.garantir_dataset(self.dataset_id)
        for tabela in ORDEM_TABELAS:
            self.criar_tabela(tabela, SCHEMAS_TABELAS[tabela], recriar=True)
            logger.info("Tabela criada: %s.%s.%s (%d colunas)", self.project_id, self.dataset_id, tabela, len(SCHEMAS_TABELAS[tabela]))

        self.popular_referencias(forcar=True)
        return self.resumo_tabelas()

    def resumo_tabelas(self) -> dict[str, int]:
        resumo: dict[str, int] = {}
        for tabela in ORDEM_TABELAS:
            info = self.obter_tabela(tabela)
            resumo[tabela] = int((info or {}).get("numRows") or 0)
        return resumo

    # -------------------------------------------------------------------------
    # Leitura do Estado Atual para Coleta Incremental sem Duplicatas
    # -------------------------------------------------------------------------

    def carregar_estado_existente(self) -> dict[str, Any]:
        """Lê IDs de jogos e cadastros existentes de campeonatos/clubes/jogadores no BigQuery."""
        self.garantir_estrutura()
        fq = f"`{self.project_id}.{self.dataset_id}`"

        def _ler_se_tiver_linhas(tabela: str, sql: str) -> list[dict[str, Any]]:
            info = self.obter_tabela(tabela)
            if not info or int(info.get("numRows") or 0) == 0:
                return []
            return self.consultar(sql)

        jogos_rows = _ler_se_tiver_linhas(
            "jogos", f"SELECT DISTINCT id_jogo FROM `{self.project_id}.{self.dataset_id}.jogos`"
        )
        ids_jogos = {int(r["id_jogo"]) for r in jogos_rows if r.get("id_jogo") is not None}

        ids_jogos_por_fato: dict[str, set[int]] = {}
        for tab_fato in ("tecnicos", "estatisticas_coletivas", "estatisticas_jogadores", "finalizacoes"):
            rows_f = _ler_se_tiver_linhas(
                tab_fato,
                f"SELECT DISTINCT id_jogo FROM `{self.project_id}.{self.dataset_id}.{tab_fato}`",
            )
            ids_jogos_por_fato[tab_fato] = {
                int(r["id_jogo"]) for r in rows_f if r.get("id_jogo") is not None
            }

        camp_rows = _ler_se_tiver_linhas(
            "campeonatos",
            f"SELECT id_campeonato, campeonato, pais_id, pais, divisao, continente, link_base, "
            f"CAST(cadastrado_em AS STRING) AS cadastrado_em "
            f"FROM `{self.project_id}.{self.dataset_id}.campeonatos`",
        )
        campeonatos_por_id = {
            int(r["id_campeonato"]): r for r in camp_rows if r.get("id_campeonato") is not None
        }

        clubes_rows = _ler_se_tiver_linhas(
            "clubes",
            f"SELECT id_clube, clube, pais, url_escudo, CAST(cadastrado_em AS STRING) AS cadastrado_em "
            f"FROM `{self.project_id}.{self.dataset_id}.clubes`",
        )
        clubes_por_id = {
            int(r["id_clube"]): r for r in clubes_rows if r.get("id_clube") is not None
        }

        jogadores_rows = _ler_se_tiver_linhas(
            "jogadores",
            f"SELECT id_jogador, nome_jogador, nacionalidade, "
            f"CAST(data_nascimento AS STRING) AS data_nascimento, url_foto, "
            f"CAST(cadastrado_em AS STRING) AS cadastrado_em "
            f"FROM `{self.project_id}.{self.dataset_id}.jogadores`",
        )
        jogadores_por_id = {
            int(r["id_jogador"]): r for r in jogadores_rows if r.get("id_jogador") is not None
        }

        logger.info(
            "Estado BigQuery (%s.%s): %d jogo(s) | %d campeonato(s) | %d clube(s) | %d jogador(es).",
            self.project_id,
            self.dataset_id,
            len(ids_jogos),
            len(campeonatos_por_id),
            len(clubes_por_id),
            len(jogadores_por_id),
        )
        return {
            "ids_jogos": ids_jogos,
            "ids_jogos_por_fato": ids_jogos_por_fato,
            "campeonatos": campeonatos_por_id,
            "clubes": clubes_por_id,
            "jogadores": jogadores_por_id,
        }

    def sincronizar_campeonatos(
        self,
        tarefas: list[dict[str, Any]],
        campeonatos_por_id: dict[int, dict[str, Any]],
    ) -> int:
        """Sincroniza os campeonatos de campeonatos.json com a tabela `campeonatos` no BigQuery."""
        ts = agora_brasilia_str()
        novos: list[dict[str, Any]] = []
        houve_atualizacao = False
        vistos: set[int] = set()

        for t in tarefas:
            cid = int(t["id_campeonato"])
            if cid in vistos:
                continue
            vistos.add(cid)
            pais = (t.get("pais") or "").strip() or None
            divisao = int(t.get("divisao") or 1)
            pais_id, continente = resolver_pais_referencia(pais)
            registro = {
                "id_campeonato": cid,
                "campeonato": (t.get("campeonato") or "").strip(),
                "pais_id": pais_id,
                "pais": pais,
                "divisao": divisao,
                "continente": continente,
                "link_base": (t.get("link_base") or "").strip() or None,
                "cadastrado_em": ts,
            }
            if cid not in campeonatos_por_id:
                campeonatos_por_id[cid] = registro
                novos.append(registro)
            else:
                atual = campeonatos_por_id[cid]
                campos_cmp = ("campeonato", "pais_id", "pais", "divisao", "continente", "link_base")
                if any(atual.get(c) != registro.get(c) for c in campos_cmp):
                    registro["cadastrado_em"] = atual.get("cadastrado_em") or ts
                    campeonatos_por_id[cid] = registro
                    houve_atualizacao = True

        if houve_atualizacao:
            todos = sorted(campeonatos_por_id.values(), key=lambda r: int(r["id_campeonato"]))
            self.carregar_ndjson("campeonatos", todos, write_disposition="WRITE_TRUNCATE")
            logger.info("Tabela campeonatos atualizada no BigQuery (%d registros).", len(todos))
            return len(novos)

        if novos:
            self.carregar_ndjson("campeonatos", novos, write_disposition="WRITE_APPEND")
            logger.info("Tabela campeonatos: +%d novo(s) campeonato(s) no BigQuery.", len(novos))
        return len(novos)

    def renomear_jogador(self, id_jogador: int, novo_nome: str) -> dict[str, Any] | None:
        """Atualiza o nome do jogador na dimensão `jogadores` (BigQuery Sandbox via WRITE_TRUNCATE)."""
        nome_limpo = str(novo_nome or "").strip()
        if not nome_limpo:
            raise ValueError("Informe um nome válido para o atleta.")

        rows = self.consultar(
            f"SELECT id_jogador, nome_jogador, nacionalidade, "
            f"CAST(data_nascimento AS STRING) AS data_nascimento, url_foto, "
            f"CAST(cadastrado_em AS STRING) AS cadastrado_em "
            f"FROM `{self.project_id}.{self.dataset_id}.jogadores` "
            f"QUALIFY ROW_NUMBER() OVER (PARTITION BY id_jogador ORDER BY cadastrado_em DESC) = 1"
        )
        encontrado = None
        for r in rows:
            if int(r["id_jogador"]) == int(id_jogador):
                r["nome_jogador"] = nome_limpo
                encontrado = r
                break
        if encontrado is None:
            return None

        rows.sort(key=lambda r: (str(r.get("nome_jogador") or "").lower(), int(r["id_jogador"])))
        self.carregar_ndjson("jogadores", rows, write_disposition="WRITE_TRUNCATE")
        logger.info("Jogador %d renomeado para '%s' no BigQuery.", id_jogador, nome_limpo)
        return encontrado

    def renomear_clube(self, id_clube: int, novo_nome: str, caminho_clubes_json: Path | None = None) -> dict[str, Any] | None:
        """Atualiza o nome do clube na dimensão `clubes` no BigQuery e sincroniza com clubes.json."""
        nome_limpo = str(novo_nome or "").strip()
        if not nome_limpo:
            raise ValueError("Informe um nome válido para o clube.")

        rows = self.consultar(
            f"SELECT id_clube, clube, pais, url_escudo, "
            f"CAST(cadastrado_em AS STRING) AS cadastrado_em "
            f"FROM `{self.project_id}.{self.dataset_id}.clubes` "
            f"QUALIFY ROW_NUMBER() OVER (PARTITION BY id_clube ORDER BY cadastrado_em DESC) = 1"
        )
        encontrado = None
        for r in rows:
            if int(r["id_clube"]) == int(id_clube):
                r["clube"] = nome_limpo
                encontrado = r
                break
        if encontrado is None:
            return None

        rows.sort(key=lambda r: (str(r.get("clube") or "").lower(), int(r["id_clube"])))
        self.carregar_ndjson("clubes", rows, write_disposition="WRITE_TRUNCATE")

        # Mantém clubes.json sincronizado para futuras coletas
        cj_path = caminho_clubes_json or (DIR / "clubes.json")
        if cj_path.is_file():
            try:
                dados = json.loads(cj_path.read_text(encoding="utf-8-sig"))
                if isinstance(dados, dict):
                    dados[str(int(id_clube))] = nome_limpo
                    tmp = cj_path.with_suffix(".tmp.json")
                    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=4), encoding="utf-8")
                    tmp.replace(cj_path)
            except Exception as exc:
                logger.warning("Não foi possível sincronizar clubes.json: %s", exc)

        logger.info("Clube %d renomeado para '%s' no BigQuery.", id_clube, nome_limpo)
        return encontrado

    def auditar_duplicatas(self) -> dict[str, int]:
        """Audita duplicatas por chave primária/composta em TODAS as 8 tabelas de dados."""
        chaves_sql = {
            "campeonatos": "CAST(id_campeonato AS STRING)",
            "clubes": "CAST(id_clube AS STRING)",
            "jogadores": "CAST(id_jogador AS STRING)",
            "jogos": "CAST(id_jogo AS STRING)",
            "tecnicos": "CONCAT(CAST(id_jogo AS STRING), '|', CAST(COALESCE(id_clube, -1) AS STRING), '|', CAST(COALESCE(id_tecnico, -1) AS STRING))",
            "estatisticas_coletivas": "CONCAT(CAST(id_jogo AS STRING), '|', CAST(COALESCE(id_clube, -1) AS STRING), '|', COALESCE(periodo, ''))",
            "estatisticas_jogadores": "CONCAT(CAST(id_jogo AS STRING), '|', CAST(COALESCE(id_jogador, -1) AS STRING))",
            "finalizacoes": "CONCAT(CAST(id_jogo AS STRING), '|', CAST(COALESCE(id_finalizacao, -1) AS STRING))",
        }
        partes = []
        for tab, expr in chaves_sql.items():
            fq = f"`{self.project_id}.{self.dataset_id}.{tab}`"
            partes.append(
                f"SELECT '{tab}' AS tabela, COUNT(*) - COUNT(DISTINCT {expr}) AS duplicatas FROM {fq}"
            )
        rows = self.consultar("\nUNION ALL\n".join(partes))
        return {r["tabela"]: int(r["duplicatas"] or 0) for r in rows}

    def persistir_lote_coletado(
        self,
        estado: dict[str, Any],
        novos_registros: list[dict[str, Any]],
        *,
        validar_remoto: bool = True,
    ) -> tuple[int, int, int]:
        """Grava incrementalmente no BigQuery sem duplicidade (trava dupla: memória + rechecagem remota)."""
        ids_jogos: set[int] = estado["ids_jogos"]
        ids_por_fato: dict[str, set[int]] = estado.setdefault(
            "ids_jogos_por_fato",
            {t: set() for t in ("tecnicos", "estatisticas_coletivas", "estatisticas_jogadores", "finalizacoes")},
        )
        # Rechecagem remota em 1 única query UNION ALL antes do commit (proteção rígida e rápida)
        if validar_remoto and novos_registros:
            candidatos = sorted({int(r["id_jogo"]) for r in novos_registros if r.get("id_jogo") is not None})
            if candidatos:
                lista_ids = ",".join(str(x) for x in candidatos)
                unioes = [
                    f"SELECT '{tab}' AS tab, id_jogo FROM `{self.project_id}.{self.dataset_id}.{tab}` WHERE id_jogo IN ({lista_ids})"
                    for tab in ("jogos", "tecnicos", "estatisticas_coletivas", "estatisticas_jogadores", "finalizacoes")
                ]
                ja_remoto = self.consultar("\nUNION DISTINCT\n".join(unioes))
                for r in ja_remoto:
                    if r.get("id_jogo") is None:
                        continue
                    jid_r = int(r["id_jogo"])
                    tab_r = r.get("tab")
                    if tab_r == "jogos":
                        ids_jogos.add(jid_r)
                    elif tab_r in ids_por_fato:
                        ids_por_fato[tab_r].add(jid_r)
        clubes_por_id: dict[int, dict[str, Any]] = estado["clubes"]
        jogadores_por_id: dict[int, dict[str, Any]] = estado["jogadores"]

        jogos_novos: list[dict[str, Any]] = []
        tecnicos_novos: list[dict[str, Any]] = []
        coletivas_novas: list[dict[str, Any]] = []
        jogadores_stats_novos: list[dict[str, Any]] = []
        finalizacoes_novas: list[dict[str, Any]] = []

        clubes_novos: list[dict[str, Any]] = []
        clubes_atualizados = False
        jogadores_novos: list[dict[str, Any]] = []
        jogadores_atualizados = False

        chaves_tec: set[tuple] = set()
        chaves_col: set[tuple] = set()
        chaves_ind: set[tuple] = set()
        chaves_fin: set[tuple] = set()
        ids_neste_lote: set[int] = set()

        for reg in novos_registros:
            id_jogo = reg.get("id_jogo")
            if id_jogo is None:
                continue
            id_jogo = int(id_jogo)
            if id_jogo in ids_jogos or id_jogo in ids_neste_lote:
                continue
            ids_neste_lote.add(id_jogo)

            jogos_novos.append(reg["partida"])

            if id_jogo not in ids_por_fato["tecnicos"]:
                for item in reg.get("tecnicos") or []:
                    k = (id_jogo, item.get("id_clube"), item.get("id_tecnico"))
                    if k not in chaves_tec:
                        chaves_tec.add(k)
                        tecnicos_novos.append(item)

            if id_jogo not in ids_por_fato["estatisticas_coletivas"]:
                for item in reg.get("coletivas") or []:
                    k = (id_jogo, item.get("id_clube"), str(item.get("periodo") or ""))
                    if k not in chaves_col:
                        chaves_col.add(k)
                        coletivas_novas.append(item)

            if id_jogo not in ids_por_fato["estatisticas_jogadores"]:
                for item in reg.get("estatisticas_jogadores") or []:
                    k = (id_jogo, item.get("id_jogador"))
                    if k not in chaves_ind:
                        chaves_ind.add(k)
                        jogadores_stats_novos.append(item)

            if id_jogo not in ids_por_fato["finalizacoes"]:
                for item in reg.get("finalizacoes") or []:
                    k = (id_jogo, item.get("id_finalizacao"))
                    if k not in chaves_fin:
                        chaves_fin.add(k)
                        finalizacoes_novas.append(item)

            for cl in reg.get("dim_clubes") or []:
                cid = cl.get("id_clube")
                if cid is None:
                    continue
                cid = int(cid)
                if cid not in clubes_por_id:
                    clubes_por_id[cid] = dict(cl)
                    clubes_novos.append(clubes_por_id[cid])
                else:
                    # Respeita SEMPRE o nome salvo na tabela `clubes` (nunca sobrescreve o nome editado pelo usuário)
                    atual = clubes_por_id[cid]
                    if not atual.get("pais") and cl.get("pais"):
                        atual["pais"] = cl["pais"]
                        clubes_atualizados = True
                    if not atual.get("url_escudo") and cl.get("url_escudo"):
                        atual["url_escudo"] = cl["url_escudo"]
                        clubes_atualizados = True

            for jg in reg.get("dim_jogadores") or []:
                jid = jg.get("id_jogador")
                if jid is None:
                    continue
                jid = int(jid)
                if jid not in jogadores_por_id:
                    jogadores_por_id[jid] = dict(jg)
                    jogadores_novos.append(jogadores_por_id[jid])
                else:
                    # Respeita SEMPRE o nome salvo na tabela `jogadores` (nunca sobrescreve o nome editado pelo usuário)
                    atual = jogadores_por_id[jid]
                    if not atual.get("nacionalidade") and jg.get("nacionalidade"):
                        atual["nacionalidade"] = jg["nacionalidade"]
                        jogadores_atualizados = True
                    if not atual.get("data_nascimento") and jg.get("data_nascimento"):
                        atual["data_nascimento"] = jg["data_nascimento"]
                        jogadores_atualizados = True
                    if not atual.get("url_foto") and jg.get("url_foto"):
                        atual["url_foto"] = jg["url_foto"]
                        jogadores_atualizados = True

        if not jogos_novos:
            return 0, 0, 0

        # Aplica os nomes oficiais/editados das dimensões em TODOS os registros de fatos novos antes de gravar
        def _nome_clube_oficial(cid, fallback):
            if cid is not None and int(cid) in clubes_por_id and clubes_por_id[int(cid)].get("clube"):
                return clubes_por_id[int(cid)]["clube"]
            return fallback

        def _nome_jogador_oficial(jid, fallback):
            if jid is not None and int(jid) in jogadores_por_id and jogadores_por_id[int(jid)].get("nome_jogador"):
                return jogadores_por_id[int(jid)]["nome_jogador"]
            return fallback

        for row in jogos_novos:
            row["mandante"] = _nome_clube_oficial(row.get("id_mandante"), row.get("mandante"))
            row["visitante"] = _nome_clube_oficial(row.get("id_visitante"), row.get("visitante"))
        for row in tecnicos_novos:
            row["clube"] = _nome_clube_oficial(row.get("id_clube"), row.get("clube"))
        for row in coletivas_novas:
            row["clube"] = _nome_clube_oficial(row.get("id_clube"), row.get("clube"))
        for row in jogadores_stats_novos:
            row["clube"] = _nome_clube_oficial(row.get("id_clube"), row.get("clube"))
            row["nome_jogador"] = _nome_jogador_oficial(row.get("id_jogador"), row.get("nome_jogador"))
        for row in finalizacoes_novas:
            row["clube"] = _nome_clube_oficial(row.get("id_clube"), row.get("clube"))
            row["nome_jogador"] = _nome_jogador_oficial(row.get("id_jogador"), row.get("nome_jogador"))

        # 1. Dimensões e 2. Tabelas de fatos independentes EM PARALELO (3x-4x mais rápido)
        tarefas_upload = []
        if clubes_atualizados:
            todos_clubes = sorted(
                clubes_por_id.values(),
                key=lambda r: (str(r.get("clube") or "").lower(), int(r["id_clube"])),
            )
            tarefas_upload.append(("clubes", lambda d=todos_clubes: self.carregar_ndjson("clubes", d, write_disposition="WRITE_TRUNCATE")))
        elif clubes_novos:
            tarefas_upload.append(("clubes", lambda d=clubes_novos: self.carregar_ndjson("clubes", d, write_disposition="WRITE_APPEND")))

        if jogadores_atualizados:
            todos_jogadores = sorted(
                jogadores_por_id.values(),
                key=lambda r: (str(r.get("nome_jogador") or "").lower(), int(r["id_jogador"])),
            )
            tarefas_upload.append(("jogadores", lambda d=todos_jogadores: self.carregar_ndjson("jogadores", d, write_disposition="WRITE_TRUNCATE")))
        elif jogadores_novos:
            tarefas_upload.append(("jogadores", lambda d=jogadores_novos: self.carregar_ndjson("jogadores", d, write_disposition="WRITE_APPEND")))

        if tecnicos_novos:
            tarefas_upload.append(("tecnicos", lambda d=tecnicos_novos: self.carregar_ndjson("tecnicos", d, write_disposition="WRITE_APPEND")))
        if coletivas_novas:
            tarefas_upload.append(("estatisticas_coletivas", lambda d=coletivas_novas: self.carregar_ndjson("estatisticas_coletivas", d, write_disposition="WRITE_APPEND", permitir_novas_colunas=True)))
        if jogadores_stats_novos:
            tarefas_upload.append(("estatisticas_jogadores", lambda d=jogadores_stats_novos: self.carregar_ndjson("estatisticas_jogadores", d, write_disposition="WRITE_APPEND", permitir_novas_colunas=True)))
        if finalizacoes_novas:
            tarefas_upload.append(("finalizacoes", lambda d=finalizacoes_novas: self.carregar_ndjson("finalizacoes", d, write_disposition="WRITE_APPEND")))

        if tarefas_upload:
            with ThreadPoolExecutor(max_workers=min(6, len(tarefas_upload))) as ex:
                futs = [(nome, ex.submit(fn)) for nome, fn in tarefas_upload]
                for nome, fut in futs:
                    fut.result()
                    if nome == "tecnicos":
                        ids_por_fato["tecnicos"].update(int(r["id_jogo"]) for r in tecnicos_novos)
                    elif nome == "estatisticas_coletivas":
                        ids_por_fato["estatisticas_coletivas"].update(int(r["id_jogo"]) for r in coletivas_novas)
                    elif nome == "estatisticas_jogadores":
                        ids_por_fato["estatisticas_jogadores"].update(int(r["id_jogo"]) for r in jogadores_stats_novos)
                    elif nome == "finalizacoes":
                        ids_por_fato["finalizacoes"].update(int(r["id_jogo"]) for r in finalizacoes_novas)

        # 3. `jogos` por último (atua como marcador de commit dos jogos completos!)
        self.carregar_ndjson("jogos", jogos_novos, write_disposition="WRITE_APPEND")
        ids_jogos.update(ids_neste_lote)

        return len(jogos_novos), len(clubes_novos), len(jogadores_novos)


def _cli() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )
    parser = argparse.ArgumentParser(description="Utilitário de estrutura BigQuery (futebol-515411)")
    parser.add_argument("--project", default=None, help="ID do projeto GCP (padrão: .env / futebol-515411)")
    parser.add_argument("--dataset", default=None, help="Dataset alvo (padrão: .env / futebol)")
    parser.add_argument("--reset-tudo", action="store_true", help="Apaga TODOS os datasets do projeto e recria a nova estrutura limpa")
    parser.add_argument("--limpar-dados", action="store_true", help="Recria vazias apenas as tabelas de dados (mantém continentes/paises)")
    parser.add_argument("--auditar-duplicatas", action="store_true", help="Verifica se há registros duplicados em qualquer tabela de dados")
    parser.add_argument("--status", action="store_true", help="Exibe contagem atual das tabelas no BigQuery")
    args = parser.parse_args()

    bq = BigQueryClient(project_id=args.project, dataset_id=args.dataset)
    if args.reset_tudo:
        resumo = bq.resetar_projeto_completo()
        logger.info("Reset completo concluído: %s", resumo)
    elif args.limpar_dados:
        bq.limpar_tabelas_dados()
        logger.info("Resumo após limpeza: %s", bq.resumo_tabelas())
    elif args.auditar_duplicatas:
        dup = bq.auditar_duplicatas()
        total_dup = sum(dup.values())
        logger.info("Auditoria de duplicatas (%s.%s): %s | TOTAL=%d", bq.project_id, bq.dataset_id, dup, total_dup)
        return 1 if total_dup > 0 else 0
    else:
        bq.garantir_estrutura()
        logger.info("Resumo das tabelas em %s.%s: %s", bq.project_id, bq.dataset_id, bq.resumo_tabelas())
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
