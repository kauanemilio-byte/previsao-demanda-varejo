import numpy as np
import pytest

from demanda.criterios import PERFIS
from demanda.corrigir import corrigir_censura
from demanda.simular import aplicar_estoque, classificar_demanda, simular_painel


def test_estoque_conhecido_respeita_a_conta():
    # nivel 6, lead 1, revisão a cada 2 dias, estoque inicial 6.
    # dia 0: pede 0, vende 4, acaba com 2
    # dia 1: vende 2, perde 2, acaba com 0
    # dia 2: pede 6 para o dia 3, vende 0, perde 4
    # dia 3: recebe 6, vende 4, acaba com 2
    venda, perdida, estoque, ruptura = aplicar_estoque(
        np.array([4, 4, 4, 4]),
        nivel_pedido=6,
        lead_time=1,
        ciclo_revisao=2,
        estoque_inicial=6,
    )
    assert venda.tolist() == [4, 2, 0, 4]
    assert perdida.tolist() == [0, 2, 4, 0]
    assert estoque.tolist() == [2, 0, 0, 2]
    assert ruptura.tolist() == [False, True, True, False]
    assert np.all(venda + perdida == np.array([4, 4, 4, 4]))


def test_painel_reproduz_e_nao_vende_alem_da_demanda():
    a = simular_painel(seed=1, n_lojas=1, n_dias=40, perfis=PERFIS[:1])
    b = simular_painel(seed=1, n_lojas=1, n_dias=40, perfis=PERFIS[:1])
    c = simular_painel(seed=2, n_lojas=1, n_dias=40, perfis=PERFIS[:1])
    assert a["demanda"].tolist() == b["demanda"].tolist()
    assert a["demanda"].tolist() != c["demanda"].tolist()
    assert np.all(a["venda"] + a["venda_perdida"] == a["demanda"])
    assert np.all(a["estoque"] >= 0)
    assert np.array_equal(a["ruptura"].to_numpy(), a["venda_perdida"].to_numpy() > 0)
    assert a["loja"].iloc[0] == "loja-01"
    assert a["sku"].iloc[0] == "sku-01"


def test_tamanho_medio_fica_perto_do_perfil():
    from demanda.simular import gerar_demanda

    perfil = PERFIS[0]
    fator = 1.0
    rng = np.random.default_rng(0)
    demanda = gerar_demanda(rng, 5000, perfil, fator)
    teorica = perfil.p * perfil.media * fator * (1.0 + perfil.tendencia / 2.0)
    assert demanda.mean() == pytest.approx(teorica, rel=0.15)


def test_gerador_canonico_tem_censura_sem_zerar_a_loja():
    painel = simular_painel()
    taxa = float(painel["ruptura"].mean())
    perda = float(painel["venda_perdida"].sum() / painel["demanda"].sum())
    assert 0.02 < taxa < 0.45
    assert 0.01 < perda < 0.30


def test_quadrantes_de_syntetos_boylan():
    suave = classificar_demanda(np.full(40, 5.0))
    assert suave["categoria"] == "suave"
    assert suave["adi"] == pytest.approx(1)

    inter = np.zeros(40)
    inter[::2] = 8
    inter_c = classificar_demanda(inter)
    assert inter_c["adi"] == pytest.approx(2)
    assert inter_c["categoria"] == "intermitente"

    err = classificar_demanda(np.array([1.0, 20.0] * 30))
    assert err["adi"] == pytest.approx(1)
    assert err["cv2"] > 0.49
    assert err["categoria"] == "erratica"

    irreg = np.zeros(40)
    irreg[::4] = np.array([1.0, 20.0] * 5)
    irreg_c = classificar_demanda(irreg)
    assert irreg_c["adi"] == pytest.approx(4)
    assert irreg_c["categoria"] == "irregular"

    assert classificar_demanda(np.zeros(10))["categoria"] == "insuficiente"
    assert classificar_demanda(np.array([0.0, 0.0, 5.0, 0.0]))["categoria"] == "insuficiente"


def test_correcao_so_mexe_em_dia_censurado_e_nao_le_o_futuro():
    venda = np.array([10, 1, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1, 1, 1], dtype=float)
    ruptura = np.zeros(14, dtype=bool)
    ruptura[7] = True
    out = corrigir_censura(venda, ruptura)
    assert out[7] == pytest.approx(10)
    assert np.array_equal(out[:7], venda[:7])
    assert np.array_equal(out[8:], venda[8:])

    venda_alta = venda.copy()
    venda_alta[7] = 50
    assert corrigir_censura(venda_alta, ruptura)[7] == pytest.approx(50)

    a = corrigir_censura(venda[:8], ruptura[:8])
    alterado = venda.copy()
    alterado[8:] = 999
    b = corrigir_censura(alterado[:8], ruptura[:8])
    assert np.allclose(a, b)


def test_dia_sem_ruptura_passa_inteiro():
    venda = np.arange(14, dtype=float)
    ruptura = np.zeros(14, dtype=bool)
    assert np.allclose(corrigir_censura(venda, ruptura), venda)
