"""Política simples de reposição e o efeito do sinal de demanda.

Revisão toda segunda (ciclo de 7 dias). O nível de pedido é a soma da
previsão dos próximos L+R dias, sem estoque de segurança. O pedido cobre
o que falta entre esse nível e a posição de estoque.

O passado, até o início da avaliação, é o do gerador e é igual para todos
os sinais. Dali em diante cada sinal gera as próprias vendas e rupturas:
previsão baixa pede pouco, rompe, e a venda censurada entra no próximo
treino. É um circuito fechado. O replay de erro, em outro módulo, não faz
isso: lá o histórico censurado fica fixo, para os métodos serem comparados
na mesma série.

A referência usa a média da demanda verdadeira já realizada, não a venda.
Ela não disputa o WMAPE. Serve para ver o que a mesma política faria se
conhecesse o nível histórico da demanda.
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from demanda.criterios import (
    CICLO_REVISAO,
    LEAD_TIME,
    METODOS,
    PERIODO_PROTECAO,
    REFERENCIA,
    SINAIS,
)
from demanda.corrigir import corrigir_censura
from demanda.prever import prever


@dataclass
class ContaReposicao:
    vendas: float = 0.0
    demanda: float = 0.0
    perdidas: float = 0.0
    estoque_soma: float = 0.0
    dias: int = 0
    dias_ruptura: int = 0
    pedidos: list = field(default_factory=list)

    def somar(self, outra):
        self.vendas += outra.vendas
        self.demanda += outra.demanda
        self.perdidas += outra.perdidas
        self.estoque_soma += outra.estoque_soma
        self.dias += outra.dias
        self.dias_ruptura += outra.dias_ruptura


def estoque_inicial_comum(demanda, dia_inicio, periodo):
    """Mesmo ponto de partida para todos os sinais, a partir do passado verdadeiro."""
    historico = np.asarray(demanda[:dia_inicio], dtype=float)
    media = float(np.mean(historico)) if len(historico) else 0.0
    return float(int(np.rint(max(media, 0.0) * periodo)))


def simular_politica(
    demanda,
    venda_passado,
    ruptura_passado,
    dia_inicio,
    metodo,
    sinal,
    lead_time=None,
    ciclo_revisao=None,
    periodo=None,
    estoque_inicial=None,
):
    demanda = np.asarray(demanda, dtype=float)
    venda_passado = np.asarray(venda_passado, dtype=float)
    ruptura_passado = np.asarray(ruptura_passado, dtype=bool)
    lead_time = LEAD_TIME if lead_time is None else lead_time
    ciclo_revisao = CICLO_REVISAO if ciclo_revisao is None else ciclo_revisao
    periodo = (lead_time + ciclo_revisao) if periodo is None else periodo
    if len(venda_passado) != dia_inicio or len(ruptura_passado) != dia_inicio:
        raise ValueError("o passado precisa ter exatamente dia_inicio observações")
    if dia_inicio >= len(demanda):
        raise ValueError("não há dias de avaliação")
    if periodo < 1:
        raise ValueError("período de proteção inválido")
    if estoque_inicial is None:
        estoque_inicial = estoque_inicial_comum(demanda, dia_inicio, periodo)

    venda_hist = [float(v) for v in venda_passado]
    ruptura_hist = [bool(r) for r in ruptura_passado]
    on_hand = float(estoque_inicial)
    pendente = 0.0
    chegadas = {}
    conta = ContaReposicao()

    for t in range(dia_inicio, len(demanda)):
        chegou = float(chegadas.pop(t, 0.0))
        on_hand += chegou
        pendente -= chegou
        if t % ciclo_revisao == 0:
            prev = _previsao_do_dia(metodo, sinal, venda_hist, ruptura_hist, demanda, t, periodo)
            nivel = float(np.sum(prev))
            bruto = max(0.0, nivel - on_hand - pendente)
            pedido = float(int(np.rint(bruto)))
            conta.pedidos.append(pedido)
            if pedido > 0:
                if lead_time <= 0:
                    on_hand += pedido
                else:
                    destino = t + lead_time
                    chegadas[destino] = chegadas.get(destino, 0.0) + pedido
                    pendente += pedido
        venda_t = min(float(demanda[t]), on_hand)
        perda_t = float(demanda[t]) - venda_t
        on_hand -= venda_t
        if on_hand < -1e-6:
            raise RuntimeError("estoque ficou negativo")
        on_hand = max(on_hand, 0.0)
        conta.vendas += venda_t
        conta.demanda += float(demanda[t])
        conta.perdidas += perda_t
        conta.estoque_soma += on_hand
        conta.dias += 1
        conta.dias_ruptura += int(perda_t > 1e-9)
        venda_hist.append(venda_t)
        ruptura_hist.append(perda_t > 1e-9)
    return conta


def _previsao_do_dia(metodo, sinal, venda_hist, ruptura_hist, demanda, t, periodo):
    if metodo == REFERENCIA:
        media = float(np.mean(demanda[:t])) if t else 0.0
        return np.repeat(max(media, 0.0), periodo)
    base = np.asarray(venda_hist, dtype=float)
    if sinal == "corrigida":
        base = corrigir_censura(base, np.asarray(ruptura_hist, dtype=bool))
    elif sinal != "observada":
        raise ValueError(f"sinal desconhecido: {sinal}")
    return prever(metodo, base, periodo)


def avaliar_reposicao(painel, dia_inicio):
    combinacoes = [(sinal, metodo) for sinal in SINAIS for metodo in METODOS]
    combinacoes.append(("referencia", REFERENCIA))
    contas = {(sinal, metodo): ContaReposicao() for sinal, metodo in combinacoes}

    for _, grupo in painel.groupby(["loja", "sku"], sort=False):
        grupo = grupo.sort_values("data")
        demanda = grupo["demanda"].to_numpy()
        venda = grupo["venda"].to_numpy()
        ruptura = grupo["ruptura"].to_numpy()
        inicial = estoque_inicial_comum(demanda, dia_inicio, PERIODO_PROTECAO)
        for sinal, metodo in combinacoes:
            conta = simular_politica(
                demanda,
                venda[:dia_inicio],
                ruptura[:dia_inicio],
                dia_inicio,
                metodo,
                sinal,
                estoque_inicial=inicial,
            )
            contas[(sinal, metodo)].somar(conta)

    linhas = []
    for sinal, metodo in combinacoes:
        conta = contas[(sinal, metodo)]
        dem = conta.demanda
        dias = conta.dias
        linhas.append(
            {
                "sinal": sinal,
                "metodo": metodo,
                "taxa_atendimento": conta.vendas / dem if dem else np.nan,
                "fracao_dias_ruptura": conta.dias_ruptura / dias if dias else np.nan,
                "estoque_medio": conta.estoque_soma / dias if dias else np.nan,
                "cobertura_dias": conta.estoque_soma / dem if dem else np.nan,
                "unidades_perdidas": conta.perdidas,
                "demanda_total": dem,
            }
        )
    return pd.DataFrame(linhas)
