"""WMAPE, MASE e viés contra a demanda verdadeira.

WMAPE = soma |real − previsto| / soma real. Pondera pelo volume: a série
que vende mais pesa mais. É a métrica principal da pergunta.

MASE (FPP3, seção 5.8): o erro absoluto dividido pelo erro médio do ingênuo
sazonal dentro do treino. Na agregação, cada série pesa igual, porque o
MASE já tirou a escala.

Viés = soma (previsto − real) / soma real. Positivo significa previsão alta.
"""

import math

import numpy as np
import pandas as pd

from demanda.criterios import METODOS, ORDEM_CATEGORIA, SINAIS


def escala_mase(serie, periodo):
    serie = np.asarray(serie, dtype=float)
    if len(serie) <= periodo:
        return math.nan
    escala = float(np.mean(np.abs(serie[periodo:] - serie[:-periodo])))
    if escala <= 0:
        return math.nan
    return escala


def wmape(real, previsto):
    real = np.asarray(real, dtype=float)
    previsto = np.asarray(previsto, dtype=float)
    soma = float(np.sum(real))
    if soma <= 0:
        return math.nan
    return float(np.sum(np.abs(real - previsto)) / soma)


def vies(real, previsto):
    real = np.asarray(real, dtype=float)
    previsto = np.asarray(previsto, dtype=float)
    soma = float(np.sum(real))
    if soma <= 0:
        return math.nan
    return float(np.sum(previsto - real) / soma)


def agregar_metricas(registros):
    """Agrega erros por origem até série, e de série até categoria.

    `registros` traz, por origem, somas já calculadas: sum_abs, sum_y,
    sum_err, mase_soma e n_mase. O WMAPE da categoria soma os volumes.
    O MASE da categoria é a média simples dos MASEs das séries.
    """
    if registros.empty:
        return pd.DataFrame(
            columns=["categoria", "sinal", "metodo", "wmape", "mase", "vies", "n_series", "n_pontos"]
        )

    chaves = ["loja", "sku", "categoria", "sinal", "metodo"]
    serie = registros.groupby(chaves, as_index=False)[
        ["sum_abs", "sum_y", "sum_err", "mase_soma", "n_mase", "n"]
    ].sum()
    serie["mase"] = np.where(serie["n_mase"] > 0, serie["mase_soma"] / serie["n_mase"], np.nan)

    presentes = set(serie["categoria"])
    ordem = ["todas"] + [c for c in ORDEM_CATEGORIA if c != "todas" and c in presentes]
    linhas = []
    for categoria in ordem:
        bloco_cat = serie if categoria == "todas" else serie[serie["categoria"] == categoria]
        for metodo in METODOS:
            for sinal in SINAIS:
                bloco = bloco_cat[(bloco_cat["metodo"] == metodo) & (bloco_cat["sinal"] == sinal)]
                if bloco.empty:
                    continue
                soma_y = float(bloco["sum_y"].sum())
                linhas.append(
                    {
                        "categoria": categoria,
                        "sinal": sinal,
                        "metodo": metodo,
                        "wmape": float(bloco["sum_abs"].sum()) / soma_y if soma_y else np.nan,
                        "mase": float(bloco["mase"].mean(skipna=True)),
                        "vies": float(bloco["sum_err"].sum()) / soma_y if soma_y else np.nan,
                        "n_series": int(len(bloco)),
                        "n_pontos": int(bloco["n"].sum()),
                    }
                )
    return pd.DataFrame(linhas)
