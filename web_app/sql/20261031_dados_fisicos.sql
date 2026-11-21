-- Tabela dedicada aos dados físicos (Sofascore).
-- Guarda IDs/nomes da fonte em texto — não depende de clubes/campeonatos resolvidos.

CREATE TABLE IF NOT EXISTS dados_fisicos (
  id BIGSERIAL PRIMARY KEY,
  id_jogo INTEGER,
  data DATE NOT NULL,
  temporada TEXT NOT NULL,
  id_campeonato INTEGER,
  campeonato TEXT,
  pais TEXT,
  fase TEXT,
  id_clube INTEGER NOT NULL,
  clube TEXT NOT NULL,
  mando TEXT NOT NULL,
  distancia_percorrida NUMERIC,
  sprints INTEGER,
  criado_em TIMESTAMPTZ NOT NULL DEFAULT now(),
  atualizado_em TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT dados_fisicos_jogo_clube_uk UNIQUE (id_jogo, id_clube)
);

CREATE INDEX IF NOT EXISTS idx_dados_fisicos_data ON dados_fisicos (data);
CREATE INDEX IF NOT EXISTS idx_dados_fisicos_temporada ON dados_fisicos (temporada);
CREATE INDEX IF NOT EXISTS idx_dados_fisicos_campeonato ON dados_fisicos (id_campeonato, temporada);
CREATE INDEX IF NOT EXISTS idx_dados_fisicos_clube ON dados_fisicos (id_clube, temporada);

-- Após migrar, remove as colunas físicas de estatisticas.
ALTER TABLE estatisticas DROP COLUMN IF EXISTS distancia_percorrida;
ALTER TABLE estatisticas DROP COLUMN IF EXISTS sprints;
