import math


def poisson_pmf(k, lam):
    if lam <= 0:
        return 1.0 if k == 0 else 0.0
    return math.exp(-lam) * (lam ** k) / math.factorial(k)


def calcular_probabilidades_poisson(lam_casa, lam_fora, max_golos=25):
    casa = [poisson_pmf(i, lam_casa) for i in range(max_golos + 1)]
    fora = [poisson_pmf(j, lam_fora) for j in range(max_golos + 1)]
    matriz = {(i, j): pc * pf for i, pc in enumerate(casa) for j, pf in enumerate(fora)}
    total = sum(matriz.values())  # normaliza o pouco que fica acima de max_golos

    def prob(condicao):
        return sum(p for (i, j), p in matriz.items() if condicao(i, j)) / total

    p_casa = prob(lambda i, j: i > j)
    p_empate = prob(lambda i, j: i == j)
    p_fora = prob(lambda i, j: i < j)
    btts = prob(lambda i, j: i > 0 and j > 0)

    resultado = {
        "1X2": {"Casa": p_casa, "Empate": p_empate, "Fora": p_fora},
        "Double Chance": {"1X": p_casa + p_empate, "X2": p_empate + p_fora, "12": p_casa + p_fora},
        "BTTS": {"sim": btts, "nao": 1 - btts},
        "Golos Equipa": {"casa": prob(lambda i, j: i > 0), "fora": prob(lambda i, j: j > 0)},
    }
    for linha in (0.5, 1.5, 2.5, 3.5, 4.5):
        over = prob(lambda i, j: i + j > linha)
        resultado[f"Over/Under {linha}"] = {"over": over, "under": 1 - over}

    return {m: {k: round(v, 4) for k, v in d.items()} for m, d in resultado.items()}