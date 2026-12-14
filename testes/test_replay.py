import numpy as np

from demanda.criterios import METODOS, PERFIS, SINAIS
from demanda.figuras import salvar_figuras
from demanda.replay import executar, iter_origens, prever_na_origem
from demanda.reposicao import simular_politica


def test_origem_avanca_sem_passar_do_fim():
    origens = list(iter_origens(n=30, min_treino=14, horizonte=7, passo=7))
    assert origens[0] == 13
    assert all(o + 7 < 30 for o in origens)
    assert origens == [13, 20]


def test_previsao_na_origem_ignora_o_futuro():
    venda = np.arange(40, dtype=float)
    ruptura = np.zeros(40, dtype=bool)
    a = prever_na_origem(venda, ruptura, 20, 7, "observada", "media_movel")
    venda2 = venda.copy()
    venda2[21:] = 10_000
    b = prever_na_origem(venda2, ruptura, 20, 7, "observada", "media_movel")
    assert np.allclose(a, b)


def test_primeiro_pedido_nao_usa_a_demanda_futura():
    venda = np.full(7, 4.0)
    ruptura = np.zeros(7, dtype=bool)
    d1 = np.full(21, 2.0)
    d2 = d1.copy()
    d2[7:] = 50
    comum = dict(
        venda_passado=venda,
        ruptura_passado=ruptura,
        dia_inicio=7,
        metodo="media_verdadeira_treino",
        sinal="referencia",
        lead_time=2,
        ciclo_revisao=7,
        periodo=9,
        estoque_inicial=10,
    )
    c1 = simular_politica(d1, **comum)
    c2 = simular_politica(d2, **comum)
    assert c1.pedidos[0] == c2.pedidos[0] == 8
    assert c1.pedidos != c2.pedidos


def test_previsao_zero_nao_repõe_e_previsao_alta_atende_depois_do_lead():
    demanda = np.full(10, 2.0)
    ruptura = np.zeros(3, dtype=bool)
    zerada = simular_politica(
        demanda,
        np.zeros(3),
        ruptura,
        dia_inicio=3,
        metodo="ingenuo",
        sinal="observada",
        lead_time=1,
        ciclo_revisao=3,
        periodo=4,
        estoque_inicial=0,
    )
    assert zerada.vendas == 0
    assert zerada.perdidas == zerada.demanda == 14
    assert zerada.pedidos == [0, 0, 0]

    alta = simular_politica(
        demanda,
        np.array([0.0, 0.0, 80.0]),
        ruptura,
        dia_inicio=3,
        metodo="ingenuo",
        sinal="observada",
        lead_time=1,
        ciclo_revisao=3,
        periodo=4,
        estoque_inicial=0,
    )
    assert alta.demanda == 14
    assert alta.vendas == 12
    assert alta.perdidas == 2
    assert alta.vendas + alta.perdidas == alta.demanda


def test_replay_pequeno_tem_os_metodos_e_metricas_finitas():
    perfis = (PERFIS[0], PERFIS[3], PERFIS[6], PERFIS[9])
    resultado = executar(
        saida=None,
        seed=1,
        n_lojas=2,
        n_dias=126,
        perfis=perfis,
        min_treino=42,
        salvar_figuras_flag=False,
        gravar_painel=False,
        verboso=False,
    )
    assert set(resultado.metricas["metodo"]) == set(METODOS)
    assert set(resultado.metricas["sinal"]) == set(SINAIS)
    assert resultado.metricas["wmape"].notna().all()
    assert (resultado.metricas["wmape"] >= 0).all()
    assert resultado.metricas["mase"].notna().all()
    assert resultado.reposicao["taxa_atendimento"].between(0, 1).all()
    assert (resultado.reposicao["cobertura_dias"] >= 0).all()
    assert "WMAPE" in resultado.tabelas


def test_figuras_sao_gravadas(tmp_path):
    from demanda.simular import simular_painel

    painel = simular_painel(seed=0, n_lojas=1, n_dias=70, perfis=(PERFIS[0], PERFIS[6]))
    resultado = executar(
        saida=None,
        seed=0,
        n_lojas=1,
        n_dias=70,
        perfis=(PERFIS[0], PERFIS[6]),
        min_treino=28,
        salvar_figuras_flag=False,
        gravar_painel=False,
    )
    salvar_figuras(painel, resultado.metricas, resultado.reposicao, tmp_path)
    for nome in ("serie_exemplo.png", "wmape.png", "reposicao.png"):
        arquivo = tmp_path / nome
        assert arquivo.exists()
        assert arquivo.stat().st_size > 1000
