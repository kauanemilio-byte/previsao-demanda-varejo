"""Replay com origem rolante e a tabela da reposição.

O erro é medido no histórico censurado do gerador, igual para todos os
métodos. A cada origem o treino é só o passado (FPP3, seção 5.10). A
correção é refeita nesse passado. O alvo é a demanda verdadeira da semana
seguinte, nunca a venda e nunca a série corrigida.

A reposição é outra conta: a partir do mesmo passado, cada sinal passa a
produzir as próprias rupturas. Os dois resultados respondem perguntas
diferentes e estão nos CSVs separados.
"""

import argparse
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from demanda.corrigir import corrigir_censura
from demanda.criterios import (
    ALFA_CROSTON,
    ALFAS_ETS,
    CICLO_REVISAO,
    FOLGA_ESTOQUE,
    GAMAS_ETS,
    HORIZONTE,
    JANELA_MEDIA,
    LEAD_TIME,
    METODOS,
    METRICA_PRINCIPAL,
    MIN_TREINO,
    N_DIAS,
    N_LOJAS,
    ORDEM_CATEGORIA,
    PASSO,
    PERFIS,
    PERIODO_PROTECAO,
    ROTULOS_CATEGORIA,
    ROTULOS_METODO,
    ROTULOS_SINAL,
    SEMENTE,
    SINAIS,
)
from demanda.figuras import salvar_figuras
from demanda.metricas import agregar_metricas, escala_mase
from demanda.prever import prever
from demanda.reposicao import avaliar_reposicao
from demanda.simular import salvar_painel, simular_painel


@dataclass
class Resultado:
    painel: pd.DataFrame
    series: pd.DataFrame
    metricas: pd.DataFrame
    reposicao: pd.DataFrame
    diagnostico: pd.DataFrame
    tabelas: str


def iter_origens(n, min_treino, horizonte, passo):
    if min_treino < 2:
        raise ValueError("min_treino curto demais")
    origem = min_treino - 1
    if origem + horizonte >= n:
        raise ValueError("série curta demais para o horizonte pedido")
    while origem + horizonte < n:
        yield origem
        origem += passo


def prever_na_origem(venda, ruptura, origem, horizonte, sinal, metodo):
    """Previsão usando apenas os índices 0..origem, inclusive."""
    venda = np.asarray(venda, dtype=float)
    ruptura = np.asarray(ruptura, dtype=bool)
    treino = venda[: origem + 1]
    if sinal == "corrigida":
        treino = corrigir_censura(treino, ruptura[: origem + 1])
    elif sinal != "observada":
        raise ValueError(f"sinal desconhecido: {sinal}")
    return prever(metodo, treino, horizonte)


def avaliar_previsao(painel, horizonte, passo, min_treino, verboso=False):
    registros = []
    grupos = list(painel.groupby(["loja", "sku"], sort=False))
    for i, ((loja, sku), grupo) in enumerate(grupos, start=1):
        if verboso:
            print(f"replay {i}/{len(grupos)} {loja} {sku}", flush=True)
        grupo = grupo.sort_values("data")
        demanda = grupo["demanda"].to_numpy(dtype=float)
        venda = grupo["venda"].to_numpy(dtype=float)
        ruptura = grupo["ruptura"].to_numpy(dtype=bool)
        categoria = grupo["categoria"].iloc[0]
        for origem in iter_origens(len(demanda), min_treino, horizonte, passo):
            real = demanda[origem + 1 : origem + 1 + horizonte]
            escala = escala_mase(demanda[: origem + 1], 7)
            for sinal in SINAIS:
                for metodo in METODOS:
                    previsto = prever_na_origem(venda, ruptura, origem, horizonte, sinal, metodo)
                    erro_abs = np.abs(previsto - real)
                    soma_abs = float(erro_abs.sum())
                    if escala == escala and escala > 0:  # nan != nan
                        mase_soma = soma_abs / escala
                        n_mase = len(real)
                    else:
                        mase_soma = 0.0
                        n_mase = 0
                    registros.append(
                        {
                            "loja": loja,
                            "sku": sku,
                            "categoria": categoria,
                            "sinal": sinal,
                            "metodo": metodo,
                            "sum_abs": soma_abs,
                            "sum_y": float(real.sum()),
                            "sum_err": float((previsto - real).sum()),
                            "mase_soma": mase_soma,
                            "n_mase": n_mase,
                            "n": len(real),
                        }
                    )
    return agregar_metricas(pd.DataFrame(registros))


def resumir_series(painel):
    linhas = []
    for (loja, sku), grupo in painel.groupby(["loja", "sku"], sort=False):
        dem = float(grupo["demanda"].sum())
        linhas.append(
            {
                "loja": loja,
                "sku": sku,
                "perfil": grupo["perfil"].iloc[0],
                "categoria": grupo["categoria"].iloc[0],
                "adi": grupo["adi"].iloc[0],
                "cv2": grupo["cv2"].iloc[0],
                "demanda_media": float(grupo["demanda"].mean()),
                "taxa_ruptura": float(grupo["ruptura"].mean()),
                "fracao_perdida": float(grupo["venda_perdida"].sum()) / dem if dem else 0.0,
            }
        )
    return pd.DataFrame(linhas)


def diagnosticar(painel, series, seed, n_origens):
    dem = float(painel["demanda"].sum())
    contagem = series["categoria"].value_counts().to_dict()
    return pd.DataFrame(
        [
            {
                "semente": seed,
                "n_lojas": int(painel["loja"].nunique()),
                "n_skus": int(painel["sku"].nunique()),
                "n_dias": int(painel["data"].nunique()),
                "n_series": int(len(series)),
                "n_origens": int(n_origens),
                "taxa_dias_ruptura": float(painel["ruptura"].mean()),
                "fracao_demanda_perdida": float(painel["venda_perdida"].sum()) / dem if dem else 0.0,
                "n_suave": int(contagem.get("suave", 0)),
                "n_erratica": int(contagem.get("erratica", 0)),
                "n_intermitente": int(contagem.get("intermitente", 0)),
                "n_irregular": int(contagem.get("irregular", 0)),
                "n_insuficiente": int(contagem.get("insuficiente", 0)),
            }
        ]
    )


def criterios_da_rodada(seed, n_lojas, n_dias, min_treino, horizonte, passo):
    pares = [
        ("semente", seed),
        ("n_lojas", n_lojas),
        ("n_dias", n_dias),
        ("min_treino", min_treino),
        ("horizonte", horizonte),
        ("passo", passo),
        ("lead_time", LEAD_TIME),
        ("ciclo_revisao", CICLO_REVISAO),
        ("periodo_protecao", PERIODO_PROTECAO),
        ("folga_estoque", FOLGA_ESTOQUE),
        ("janela_media", JANELA_MEDIA),
        ("alfa_croston", ALFA_CROSTON),
        ("alfas_ets", " ".join(str(a) for a in ALFAS_ETS)),
        ("gamas_ets", " ".join(str(g) for g in GAMAS_ETS)),
        ("metrica_principal", METRICA_PRINCIPAL),
    ]
    return pd.DataFrame(pares, columns=["chave", "valor"])


def executar(
    saida=Path("resultados"),
    seed=SEMENTE,
    n_lojas=N_LOJAS,
    n_dias=N_DIAS,
    perfis=PERFIS,
    min_treino=MIN_TREINO,
    horizonte=HORIZONTE,
    passo=PASSO,
    salvar_figuras_flag=True,
    gravar_painel=False,
    verboso=False,
):
    painel = simular_painel(seed=seed, n_lojas=n_lojas, n_dias=n_dias, perfis=perfis)
    series = resumir_series(painel)
    if verboso:
        print("painel pronto; medindo previsões", flush=True)
    metricas = avaliar_previsao(painel, horizonte, passo, min_treino, verboso=verboso)
    if verboso:
        print("medindo reposição", flush=True)
    reposicao = avaliar_reposicao(painel, dia_inicio=min_treino)
    n_origens = sum(1 for _ in iter_origens(n_dias, min_treino, horizonte, passo))
    diagnostico = diagnosticar(painel, series, seed, n_origens)
    tabelas = montar_tabelas(metricas, reposicao, diagnostico, series)

    if gravar_painel:
        salvar_painel(painel, Path("dados/painel.csv"))
    if saida is not None:
        saida = Path(saida)
        saida.mkdir(parents=True, exist_ok=True)
        _csv(metricas, saida / "metricas.csv")
        _csv(reposicao, saida / "reposicao.csv")
        _csv(series, saida / "series.csv")
        _csv(diagnostico, saida / "diagnostico.csv")
        _csv(criterios_da_rodada(seed, n_lojas, n_dias, min_treino, horizonte, passo), saida / "criterios.csv")
        (saida / "tabelas.md").write_text(tabelas, encoding="utf-8")
        if salvar_figuras_flag:
            salvar_figuras(painel, metricas, reposicao, saida / "figuras")
    return Resultado(painel, series, metricas, reposicao, diagnostico, tabelas)


def _csv(df, caminho):
    df.to_csv(caminho, index=False)


def montar_tabelas(metricas, reposicao, diagnostico, series):
    d = diagnostico.iloc[0]
    partes = [
        "# Tabelas medidas",
        "",
        (
            f"Semente {int(d['semente'])}. {int(d['n_series'])} séries, "
            f"{int(d['n_dias'])} dias, {int(d['n_origens'])} origens. "
            f"Dias com ruptura: {_pct(d['taxa_dias_ruptura'])}. "
            f"Demanda perdida: {_pct(d['fracao_demanda_perdida'])}."
        ),
        "",
        _tabela_categorias(series),
        "",
        "## WMAPE, MASE e viés no agregado",
        "",
        _tabela_principal(metricas),
        "",
        _frase_ganhos(metricas),
        "",
        "## WMAPE por categoria",
        "",
        _tabela_por_categoria(metricas),
        "",
        "## Reposição",
        "",
        _tabela_reposicao(reposicao),
        "",
    ]
    return "\n".join(partes)


def _tabela_categorias(series):
    linhas = ["| Categoria | Séries | Dias com ruptura | Demanda perdida |", "|---|---:|---:|---:|"]
    for categoria in ORDEM_CATEGORIA:
        if categoria == "todas":
            bloco = series
            nome = "Todas"
        else:
            bloco = series[series["categoria"] == categoria]
            nome = ROTULOS_CATEGORIA.get(categoria, categoria)
        if bloco.empty:
            continue
        # taxa de ruptura é média de séries; a perdida volta a ponderar volume
        peso = bloco["demanda_media"]
        perdida = float(np.average(bloco["fracao_perdida"], weights=peso)) if peso.sum() else 0.0
        linhas.append(
            f"| {nome} | {len(bloco)} | {_pct(bloco['taxa_ruptura'].mean())} | {_pct(perdida)} |"
        )
    return "\n".join(linhas)


def _tabela_principal(metricas):
    cab = (
        "| Método | WMAPE observada | WMAPE corrigida | Δ WMAPE (p.p.) | "
        "MASE observada | MASE corrigida | Viés observada | Viés corrigida |"
    )
    linhas = [cab, "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for metodo in METODOS:
        o = _linha(metricas, "todas", "observada", metodo)
        c = _linha(metricas, "todas", "corrigida", metodo)
        delta = 100 * (c["wmape"] - o["wmape"])
        linhas.append(
            "| {m} | {wo} | {wc} | {d} | {mo} | {mc} | {vo} | {vc} |".format(
                m=ROTULOS_METODO[metodo],
                wo=_pct(o["wmape"]),
                wc=_pct(c["wmape"]),
                d=_num(delta, 1),
                mo=_num(o["mase"], 2),
                mc=_num(c["mase"], 2),
                vo=_pct(o["vies"]),
                vc=_pct(c["vies"]),
            )
        )
    return "\n".join(linhas)


def _tabela_por_categoria(metricas):
    linhas = [
        "| Categoria | Método | WMAPE observada | WMAPE corrigida | Δ WMAPE (p.p.) |",
        "|---|---|---:|---:|---:|",
    ]
    for categoria in ORDEM_CATEGORIA:
        if categoria == "todas":
            continue
        for metodo in METODOS:
            bloco = metricas[
                (metricas["categoria"] == categoria)
                & (metricas["sinal"] == "observada")
                & (metricas["metodo"] == metodo)
            ]
            if bloco.empty:
                continue
            o = _linha(metricas, categoria, "observada", metodo)
            c = _linha(metricas, categoria, "corrigida", metodo)
            delta = 100 * (c["wmape"] - o["wmape"])
            linhas.append(
                f"| {ROTULOS_CATEGORIA[categoria]} | {ROTULOS_METODO[metodo]} | "
                f"{_pct(o['wmape'])} | {_pct(c['wmape'])} | {_num(delta, 1)} |"
            )
    return "\n".join(linhas)


def _tabela_reposicao(reposicao):
    linhas = [
        "| Sinal | Método | Atendimento | Dias com ruptura | Cobertura (dias) |",
        "|---|---|---:|---:|---:|",
    ]
    ordem = [(s, m) for s in SINAIS for m in METODOS] + [("referencia", "media_verdadeira_treino")]
    for sinal, metodo in ordem:
        bloco = reposicao[(reposicao["sinal"] == sinal) & (reposicao["metodo"] == metodo)]
        if bloco.empty:
            continue
        row = bloco.iloc[0]
        linhas.append(
            f"| {ROTULOS_SINAL[sinal]} | {ROTULOS_METODO[metodo]} | "
            f"{_pct(row['taxa_atendimento'])} | {_pct(row['fracao_dias_ruptura'])} | "
            f"{_num(row['cobertura_dias'], 2)} |"
        )
    return "\n".join(linhas)


def _frase_ganhos(metricas):
    ganhos = 0
    for metodo in METODOS:
        o = _linha(metricas, "todas", "observada", metodo)
        c = _linha(metricas, "todas", "corrigida", metodo)
        if c["wmape"] < o["wmape"]:
            ganhos += 1
    return (
        f"A correção reduziu o WMAPE agregado em {ganhos} de {len(METODOS)} métodos. "
        "Δ negativo significa que a série corrigida errou menos que a venda observada."
    )


def _linha(metricas, categoria, sinal, metodo):
    bloco = metricas[
        (metricas["categoria"] == categoria)
        & (metricas["sinal"] == sinal)
        & (metricas["metodo"] == metodo)
    ]
    if bloco.empty:
        raise KeyError(f"sem métrica para {categoria}/{sinal}/{metodo}")
    return bloco.iloc[0]


def _num(x, casas):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    return f"{x:.{casas}f}".replace(".", ",")


def _pct(x):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    return _num(100 * x, 1) + "%"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Roda o replay e a reposição nos dados sintéticos.")
    parser.add_argument("--seed", type=int, default=SEMENTE)
    parser.add_argument("--saida", type=Path, default=Path("resultados"))
    args = parser.parse_args(argv)
    resultado = executar(
        saida=args.saida,
        seed=args.seed,
        gravar_painel=True,
        verboso=True,
    )
    print(resultado.tabelas)


if __name__ == "__main__":
    main()
