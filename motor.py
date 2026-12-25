"""Calcula probabilidades e odds sozinho, a partir dos dados da ESPN."""
import math
from concurrent.futures import ThreadPoolExecutor

import requests
import streamlit as st

from analyzer import poisson_pmf

PARTE = {"1ª": 0.45, "2ª": 0.55}
GOLOS_MEDIOS = (1.45, 1.15)
TOTAIS = {"Basquetebol": (228, 19), "Futebol Americano": (45, 13.5), "Hóquei": (6.1, 2.4)}
VANTAGEM = {"Basquetebol": 0.12, "Futebol Americano": 0.09, "Hóquei": 0.04}


def decimal(americana):
    try:
        a = float(str(americana).replace("+", ""))
        return None if a == 0 else 1 + (a / 100 if a > 0 else 100 / -a)
    except ValueError:
        return None


def ler_odds(comp):
    """Extrai da resposta da ESPN as odds de mercado, quando existem."""
    try:
        o = next(x for x in comp.get("odds") or [] if x)
        saida = {"casa_nome": (o.get("provider") or {}).get("name", "mercado")}
        for lado, antigo, novo in (("1", "homeTeamOdds", "home"), ("2", "awayTeamOdds", "away"),
                                   ("X", "drawOdds", "draw")):
            ml = (o.get(antigo) or {}).get("moneyLine")
            if ml is None:
                lance = (o.get("moneyline") or {}).get(novo) or {}
                ml = (lance.get("close") or lance.get("open") or {}).get("odds")
            if ml is not None and decimal(ml):
                saida[lado] = decimal(ml)
        if o.get("overUnder"):
            saida["total"] = float(o["overUnder"])
        return saida
    except (StopIteration, AttributeError, TypeError, ValueError):
        return {}


@st.cache_data(ttl=21600, show_spinner=False)
def classificacao(caminho):
    """Golos/pontos marcados e sofridos e vitórias de cada equipa."""
    r = requests.get(f"https://site.api.espn.com/apis/v2/sports/{caminho}/standings", timeout=5)
    r.raise_for_status()
    equipas, pilha = {}, [r.json()]
    while pilha:
        no = pilha.pop()
        pilha.extend(no.get("children", []))
        for e in (no.get("standings") or {}).get("entries", []):
            s = {x.get("name"): x.get("value") for x in e.get("stats", [])}
            jogos = s.get("gamesPlayed") or sum(s.get(k) or 0 for k in ("wins", "losses", "ties", "otLosses"))
            if jogos:
                equipas[e["team"]["displayName"]] = {
                    "j": jogos, "v": s.get("wins") or 0,
                    "m": s.get("pointsFor"), "s": s.get("pointsAgainst")}
    return equipas


def carregar_classificacoes(caminhos):
    def um(c):
        try:
            return c, classificacao(c)
        except (requests.RequestException, ValueError, KeyError):
            return c, {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        return dict(ex.map(um, caminhos))


def matriz(xc, xf):
    c = [poisson_pmf(i, xc) for i in range(16)]
    f = [poisson_pmf(j, xf) for j in range(16)]
    total = sum(c) * sum(f)
    return {(i, j): a * b / total for i, a in enumerate(c) for j, b in enumerate(f)}


def justas(mercado):
    """Probabilidades implícitas nas odds, sem a margem da casa."""
    inv = {k: 1 / mercado[k] for k in ("1", "X", "2") if k in mercado}
    return {k: v / sum(inv.values()) for k, v in inv.items()}


def golos_esperados(casa, fora, tabela, mercado):
    p = justas(mercado)
    if len(p) == 3:  # procura os golos que melhor explicam as odds
        alvo = mercado.get("total", 2.5) + 0.15

        def erro(par):
            m = matriz(*par)
            v = sum(x for (i, j), x in m.items() if i > j)
            d = sum(x for (i, j), x in m.items() if i < j)
            return (v - p["1"]) ** 2 + (d - p["2"]) ** 2
        pares = [(alvo * n / 40, alvo * (40 - n) / 40) for n in range(4, 37)]
        return min(pares, key=erro), "odds de mercado"
    a, b = tabela.get(casa), tabela.get(fora)
    if a and b and a["m"] is not None and b["m"] is not None:
        media = sum(e["m"] for e in tabela.values()) / sum(e["j"] for e in tabela.values()) or 1.3

        def taxa(e, k):  # com poucos jogos, aproxima da média
            return (e[k] + 5 * media) / (e["j"] + 5)
        return (min(4.5, taxa(a, "m") * taxa(b, "s") / media * 1.1),
                min(4.5, taxa(b, "m") * taxa(a, "s") / media * 0.9)), "estatísticas da época"
    return GOLOS_MEDIOS, "média geral"


def condicao(escolha):
    fixas = {
        "1": lambda i, j: i > j, "X": lambda i, j: i == j, "2": lambda i, j: i < j,
        "1X": lambda i, j: i >= j, "X2": lambda i, j: i <= j, "12": lambda i, j: i != j,
        "Casa -1": lambda i, j: i - 1 > j, "Casa +1": lambda i, j: i + 1 > j,
        "Fora -1": lambda i, j: j - 1 > i, "Fora +1": lambda i, j: j + 1 > i,
        "BTTS Sim": lambda i, j: i > 0 and j > 0, "BTTS Não": lambda i, j: i == 0 or j == 0,
        "Golo Casa": lambda i, j: i > 0, "Golo Fora": lambda i, j: j > 0,
    }
    lado, _, linha = escolha.partition(" ")
    if lado == "Over":
        return lambda i, j: i + j > float(linha)
    if lado == "Under":
        return lambda i, j: i + j < float(linha)
    return fixas.get(escolha)


def analisar_futebol(escolhas, casa, fora, tabela, mercado):
    (xc, xf), fonte = golos_esperados(casa, fora, tabela, mercado)
    periodos, prob = {}, 1.0
    for _, escolha in escolhas:
        if escolha.startswith(("Cantos", "Cartões")):  # sem dados por equipa
            media = 10 if escolha.startswith("Cantos") else 4.2
            linha = float(escolha.split("+")[1])
            prob *= 1 - sum(poisson_pmf(k, media) for k in range(int(linha) + 1))
            fonte += " e média geral"
            continue
        periodo = "total"
        if escolha[:2] in PARTE:
            periodo, escolha = escolha[:2], escolha[3:].replace("Parte ", "")
        periodos.setdefault(periodo, []).append(condicao(escolha))
    for periodo, conds in periodos.items():
        fatia = PARTE.get(periodo, 1.0)
        prob *= sum(p for (i, j), p in matriz(xc * fatia, xf * fatia).items()
                    if all(c(i, j) for c in conds))
    return prob, fonte


def analisar_outros(escolhas, desporto, casa, fora, tabela, mercado):
    a, b = tabela.get(casa), tabela.get(fora)
    prob, fonte = 1.0, "média geral"
    for _, escolha in escolhas:
        if escolha in ("Casa", "Fora", "Jogador 1", "Jogador 2"):
            primeiro = escolha in ("Casa", "Jogador 1")
            p = justas(mercado)
            if "1" in p and "2" in p:
                pc, fonte = p["1"] / (p["1"] + p["2"]), "odds de mercado"
            elif a and b:
                qa, qb = (a["v"] + 3) / (a["j"] + 6), (b["v"] + 3) / (b["j"] + 6)
                pc = qa * (1 - qb) / (qa * (1 - qb) + qb * (1 - qa))  # fórmula log5
                pc, fonte = min(0.95, max(0.05, pc + VANTAGEM.get(desporto, 0) / 2)), "estatísticas da época"
            else:
                pc, fonte = 0.5, "sem dados"
            prob *= pc if primeiro else 1 - pc
        else:  # total de pontos ou golos
            media, desvio = TOTAIS.get(desporto, (0, 1))
            if "total" in mercado:
                media, fonte = mercado["total"], "linha de mercado"
            elif a and b and a["m"] is not None and b["m"] is not None:
                base = media
                total = sum((e["m"] + e["s"]) / e["j"] for e in (a, b)) / 2
                por_jogo = sum(e["m"] + e["s"] for e in (a, b)) / 2  # quando já vem em média
                for valor in (total, por_jogo):
                    if 0.6 * base <= valor <= 1.4 * base:  # só aceita valores plausíveis
                        media, fonte = valor, "estatísticas da época"
                        break
            lado, linha = escolha.split(" ")
            over = 0.5 * math.erfc((float(linha) - media) / (desvio * math.sqrt(2)))
            prob *= over if lado == "Over" else 1 - over
    return prob, fonte
