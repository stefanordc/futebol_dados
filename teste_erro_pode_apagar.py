from collections import Counter
from pathlib import Path
import openpyxl

ARQUIVO = Path(r"C:\Users\stefano.faria\Desktop\teste.xlsx")
ALVOS = {16237643, 17517449, 12530763}


def ler_filtrados(wb, aba):
    ws = wb[aba]
    it = ws.iter_rows(values_only=True)
    cab = [str(c).strip() if c is not None else "" for c in next(it, ())]
    if "id_jogo" not in cab:
        return []
    idx_id = cab.index("id_jogo")
    saida = []
    for row in it:
        val = row[idx_id] if idx_id < len(row) else None
        if val is not None and int(float(val)) in ALVOS:
            saida.append({col: row[i] if i < len(row) else None for i, col in enumerate(cab) if col})
    return saida


wb = openpyxl.load_workbook(ARQUIVO, read_only=True, data_only=True)
try:
    partidas = ler_filtrados(wb, "Partidas")
    jogadores = ler_filtrados(wb, "Jogadores")
    finalizacoes = ler_filtrados(wb, "Finalizacoes")
finally:
    wb.close()

for p in partidas:
    jid = int(float(p["id_jogo"]))
    jogs = [j for j in jogadores if int(float(j["id_jogo"])) == jid]
    fins = [f for f in finalizacoes if int(float(f["id_jogo"])) == jid]

    g_placar = (int(p.get("gols_mandante") or 0)) + (int(p.get("gols_visitante") or 0))
    g_jog = sum(int(j.get("gols") or 0) for j in jogs)
    g_contra = sum(int(j.get("gols_contra") or 0) for j in jogs)
    g_pen_disp = sum(int(j.get("penalty_shootout_goal") or 0) for j in jogs)
    gols_shot = [f for f in fins if f.get("desfecho") == "Gol"]

    print("=" * 80)
    print(
        f"ID {jid} | {p.get('campeonato')} {p.get('temporada')} ({p.get('fase_rodada')}) | "
        f"{p.get('data_partida')}"
    )
    print(
        f"  Placar: {p.get('mandante')} {p.get('gols_mandante')} x {p.get('gols_visitante')} {p.get('visitante')} "
        f"(1T: {p.get('gols_mandante_1t')}x{p.get('gols_visitante_1t')} | "
        f"2T: {p.get('gols_mandante_2t')}x{p.get('gols_visitante_2t')})"
    )
    print(
        f"  Totais: Placar={g_placar} | Jogadores={g_jog} + Contra={g_contra} "
        f"| DisputaPen={g_pen_disp} | Shotmap(Gol)={len(gols_shot)} / TotalChutes={len(fins)}"
    )
    if gols_shot:
        detalhes = Counter(
            (f.get("minuto"), f.get("situacao"), f.get("tipo_gol"), f.get("nome_jogador"))
            for f in gols_shot
        )
        print("  Gols no Shotmap:")
        for (minuto, sit, tipo, nome), qtd in sorted(detalhes.items()):
            print(f"    min={minuto} | sit={sit} | tipo={tipo} | jog={nome} (x{qtd})")