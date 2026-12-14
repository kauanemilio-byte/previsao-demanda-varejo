"""Três figuras: uma série com ruptura, o erro dos métodos e a reposição."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from demanda.corrigir import corrigir_censura
from demanda.criterios import METODOS, ROTULOS_METODO

COR_OBS = "#3B6D8C"
COR_CORR = "#E07A3D"
COR_DEM = "#2F6B4F"
COR_RUPT = "#C44536"
COR_REF = "#5C5C5C"


def salvar_figuras(painel, metricas, reposicao, pasta):
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    _estilo()
    _serie_exemplo(painel, pasta / "serie_exemplo.png")
    _erro(metricas, pasta / "wmape.png")
    _reposicao(reposicao, pasta / "reposicao.png")


def _estilo():
    plt.rcParams.update(
        {
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.25,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "font.size": 11,
            "axes.unicode_minus": False,
        }
    )


def _serie_exemplo(painel, caminho):
    resumo = painel.groupby(["loja", "sku"], as_index=False).agg(
        rupturas=("ruptura", "sum"),
        media=("demanda", "mean"),
    )
    candidatos = resumo[resumo["media"] >= 1]
    if candidatos.empty:
        candidatos = resumo
    escolha = candidatos.sort_values(["rupturas", "media"], ascending=False).iloc[0]
    grupo = painel[(painel["loja"] == escolha["loja"]) & (painel["sku"] == escolha["sku"])]
    grupo = grupo.sort_values("data")
    venda = grupo["venda"].to_numpy(dtype=float)
    demanda = grupo["demanda"].to_numpy(dtype=float)
    ruptura = grupo["ruptura"].to_numpy(dtype=bool)
    # Correção com o histórico inteiro: é o que a última origem enxerga.
    corrigida = corrigir_censura(venda, ruptura)
    inicio, fim = _janela_densa(ruptura, 56)
    datas = pd.to_datetime(grupo["data"].iloc[inicio:fim])
    eixo = np.arange(fim - inicio)
    fig, ax = plt.subplots(figsize=(10, 5.0), layout="constrained")
    ax.plot(eixo, demanda[inicio:fim], color=COR_DEM, label="Demanda verdadeira", linewidth=1.6)
    ax.plot(eixo, venda[inicio:fim], color=COR_OBS, label="Venda observada", linewidth=1.4)
    ax.plot(
        eixo,
        corrigida[inicio:fim],
        color=COR_CORR,
        label="Demanda corrigida",
        linewidth=1.2,
        linestyle="--",
    )
    mascara = ruptura[inicio:fim]
    if mascara.any():
        ax.scatter(
            eixo[mascara],
            venda[inicio:fim][mascara],
            color=COR_RUPT,
            s=18,
            zorder=3,
            label="Dia com ruptura",
        )
    marcas = list(range(0, len(eixo), 7))
    ax.set_xticks(marcas)
    ax.set_xticklabels([datas.iloc[i].strftime("%Y-%m-%d") for i in marcas], rotation=20, ha="right")
    categoria = grupo["categoria"].iloc[0]
    ax.set_title(f"{escolha['loja']} · {escolha['sku']} · {categoria}")
    ax.set_ylabel("Unidades")
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside upper center", ncol=4, frameon=False)
    fig.savefig(caminho, dpi=140)
    plt.close(fig)


def _janela_densa(ruptura, tamanho):
    n = len(ruptura)
    if n <= tamanho:
        return 0, n
    soma = np.convolve(ruptura.astype(float), np.ones(tamanho), mode="valid")
    inicio = int(np.argmax(soma))
    return inicio, inicio + tamanho


def _erro(metricas, caminho):
    todas = metricas[metricas["categoria"] == "todas"].set_index(["sinal", "metodo"])
    obs, corr = [], []
    vies_obs, vies_corr = [], []
    for metodo in METODOS:
        obs.append(100 * float(todas.loc[("observada", metodo), "wmape"]))
        corr.append(100 * float(todas.loc[("corrigida", metodo), "wmape"]))
        vies_obs.append(100 * float(todas.loc[("observada", metodo), "vies"]))
        vies_corr.append(100 * float(todas.loc[("corrigida", metodo), "vies"]))
    rotulos = [ROTULOS_METODO[m] for m in METODOS]
    x = np.arange(len(METODOS))
    largura = 0.36
    fig, eixos = plt.subplots(2, 1, figsize=(10, 7.6), sharex=True, layout="constrained")
    eixos[0].bar(x - largura / 2, obs, largura, color=COR_OBS, label="Venda observada")
    eixos[0].bar(x + largura / 2, corr, largura, color=COR_CORR, label="Demanda corrigida")
    eixos[0].set_ylabel("WMAPE (%)")
    eixos[0].set_title("Erro contra a demanda verdadeira")
    handles, labels = eixos[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside upper center", ncol=2, frameon=False)
    eixos[1].bar(x - largura / 2, vies_obs, largura, color=COR_OBS)
    eixos[1].bar(x + largura / 2, vies_corr, largura, color=COR_CORR)
    eixos[1].axhline(0, color="#222222", linewidth=0.8)
    eixos[1].set_ylabel("Viés (%)")
    eixos[1].set_xticks(x)
    eixos[1].set_xticklabels(rotulos, rotation=15, ha="right")
    fig.savefig(caminho, dpi=140)
    plt.close(fig)


def _reposicao(reposicao, caminho):
    base = reposicao[reposicao["sinal"].isin(["observada", "corrigida"])]
    obs = base[base["sinal"] == "observada"].set_index("metodo").reindex(METODOS)
    corr = base[base["sinal"] == "corrigida"].set_index("metodo").reindex(METODOS)
    ref = reposicao[reposicao["sinal"] == "referencia"]
    rotulos = [ROTULOS_METODO[m] for m in METODOS]
    x = np.arange(len(METODOS))
    largura = 0.36
    fig, eixos = plt.subplots(2, 1, figsize=(10, 7.8), sharex=True, layout="constrained")
    paineis = (
        (eixos[0], "taxa_atendimento", 100, "Taxa de atendimento (%)"),
        (eixos[1], "cobertura_dias", 1, "Cobertura (dias de demanda)"),
    )
    for ax, coluna, fator, ylabel in paineis:
        ax.bar(x - largura / 2, obs[coluna] * fator, largura, color=COR_OBS, label="Venda observada")
        ax.bar(x + largura / 2, corr[coluna] * fator, largura, color=COR_CORR, label="Demanda corrigida")
        if len(ref) == 1 and np.isfinite(ref.iloc[0][coluna]):
            ax.axhline(
                float(ref.iloc[0][coluna]) * fator,
                color=COR_REF,
                linestyle="--",
                linewidth=1.2,
                label="Média verdadeira do treino",
            )
        ax.set_ylabel(ylabel)
    eixos[0].set_title("Reposição em circuito fechado")
    handles, labels = eixos[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside upper center", ncol=3, frameon=False)
    eixos[1].set_xticks(x)
    eixos[1].set_xticklabels(rotulos, rotation=15, ha="right")
    fig.savefig(caminho, dpi=140)
    plt.close(fig)
