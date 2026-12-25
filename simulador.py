import streamlit as st

from analyzer import poisson_pmf
from database import buscar_palpites

MAX_JOGOS = 10
PARTE = {"1ª": 0.45, "2ª": 0.55}  # hipótese: fatia dos golos em cada parte


def condicao(escolha):
    """Devolve uma função (golos_casa, golos_fora) -> bool, ou None se não der para calcular."""
    fixas = {
        "1": lambda i, j: i > j, "X": lambda i, j: i == j, "2": lambda i, j: i < j,
        "1X": lambda i, j: i >= j, "X2": lambda i, j: i <= j, "12": lambda i, j: i != j,
        "Casa -1": lambda i, j: i - 1 > j, "Casa +1": lambda i, j: i + 1 > j,
        "Fora -1": lambda i, j: j - 1 > i, "Fora +1": lambda i, j: j + 1 > i,
        "BTTS Sim": lambda i, j: i > 0 and j > 0, "BTTS Não": lambda i, j: i == 0 or j == 0,
        "Golo Casa": lambda i, j: i > 0, "Golo Fora": lambda i, j: j > 0,
    }
    if escolha.startswith("Over "):
        linha = float(escolha[5:])
        return lambda i, j: i + j > linha
    if escolha.startswith("Under "):
        linha = float(escolha[6:])
        return lambda i, j: i + j < linha
    return fixas.get(escolha)


def prob_golos(condicoes, xg_casa, xg_fora):
    """Probabilidade de todas as condições do mesmo período acontecerem juntas."""
    casa = [poisson_pmf(i, xg_casa) for i in range(16)]
    fora = [poisson_pmf(j, xg_fora) for j in range(16)]
    certo = sum(a * b for i, a in enumerate(casa) for j, b in enumerate(fora)
                if all(c(i, j) for c in condicoes))
    return certo / (sum(casa) * sum(fora))


def simular(dono, ligas):
    st.subheader("Simulador de aposta")
    df = buscar_palpites(dono=dono)
    if df.empty:
        st.info("Escolha palpites na secção Jogos e volte aqui.")
        return
    grupos = list(df.groupby(["data", "liga", "jogo"], sort=True))
    if len(grupos) > MAX_JOGOS:
        st.warning(f"Só entram os primeiros {MAX_JOGOS} jogos.")

    total = 1.0
    for (data, liga, jogo), linhas in grupos[:MAX_JOGOS]:
        chave = f"sim_{data}_{liga}_{jogo}"
        futebol = ligas.get(liga, ("", "Futebol"))[1] == "Futebol"
        periodos, manuais = {}, []
        for p in linhas.itertuples():
            periodo, escolha = "total", p.palpite
            if escolha[:2] in PARTE:
                periodo, escolha = escolha[:2], escolha[3:].replace("Parte ", "")
            c = condicao(escolha) if futebol else None
            if c:
                periodos.setdefault(periodo, []).append(c)
            else:
                manuais.append(p)
        with st.container(border=True):
            st.text(f"{jogo} ({liga})\n" + ", ".join(linhas["palpite"]))
            prob = 1.0
            if periodos:
                a, b = st.columns(2)
                xc = a.number_input("Golos esperados casa", 0.1, 5.0, 1.5, 0.1, key=chave + "c")
                xf = b.number_input("Golos esperados fora", 0.1, 5.0, 1.2, 0.1, key=chave + "f")
                for periodo, conds in periodos.items():
                    fatia = PARTE.get(periodo, 1.0)
                    prob *= prob_golos(conds, xc * fatia, xf * fatia)
            for p in manuais:
                prob *= st.number_input(f"A sua estimativa para {p.mercado}: {p.palpite} (%)",
                                        1, 99, 50, key=f"sim_m{p.id}") / 100
            st.caption(f"Probabilidade neste jogo: {prob:.1%}")
        total *= prob

    st.divider()
    a, b = st.columns(2)
    valor = a.number_input("Valor da aposta (Kz)", 100, 10_000_000, 1000, 100, key="sim_valor")
    odd = b.number_input("Odd total oferecida", 1.01, 100_000.0, 2.0, 0.1, key="sim_odd")
    a, b, c = st.columns(3)
    a.metric("Chance de ganhar", f"{total:.2%}")
    b.metric("Chance de perder", f"{1 - total:.2%}")
    c.metric("Odd justa", f"{1 / total:.2f}" if total > 0 else "-")
    if total == 0:
        st.error("Estes palpites contradizem-se: a aposta não pode ganhar.")
    a, b, c = st.columns(3)
    a.metric("Lucro se ganhar", f"{valor * (odd - 1):,.0f} Kz")
    b.metric("Perda se falhar", f"{valor:,.0f} Kz")
    c.metric("Resultado médio", f"{valor * (total * odd - 1):,.0f} Kz")
    st.caption("É uma estimativa, não uma previsão, e nenhum dinheiro é apostado. "
               "Depende dos valores que introduzir; o resultado médio é o que se esperaria "
               "por aposta se a repetisse muitas vezes.")
