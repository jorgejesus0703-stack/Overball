import streamlit as st

from database import buscar_palpites
from motor import analisar_futebol, analisar_outros, carregar_classificacoes

MAX_JOGOS = 10


def simular(dono, ligas, jogos):
    st.subheader("Simulador de aposta")
    df = buscar_palpites(dono=dono)
    if df.empty:
        st.info("Escolha palpites na secção Jogos e volte aqui.")
        return
    grupos = list(df.groupby(["data", "liga", "jogo"], sort=True))[:MAX_JOGOS]
    info = {(j["data"], j["liga"], f"{j['casa']} vs {j['fora']}"): j for j in jogos}
    caminhos = {ligas[liga][0] for (_, liga, _), _ in grupos
                if liga in ligas and not ligas[liga][0].startswith("tennis")}
    with st.spinner("A analisar os jogos..."):
        tabelas = carregar_classificacoes(caminhos)

    chance, odd_total, linhas_html = 1.0, 1.0, []
    for (data, liga, nome), linhas in grupos:
        caminho, desporto = ligas.get(liga, ("", "Futebol"))
        casa, _, fora = nome.partition(" vs ")
        mercado = info.get((data, liga, nome), {}).get("odds", {})
        tabela = tabelas.get(caminho, {})
        escolhas = list(zip(linhas["mercado"], linhas["palpite"]))
        if desporto == "Futebol":
            prob, fonte = analisar_futebol(escolhas, casa, fora, tabela, mercado)
        else:
            prob, fonte = analisar_outros(escolhas, desporto, casa, fora, tabela, mercado)

        # Odd real quando há um só palpite de vencedor e a ESPN a publica
        lado = {"Casa": "1", "Fora": "2", "Jogador 1": "1", "Jogador 2": "2"}
        real = None
        if len(escolhas) == 1:
            real = mercado.get(lado.get(escolhas[0][1], escolhas[0][1]))
        if prob < 0.0005:
            st.error(f"{nome}: estes palpites contradizem-se ou são quase impossíveis. Retire um.")
            return
        odd = real or 1 / prob
        origem = f"odd de {mercado['casa_nome']}" if real else f"odd estimada ({fonte})"
        chance *= prob
        odd_total *= odd
        with st.container(border=True):
            st.text(f"{nome} ({liga})\n" + ", ".join(linhas["palpite"]))
            a, b = st.columns(2)
            a.metric("Probabilidade", f"{prob:.0%}")
            b.metric("Odd", f"{odd:.2f}")
            st.caption(origem)

    st.divider()
    st.session_state.setdefault("sim_valor", 1000)
    valor = st.number_input("Valor a simular (Kz)", 100, 10_000_000, step=100, key="sim_valor")
    a, b = st.columns(2)
    a.metric("Chance de ganhar", f"{chance:.2%}")
    b.metric("Chance de perder", f"{1 - chance:.2%}")
    a, b = st.columns(2)
    a.metric("Odd total", f"{odd_total:,.2f}")
    b.metric("Valor total a receber", f"{valor * odd_total:,.0f} Kz")
    st.caption("Simulação: nenhum dinheiro é apostado. As odds estimadas não são de uma casa "
               "de apostas, e o valor real pago pode ser diferente.")
