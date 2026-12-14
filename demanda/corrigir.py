"""Imputação da demanda censurada pela ruptura.

A venda é o mínimo entre a demanda e o estoque. No dia de ruptura a demanda
é pelo menos a venda, e o excesso não aparece. A correção troca a venda
desse dia pela média das vendas do mesmo dia da semana em que não houve
ruptura, se essa média for maior do que a venda. Dias sem ruptura ficam
como estão.

A média dos dias com estoque ainda é puxada para baixo: a ruptura é mais
comum quando a demanda é alta. O método não estima a cauda perdida acima
de uma venda que já foi alta.
"""

import numpy as np


def corrigir_censura(venda, ruptura):
    venda = np.asarray(venda, dtype=float)
    ruptura = np.asarray(ruptura, dtype=bool)
    if len(venda) != len(ruptura):
        raise ValueError("venda e ruptura precisam ter o mesmo tamanho")
    corrigida = venda.copy()
    if len(venda) == 0 or not ruptura.any():
        return corrigida

    semana = np.arange(len(venda)) % 7
    livres = ~ruptura
    media_global = float(venda[livres].mean()) if livres.any() else None
    for dia in range(7):
        alvo = (semana == dia) & ruptura
        if not alvo.any():
            continue
        base = (semana == dia) & livres
        if base.any():
            media = float(venda[base].mean())
        elif media_global is not None:
            media = media_global
        else:
            continue
        corrigida[alvo] = np.maximum(venda[alvo], media)
    return corrigida
