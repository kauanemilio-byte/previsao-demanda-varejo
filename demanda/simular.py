"""Simulador de demanda diária por loja e item, com ruptura.

A demanda verdadeira é um processo de Bernoulli-gama: em cada dia pode não
haver demanda e, quando há, o tamanho segue uma gama com sazonalidade
semanal e uma tendência leve. O estoque é um nível de pedido fixo, calibrado
na média teórica da série e apertado pela folga em `criterios`. A venda é o
mínimo entre demanda e estoque. A demanda verdadeira fica guardada para a
avaliação; os previsores não a recebem.

Lojas e itens têm nomes genéricos (loja-01, sku-01). Não há preço.
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from demanda.criterios import (
    CICLO_REVISAO,
    DATA_INICIO,
    FATORES_LOJA,
    FOLGA_ESTOQUE,
    LEAD_TIME,
    LIMIAR_ADI,
    LIMIAR_CV2,
    N_DIAS,
    N_LOJAS,
    PERFIS,
    PERIODO_PROTECAO,
    SAZONALIDADE_SEMANAL,
    SEMENTE,
)


def classificar_demanda(demanda):
    """Categoria de Syntetos, Boylan e Croston (2005) na demanda verdadeira.

    ADI é o intervalo médio entre dias com demanda. CV² é o quadrado do
    coeficiente de variação do tamanho nesses dias. A categoria só descreve
    a série; nenhum previsor a recebe como entrada.
    """
    y = np.asarray(demanda, dtype=float)
    idx = np.flatnonzero(y > 0)
    if len(idx) < 2:
        return {"categoria": "insuficiente", "adi": np.nan, "cv2": np.nan}
    adi = float(np.mean(np.diff(idx)))
    tamanhos = y[idx]
    media = float(np.mean(tamanhos))
    if media <= 0:
        return {"categoria": "insuficiente", "adi": adi, "cv2": np.nan}
    cv2 = float((np.std(tamanhos, ddof=1) / media) ** 2)
    if adi > LIMIAR_ADI and cv2 > LIMIAR_CV2:
        categoria = "irregular"
    elif adi > LIMIAR_ADI:
        categoria = "intermitente"
    elif cv2 > LIMIAR_CV2:
        categoria = "erratica"
    else:
        categoria = "suave"
    return {"categoria": categoria, "adi": adi, "cv2": cv2}


def gerar_demanda(rng, n_dias, perfil, fator_loja):
    if not 0 < perfil.p < 1:
        raise ValueError(f"probabilidade inválida no perfil {perfil.nome}")
    if perfil.media <= 0 or perfil.cv <= 0:
        raise ValueError(f"tamanho inválido no perfil {perfil.nome}")
    semana = np.arange(n_dias) % 7
    saz = np.asarray(SAZONALIDADE_SEMANAL, dtype=float)[semana]
    tendencia = 1.0 + perfil.tendencia * (np.arange(n_dias) / (n_dias - 1))
    media_t = perfil.media * fator_loja * saz * tendencia
    # Média da gama = shape * scale. scale = média / shape para a média sair media_t.
    shape = 1.0 / (perfil.cv ** 2)
    bruto = rng.gamma(shape, media_t / shape)
    tamanho = np.maximum(1, np.rint(bruto)).astype(int)
    ocorre = rng.random(n_dias) < perfil.p
    return np.where(ocorre, tamanho, 0).astype(int)


def nivel_de_pedido(perfil, fator_loja):
    """Nível fixo do gerador, na média teórica, não na amostra realizada."""
    media = perfil.p * perfil.media * fator_loja * (1.0 + perfil.tendencia / 2.0)
    return max(1, int(np.rint(media * PERIODO_PROTECAO * FOLGA_ESTOQUE)))


def aplicar_estoque(demanda, nivel_pedido, lead_time, ciclo_revisao, estoque_inicial):
    """Revisão periódica. O pedido chega no começo do dia, antes da venda.

    Dia de revisão: t % ciclo == 0 (segunda, se a série começa numa segunda
    e o ciclo é 7). A posição de estoque é o que está na loja mais o que
    está a caminho.
    """
    demanda = np.asarray(demanda, dtype=int)
    n = len(demanda)
    venda = np.zeros(n, dtype=int)
    perdida = np.zeros(n, dtype=int)
    estoque = np.zeros(n, dtype=int)
    ruptura = np.zeros(n, dtype=bool)
    on_hand = int(estoque_inicial)
    pendente = 0
    chegadas = {}
    for t in range(n):
        chegou = int(chegadas.pop(t, 0))
        on_hand += chegou
        pendente -= chegou
        if t % ciclo_revisao == 0:
            bruto = max(0.0, float(nivel_pedido) - on_hand - pendente)
            pedido = int(np.rint(bruto))
            if pedido > 0:
                if lead_time <= 0:
                    on_hand += pedido
                else:
                    destino = t + lead_time
                    chegadas[destino] = chegadas.get(destino, 0) + pedido
                    pendente += pedido
        venda[t] = min(int(demanda[t]), on_hand)
        perdida[t] = int(demanda[t]) - venda[t]
        ruptura[t] = perdida[t] > 0
        on_hand -= venda[t]
        if on_hand < 0:
            raise RuntimeError("estoque ficou negativo")
        estoque[t] = on_hand
    return venda, perdida, estoque, ruptura


def simular_painel(
    seed=SEMENTE,
    n_lojas=N_LOJAS,
    n_dias=N_DIAS,
    perfis=PERFIS,
    fatores_loja=FATORES_LOJA,
):
    if DATA_INICIO.weekday() != 0:
        raise ValueError("DATA_INICIO precisa ser uma segunda-feira")
    if n_lojas > len(fatores_loja):
        raise ValueError("há mais lojas do que fatores em criterios.FATORES_LOJA")
    if n_dias < 14:
        raise ValueError("n_dias curto demais para a sazonalidade semanal")

    filhos = np.random.SeedSequence(seed).spawn(n_lojas * len(perfis))
    datas = pd.date_range(DATA_INICIO, periods=n_dias, freq="D")
    partes = []
    k = 0
    for i_loja in range(n_lojas):
        fator = float(fatores_loja[i_loja])
        for i_sku, perfil in enumerate(perfis):
            rng = np.random.default_rng(filhos[k])
            k += 1
            demanda = gerar_demanda(rng, n_dias, perfil, fator)
            nivel = nivel_de_pedido(perfil, fator)
            venda, perdida, estoque, ruptura = aplicar_estoque(
                demanda, nivel, LEAD_TIME, CICLO_REVISAO, nivel
            )
            classe = classificar_demanda(demanda)
            partes.append(
                pd.DataFrame(
                    {
                        "loja": f"loja-{i_loja + 1:02d}",
                        "sku": f"sku-{i_sku + 1:02d}",
                        "perfil": perfil.nome,
                        "categoria": classe["categoria"],
                        "adi": classe["adi"],
                        "cv2": classe["cv2"],
                        "data": datas,
                        "demanda": demanda,
                        "venda": venda,
                        "venda_perdida": perdida,
                        "estoque": estoque,
                        "ruptura": ruptura,
                    }
                )
            )
    return pd.concat(partes, ignore_index=True)


def salvar_painel(painel, caminho):
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    saida = painel.copy()
    saida["ruptura"] = saida["ruptura"].astype(int)
    saida.to_csv(caminho, index=False)
    return caminho


def main(argv=None):
    parser = argparse.ArgumentParser(description="Gera o painel sintético de vendas com ruptura.")
    parser.add_argument("--seed", type=int, default=SEMENTE)
    parser.add_argument("--saida", type=Path, default=Path("dados/painel.csv"))
    args = parser.parse_args(argv)
    painel = simular_painel(seed=args.seed)
    salvar_painel(painel, args.saida)
    dem = int(painel["demanda"].sum())
    perda = int(painel["venda_perdida"].sum())
    print(f"séries: {painel.groupby(['loja', 'sku']).ngroups}")
    print(f"dias com ruptura: {100 * painel['ruptura'].mean():.1f}%")
    print(f"demanda perdida: {100 * perda / dem:.1f}%" if dem else "sem demanda")
    print(f"painel: {args.saida}")


if __name__ == "__main__":
    main()
