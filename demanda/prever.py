"""Previsores pontuais para demanda diária, inclusive intermitente.

Métodos, todos definidos antes do replay:
- ingênuo e ingênuo sazonal (FPP3, seção 5.2);
- média móvel;
- ETS aditivo sem tendência, ETS(A,N,A), com grade de alfa e gama (FPP3, cap. 8);
- Croston (1972) e a aproximação SBA de Syntetos e Boylan (2005).

A previsão é truncada em zero porque demanda não é negativa. O ETS aditivo
pode cruzar zero por causa da sazonalidade; o truncamento está declarado
em `criterios` como limite do modelo, não como um ajuste posterior ao erro.
"""

import numpy as np

from demanda.criterios import ALFA_CROSTON, ALFAS_ETS, GAMAS_ETS, JANELA_MEDIA, M_SAZONAL


def componentes_croston(serie, alfa):
    """Tamanho z e intervalo p de Croston.

    A cada dia com demanda positiva, z e p são suavizados. O intervalo p
    conta os dias desde a demanda anterior, inclusive o dia da demanda.
    Zeros no fim da série não atualizam p: o próximo intervalo só entra
    quando a demanda volta. É uma limitação conhecida do Croston clássico.
    """
    if not 0 < alfa < 1:
        raise ValueError("alfa de Croston precisa estar entre 0 e 1")
    z = None
    p = None
    desde = 0
    for valor in np.asarray(serie, dtype=float):
        desde += 1
        if valor > 0:
            if z is None:
                z = float(valor)
                p = float(desde)
            else:
                z = alfa * float(valor) + (1.0 - alfa) * z
                p = alfa * float(desde) + (1.0 - alfa) * p
            desde = 0
    return z, p


def prever(metodo, serie, horizonte):
    serie = np.asarray(serie, dtype=float)
    if horizonte < 1:
        raise ValueError("horizonte precisa ser positivo")
    if len(serie) == 0:
        return np.zeros(horizonte)

    if metodo == "ingenuo":
        previsto = np.repeat(float(serie[-1]), horizonte)
    elif metodo == "ingenuo_sazonal":
        previsto = _ingenuo_sazonal(serie, horizonte, M_SAZONAL)
    elif metodo == "media_movel":
        janela = serie[-JANELA_MEDIA:]
        previsto = np.repeat(float(np.mean(janela)), horizonte)
    elif metodo == "ets":
        previsto = _ets_aditivo(serie, horizonte)
    elif metodo == "croston":
        previsto = np.repeat(_taxa_croston(serie, correcao_sba=False), horizonte)
    elif metodo == "sba":
        previsto = np.repeat(_taxa_croston(serie, correcao_sba=True), horizonte)
    else:
        raise ValueError(f"método desconhecido: {metodo}")
    return np.maximum(previsto, 0.0)


def _taxa_croston(serie, correcao_sba):
    z, p = componentes_croston(serie, ALFA_CROSTON)
    if z is None or p <= 0:
        return 0.0
    taxa = z / p
    if correcao_sba:
        # Syntetos e Boylan (2005): o Croston fica alto por um fator próximo de 1/(1-alfa/2).
        taxa *= 1.0 - ALFA_CROSTON / 2.0
    return float(taxa)


def _ingenuo_sazonal(serie, horizonte, periodo):
    if len(serie) < periodo:
        return np.repeat(float(serie[-1]), horizonte)
    ultimo = len(serie) - 1
    previsto = np.empty(horizonte)
    for h in range(1, horizonte + 1):
        mesmo_dia = (len(serie) + h - 1) % periodo
        fonte = ultimo - (ultimo - mesmo_dia) % periodo
        previsto[h - 1] = serie[fonte]
    return previsto


def _ets_aditivo(serie, horizonte):
    periodo = M_SAZONAL
    if len(serie) < 2 * periodo:
        janela = serie[-JANELA_MEDIA:]
        return np.repeat(float(np.mean(janela)), horizonte)

    melhor_sse = None
    melhor = None
    for alfa in ALFAS_ETS:
        for gama in GAMAS_ETS:
            sse, nivel, sazonal = _hw_ajustar(serie, alfa, gama, periodo)
            if melhor_sse is None or sse < melhor_sse:
                melhor_sse = sse
                melhor = (nivel, sazonal)
    nivel, sazonal = melhor
    previsto = np.empty(horizonte)
    for h in range(1, horizonte + 1):
        previsto[h - 1] = nivel + sazonal[(len(serie) + h - 1) % periodo]
    return previsto


def _hw_ajustar(serie, alfa, gama, periodo):
    n_init = 2 * periodo
    nivel = float(np.mean(serie[:n_init]))
    sazonal = np.empty(periodo)
    for i in range(periodo):
        sazonal[i] = float(np.mean(serie[i:n_init:periodo]) - nivel)

    sse = 0.0
    for t, valor in enumerate(serie):
        i = t % periodo
        erro = float(valor) - (nivel + sazonal[i])
        sse += erro * erro
        nivel = nivel + alfa * erro
        sazonal[i] = sazonal[i] + gama * erro

    ajuste = float(np.mean(sazonal))
    sazonal = sazonal - ajuste
    nivel = nivel + ajuste
    return sse, nivel, sazonal
