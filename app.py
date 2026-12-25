import html
import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import requests
import streamlit as st

from analyzer import calcular_probabilidades_poisson
from simulador import simular, MAX_JOGOS
from database import (init_db, buscar_palpites, inserir_palpite,
                      remover_palpite, limpar_palpites)

st.set_page_config(page_title="Overball", page_icon="⚽", layout="wide",
                   initial_sidebar_state="collapsed")
init_db()
# Cada visitante tem o seu boletim, identificado no endereço (?u=...)
if "u" not in st.query_params:
    st.query_params["u"] = uuid.uuid4().hex
DONO = st.query_params["u"]
for chave in list(st.session_state):  # mantém os valores do simulador ao mudar de secção
    if chave.startswith("sim_"):
        st.session_state[chave] = st.session_state[chave]

API_KEY = os.getenv("THESPORTSDB_KEY", "123")  # 123 = chave gratuita
LUANDA = timezone(timedelta(hours=1))

st.markdown("""
<style>
 header, footer, #MainMenu, [data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
 [data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"],
 [data-testid="stHeaderActionElements"], [data-testid="InputInstructions"] { display:none !important; }
 .stApp { color:#e8eef5; background:#07111f; background-attachment:fixed;
   background-image:radial-gradient(ellipse 70% 40% at 90% 0%, rgba(42,120,220,.35), transparent 70%),
     radial-gradient(ellipse 60% 40% at 0% 100%, rgba(30,90,180,.25), transparent 70%),
     linear-gradient(160deg,#0d2038,#0a1628 45%,#060e1b); }
 .block-container { max-width:1400px; padding:1rem 1.2rem 4rem; }
 h1,h2,h3 { color:#4da6ff !important; }
 p, label, [data-testid="stMetricValue"], [data-testid="stText"] { color:#e8eef5 !important; }
 input { color:#e8eef5 !important; -webkit-text-fill-color:#e8eef5 !important; background:#14263f !important; }
 .topo { position:relative; overflow:hidden; text-align:center; border-radius:22px; padding:20px;
   border:1px solid #2a5a8a; background:linear-gradient(110deg,#123a6b,#0f2747,#1b4f8f,#0b1d36);
   background-size:300% 100%; animation:brilho 9s ease-in-out infinite alternate; }
 .topo b { display:block; font-size:2.3rem; font-style:italic; letter-spacing:2px; color:#fff; }
 .topo b i { color:#4da6ff; } .topo span { color:#b8d8fa; font-size:.85rem; }
 .liga { display:flex; justify-content:space-between; background:rgba(30,77,140,.4);
   border-left:4px solid #4da6ff; border-radius:10px; padding:8px 14px; margin-top:12px; font-weight:700; }
 .hora { color:#6fb8ff; font-size:.8rem; font-weight:700; }
 .equipa { font-weight:600; color:#fff; line-height:1.45; }
 [class*="st-key-jogo_"] { background:rgba(16,34,58,.82); border:1px solid #1e3a5f; border-radius:16px;
   padding:10px 12px; animation:entrar .45s ease both; transition:border-color .25s, box-shadow .25s; }
 [class*="st-key-jogo_"]:hover { border-color:#4da6ff; box-shadow:0 8px 28px rgba(77,166,255,.18); }
 .stButton button { width:100%; min-height:46px; border-radius:14px; font-weight:700;
   background:linear-gradient(180deg,#22456f,#183253); color:#e8eef5; border:1px solid #2f659a;
   transition:transform .15s, box-shadow .2s, filter .2s; -webkit-tap-highlight-color:transparent; }
 .stButton button:hover { transform:translateY(-2px); filter:brightness(1.2);
   box-shadow:0 6px 18px rgba(77,166,255,.35); color:#fff; border-color:#7cc0ff; }
 .stButton button:active { transform:scale(.93); box-shadow:0 0 0 5px rgba(77,166,255,.3); }
 .stButton button[kind="primary"] { background:linear-gradient(135deg,#8fd0ff,#3d94f5);
   border-color:#cfe8ff; animation:escolher .35s ease; box-shadow:0 0 16px rgba(77,166,255,.55); }
 .stButton button[kind="primary"] p { color:#05101f !important; }
 [data-testid="stButtonGroup"] button { border-radius:999px; min-height:40px; padding:0 16px;
   background:#12263f; border:1px solid #2a5a8a; color:#e8eef5; transition:transform .15s, box-shadow .2s; }
 [data-testid="stButtonGroup"] button:hover { transform:translateY(-2px); box-shadow:0 5px 14px rgba(77,166,255,.3); }
 [data-testid="stButtonGroup"] button:active { transform:scale(.94); }
 [data-testid="stButtonGroup"] button:is([kind$="Active"],[data-testid$="Active"],[aria-checked="true"],[aria-pressed="true"],[data-selected="true"]) { background:linear-gradient(135deg,#4da6ff,#2563c9);
   border-color:#9fd0ff; box-shadow:0 0 14px rgba(77,166,255,.5); }
 [data-testid="stButtonGroup"] button:is([kind$="Active"],[data-testid$="Active"],[aria-checked="true"],[aria-pressed="true"],[data-selected="true"]) p { color:#fff !important; }
 .st-key-seccao [data-testid="stButtonGroup"], .st-key-seccao [role="group"] { justify-content:center; width:100%; }
 [class*="st-key-jogo_"] [data-testid="stMarkdownContainer"] { margin-bottom:0 !important; }
 [class*="st-key-jogo_"] [data-testid="stElementContainer"]:has(button),
 [class*="st-key-jogo_"] .stButton { width:100% !important; }
 .equipa { padding-bottom:6px; } .topo { margin-bottom:8px; }
 @keyframes brilho { to { background-position:100% 0; } }
 @keyframes entrar { from { opacity:0; transform:translateY(12px); } }
 @keyframes escolher { 50% { transform:scale(1.09); } }
 @media (max-width:640px) {
   .block-container { padding:.6rem .6rem 3rem; }
   .topo b { font-size:1.9rem; }
   [class*="st-key-jogo_"] > div > [data-testid="stHorizontalBlock"],
   [class*="st-key-jogo_"] > [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"] {
     flex-direction:row; flex-wrap:wrap; gap:.4rem; }
   [class*="st-key-jogo_"] [data-testid="stColumn"] { min-width:0 !important; flex:1 1 0 !important; width:auto !important; }
   [class*="st-key-jogo_"] [data-testid="stColumn"]:first-child { flex:1 1 100% !important; }
   [class*="st-key-jogo_"] [data-testid="stTabs"] [data-testid="stColumn"] { flex:1 1 30% !important; }
 }
 @media (prefers-reduced-motion:reduce) { * { animation:none !important; transition:none !important; } }
</style>
""", unsafe_allow_html=True)

LIGAS = {  # liga: (caminho na ESPN, desporto)
    "Premier League": ("soccer/eng.1", "Futebol"), "La Liga": ("soccer/esp.1", "Futebol"),
    "Serie A": ("soccer/ita.1", "Futebol"), "Bundesliga": ("soccer/ger.1", "Futebol"),
    "Ligue 1": ("soccer/fra.1", "Futebol"), "Primeira Liga": ("soccer/por.1", "Futebol"),
    "Champions League": ("soccer/uefa.champions", "Futebol"),
    "Brasileirão": ("soccer/bra.1", "Futebol"), "MLS": ("soccer/usa.1", "Futebol"),
    "NBA": ("basketball/nba", "Basquetebol"), "NFL": ("football/nfl", "Futebol Americano"),
    "NHL": ("hockey/nhl", "Hóquei"),
    "ATP": ("tennis/atp", "Ténis"), "WTA": ("tennis/wta", "Ténis"),
}
TOP = {"Premier League", "La Liga", "Serie A", "Bundesliga", "Ligue 1",
       "Champions League", "NBA", "NFL", "NHL"}


def total(*linhas):
    return [f"{lado} {l}" for l in linhas for lado in ("Over", "Under")]


# desporto -> separador -> mercado -> escolhas
MERCADOS = {
    "Futebol": {
        "Resultado": {"1X2": ["1", "X", "2"], "Double Chance": ["1X", "X2", "12"],
                      "Handicap": ["Casa -1", "Casa +1", "Fora -1", "Fora +1"]},
        "Golos": {"Golos": total(0.5, 1.5, 2.5, 3.5, 4.5), "BTTS": ["BTTS Sim", "BTTS Não"],
                  "Golos Equipa": ["Golo Casa", "Golo Fora"]},
        "Partes": {"1ª Parte": ["1ª Parte 1", "1ª Parte X", "1ª Parte 2"],
                   "Golos 1ª Parte": ["1ª Over 0.5", "1ª Over 1.5", "1ª Under 1.5"],
                   "2ª Parte": ["2ª Parte 1", "2ª Parte X", "2ª Parte 2"],
                   "Golos 2ª Parte": ["2ª Over 0.5", "2ª Over 1.5"]},
        "Cantos e cartões": {"Cantos": ["Cantos +8.5", "Cantos +9.5", "Cantos +10.5"],
                             "Cartões": ["Cartões +3.5", "Cartões +4.5", "Cartões +5.5"]},
    },
    "Basquetebol": {"Vencedor": {"Vencedor": ["Casa", "Fora"]},
                    "Pontos": {"Total de pontos": total(210.5, 220.5, 230.5)}},
    "Futebol Americano": {"Vencedor": {"Vencedor": ["Casa", "Fora"]},
                          "Pontos": {"Total de pontos": total(40.5, 44.5, 48.5)}},
    "Hóquei": {"Vencedor": {"Vencedor": ["Casa", "Fora"]},
               "Golos": {"Golos": total(4.5, 5.5, 6.5)}},
    "Ténis": {"Vencedor": {"Vencedor": ["Jogador 1", "Jogador 2"]}},
}


def pedir(url, params):
    for tentativa in range(3):
        try:
            r = requests.get(url, params=params, timeout=8)
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError):
            if tentativa == 2:
                raise
            time.sleep(1 + tentativa)


def local(texto):
    utc = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    if utc.tzinfo is None:
        utc = utc.replace(tzinfo=timezone.utc)
    return utc.astimezone(LUANDA)


def jogo(idj, liga, desporto, inicio, casa, fora):
    return {"id": idj, "liga": liga, "desporto": desporto, "casa": casa, "fora": fora,
            "data": inicio.strftime("%Y-%m-%d"), "hora": inicio.strftime("%H:%M")}


def ler_espn(dados, liga, desporto):
    for ev in dados.get("events", []):
        # No ténis o evento é um torneio com vários encontros
        comps = ev.get("competitions") or [c for g in ev.get("groupings", [])
                                           for c in g.get("competitions", [])]
        for c in comps:
            try:
                if c.get("status", ev.get("status"))["type"]["state"] != "pre":
                    continue
                lados = sorted(c["competitors"], key=lambda x: x.get("homeAway") != "home")
                casa, fora = [(x.get("team") or x.get("athlete") or x["roster"])["displayName"]
                              for x in lados[:2]]
                yield jogo(c["id"], liga, desporto, local(c.get("date") or ev["date"]), casa, fora)
            except (KeyError, ValueError, TypeError):
                continue


def ler_girabola():
    dados = pedir(f"https://www.thesportsdb.com/api/v1/json/{API_KEY}/eventsnextleague.php",
                  {"id": 5229})
    for e in dados.get("events") or []:
        hora = (e.get("strTime") or "00:00:00")[:8]
        yield jogo(e["idEvent"], "Girabola", "Futebol", local(f"{e['dateEvent']}T{hora}"),
                   e["strHomeTeam"], e["strAwayTeam"])


@st.cache_data(ttl=600, show_spinner=False)
def get_jogos(hoje, dias):
    # Começa um dia antes porque a ESPN agrupa pela data dos EUA
    datas = [(hoje + timedelta(days=n)).strftime("%Y%m%d") for n in range(-1, dias + 1)]

    def um(pedido):
        liga, data = pedido
        try:
            if liga == "Girabola":
                return liga, list(ler_girabola())
            caminho, desporto = LIGAS[liga]
            dados = pedir(f"https://site.api.espn.com/apis/site/v2/sports/{caminho}/scoreboard",
                          {"dates": data, "limit": 200})
            return liga, list(ler_espn(dados, liga, desporto))
        except (requests.RequestException, ValueError, KeyError):
            return liga, None

    pedidos = [(l, d) for l in LIGAS for d in datas] + [("Girabola", None)]
    with ThreadPoolExecutor(max_workers=12) as ex:
        respostas = list(ex.map(um, pedidos))

    inicio = hoje.strftime("%Y-%m-%d")
    fim = (hoje + timedelta(days=dias - 1)).strftime("%Y-%m-%d")
    unicos = {j["id"]: j for _, lista in respostas for j in lista or []
              if inicio <= j["data"] and (j["data"] <= fim or j["liga"] == "Girabola")}
    falhas = sorted({liga for liga, lista in respostas if lista is None})
    return sorted(unicos.values(), key=lambda j: (j["data"], j["hora"])), falhas


RAPIDOS = {"Resultado": ("1X2", ["1", "X", "2"]),
           "Dupla hipótese": ("Double Chance", ["1X", "X2", "12"]),
           "Golos 2.5": ("Golos", ["Over 2.5", "Under 2.5"]),
           "Ambas marcam": ("BTTS", ["BTTS Sim", "BTTS Não"])}

boletim = buscar_palpites(dono=DONO)
marcados = {(p.data, p.liga, p.jogo, p.mercado, p.palpite): p.id for p in boletim.itertuples()}


def alternar(j, mercado, escolha, id_atual):
    if id_atual is not None:
        remover_palpite(id_atual)
        return
    jogos_no_boletim = {(p.data, p.liga, p.jogo) for p in boletim.itertuples()}
    novo = (j["data"], j["liga"], f"{j['casa']} vs {j['fora']}")
    if len(jogos_no_boletim) >= MAX_JOGOS and novo not in jogos_no_boletim:
        st.toast(f"Máximo de {MAX_JOGOS} jogos por aposta")
    else:
        inserir_palpite(jogo=f"{j['casa']} vs {j['fora']}", liga=j["liga"], mercado=mercado,
                        palpite=escolha, fonte="Overall", data=j["data"], dono=DONO)


def botao(onde, j, mercado, escolha, zona):
    atual = marcados.get((j["data"], j["liga"], f"{j['casa']} vs {j['fora']}", mercado, escolha))
    onde.button(escolha, key=f"{zona}_{j['id']}_{mercado}_{escolha}",
                type="primary" if atual is not None else "secondary",
                on_click=alternar, args=(j, mercado, escolha, atual))


with st.spinner("A carregar jogos..."):
    dias = st.session_state.get("dias", 7)
    todos, falhas = get_jogos(datetime.now(LUANDA).date(), dias)

def mostrar_boletim():
    st.subheader(f"Boletim ({len(boletim)})")
    if boletim.empty:
        st.caption("Toque num botão de um jogo para adicionar um palpite.")
        return
    for p in boletim.itertuples():
        with st.container(key=f"jogo_b{p.id}"):
            texto, apagar = st.columns([5, 1], vertical_alignment="center")
            texto.text(f"{p.jogo}\n{p.mercado}: {p.palpite}")
            apagar.button("✕", key=f"del_{p.id}", on_click=remover_palpite, args=(p.id,))
    st.button("Limpar boletim", on_click=limpar_palpites, args=(DONO,))


st.markdown('<div class="topo"><b>OVER<i>BALL</i></b><span>Analise. Monte. Simule.</span></div>',
            unsafe_allow_html=True)
seccao = st.pills("Secção", ["Jogos", "Boletim", "Simulador"], default="Jogos", key="seccao",
                  format_func=lambda x: f"Boletim ({len(boletim)})" if x == "Boletim" else x,
                  label_visibility="collapsed") or "Jogos"
if seccao == "Boletim":
    mostrar_boletim()
    st.stop()
if seccao == "Simulador":
    simular(DONO, LIGAS)
    st.stop()

ICONES = {"Todos": "🏆", "Futebol": "⚽", "Basquetebol": "🏀", "Futebol Americano": "🏈",
          "Hóquei": "🏒", "Ténis": "🎾"}
contagem = {d: sum(j["desporto"] == d for j in todos) for d in MERCADOS}
contagem["Todos"] = len(todos)
desporto = st.pills("Desporto", list(ICONES), default="Todos", key="desporto",
                    format_func=lambda d: f"{ICONES[d]} {d} {contagem[d]}",
                    label_visibility="collapsed") or "Todos"
centro, direita = st.columns([3.4, 1.2], gap="medium")

with centro:
    filtro = st.pills("Mostrar", ["Todos os jogos", "Hoje", "Top Ligas", "Champions"],
                      default="Todos os jogos", key="filtro", label_visibility="collapsed") or "Todos os jogos"
    pesquisa = st.text_input("Procurar", placeholder="🔍 Equipa, jogador ou liga",
                             label_visibility="collapsed")
    with st.popover("Período e atualização"):
        st.pills("Próximos dias", [3, 7, 14], default=7, key="dias_escolha",
                 on_change=lambda: st.session_state.update(dias=st.session_state.dias_escolha or 7))
        if st.button("Atualizar jogos"):
            get_jogos.clear()
            st.rerun()
    rapido = st.pills("Mercado de futebol", list(RAPIDOS), default="Resultado", key="rapido") or "Resultado"
    hoje = datetime.now(LUANDA).strftime("%Y-%m-%d")
    jogos = [j for j in todos
             if desporto in ("Todos", j["desporto"])
             and pesquisa.lower() in f"{j['casa']} {j['fora']} {j['liga']}".lower()
             and (filtro != "Hoje" or j["data"] == hoje)
             and (filtro != "Top Ligas" or j["liga"] in TOP)
             and (filtro != "Champions" or j["liga"] == "Champions League")]
    if falhas:
        st.warning(f"Não foi possível carregar: {', '.join(falhas)}. Carregue em Atualizar jogos.")
    st.subheader(f"Jogos ({len(jogos)})")
    if not jogos:
        st.info("Sem jogos para este filtro. Aumente os dias ou escolha Todos os jogos.")

    limite = st.session_state.get("limite", 30)
    anterior = None
    for j in jogos[:limite]:
        if (j["data"], j["liga"]) != anterior:
            anterior = (j["data"], j["liga"])
            dia = datetime.strptime(j["data"], "%Y-%m-%d").strftime("%d/%m")
            st.markdown(f'<div class="liga">{html.escape(j["liga"])} &nbsp; {dia}</div>',
                        unsafe_allow_html=True)
        if j["desporto"] == "Futebol":
            mercado, escolhas = RAPIDOS[rapido]
        else:
            mercado, escolhas = next(iter(next(iter(MERCADOS[j["desporto"]].values())).items()))
        cartao = st.container(key=f"jogo_{j['id'].replace('/', '_').replace('.', '_')}")
        cols = cartao.columns([3.6, 1, 1, 1, 0.9], vertical_alignment="center")
        cols[0].markdown(f'<div class="hora">{j["hora"]}</div>'
                         f'<div class="equipa">{html.escape(j["casa"])}<br>{html.escape(j["fora"])}</div>',
                         unsafe_allow_html=True)
        for n, escolha in enumerate(escolhas):
            botao(cols[n + 1], j, mercado, escolha, "r")
        if cols[4].toggle("Mais", key=f"ver_{j['id']}"):
            grupos = MERCADOS[j["desporto"]]
            for separador, grupo in zip(cartao.tabs(list(grupos)), grupos.values()):
                with separador:
                    for nome, opcoes in grupo.items():
                        st.caption(nome)
                        linha = st.columns(5)
                        for n, escolha in enumerate(opcoes):
                            botao(linha[n % 5], j, nome, escolha, "m")
    if len(jogos) > limite:
        st.button(f"Mostrar mais jogos ({len(jogos) - limite} por ver)",
                  on_click=lambda: st.session_state.update(limite=limite + 30))

with direita:
    with st.container(border=True):
        mostrar_boletim()
    with st.container(border=True):
        st.subheader("Poisson (futebol)")
        xg_c = st.number_input("xG Casa", 0.1, 5.0, 1.5, 0.1)
        xg_f = st.number_input("xG Fora", 0.1, 5.0, 1.2, 0.1)
        if st.button("Calcular"):
            p = calcular_probabilidades_poisson(xg_c, xg_f)
            valores = {"Casa (1)": p["1X2"]["Casa"], "Empate (X)": p["1X2"]["Empate"],
                       "Fora (2)": p["1X2"]["Fora"], "1X": p["Double Chance"]["1X"],
                       "Over 2.5": p["Over/Under 2.5"]["over"], "Ambas marcam": p["BTTS"]["sim"]}
            cols = st.columns(2)
            for n, (nome, v) in enumerate(valores.items()):
                cols[n % 2].metric(nome, f"{v:.0%}")
