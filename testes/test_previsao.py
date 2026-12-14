import numpy as np
import pandas as pd
import pytest

from demanda.criterios import ALFA_CROSTON, LIMIAR_ADI, LIMIAR_CV2, METRICA_PRINCIPAL
from demanda.metricas import agregar_metricas, escala_mase, vies, wmape
from demanda.prever import componentes_croston, prever


def test_criterios_citados_nao_mudam_em_silencio():
    assert LIMIAR_ADI == 1.32
    assert LIMIAR_CV2 == 0.49
    assert METRICA_PRINCIPAL == "wmape"
    assert ALFA_CROSTON == 0.1


def test_baselines_em_serie_conhecida():
    assert np.allclose(prever("ingenuo", [1, 5, 3], 4), [3, 3, 3, 3])
    semana = np.tile(np.arange(1, 8), 4).astype(float)
    assert np.allclose(prever("ingenuo_sazonal", semana, 7), np.arange(1, 8))
    ultimo_mes = np.arange(1, 29, dtype=float)
    assert np.allclose(prever("media_movel", ultimo_mes, 3), np.full(3, ultimo_mes.mean()))


def test_ets_recupera_sazonalidade_exata_e_nao_fica_negativo():
    semana = np.tile(np.arange(1, 8), 6).astype(float)
    assert np.allclose(prever("ets", semana, 7), np.arange(1, 8))
    curta = np.array([1, 2, 3, 4, 5], dtype=float)
    assert np.allclose(prever("ets", curta, 2), np.full(2, curta.mean()))
    com_zero = np.array([0, 100, 0, 0, 0, 0, 0] * 6, dtype=float)
    assert np.all(prever("ets", com_zero, 7) >= 0)


def test_croston_e_sba_na_mao():
    serie = np.array([0, 4, 0, 0, 6], dtype=float)
    z, p = componentes_croston(serie, 0.2)
    assert z == pytest.approx(4.4)
    assert p == pytest.approx(2.2)
    com_zeros_no_fim = np.array([0, 4, 0, 0, 6, 0, 0, 0], dtype=float)
    assert componentes_croston(com_zeros_no_fim, 0.2) == (z, p)

    croston = prever("croston", serie, 2)
    sba = prever("sba", serie, 2)
    assert np.allclose(sba, croston * (1 - ALFA_CROSTON / 2))
    assert np.all(sba < croston)
    assert np.allclose(prever("croston", np.zeros(5), 3), 0)


def test_metodo_desconhecido():
    with pytest.raises(ValueError):
        prever("prophet", [1, 2, 3], 2)


def test_wmape_vies_e_escala():
    real = np.array([10, 30], dtype=float)
    previsto = np.array([8, 20], dtype=float)
    assert wmape(real, previsto) == pytest.approx(0.3)
    assert vies(real, previsto) == pytest.approx(-0.3)
    assert escala_mase(np.array([1, 3, 2, 6], dtype=float), 2) == pytest.approx(2)
    assert np.isnan(escala_mase(np.array([5, 5, 5, 5], dtype=float), 2))


def test_agregar_pondera_volume_no_wmape_e_iguala_series_no_mase():
    registros = pd.DataFrame(
        [
            dict(
                loja="loja-01",
                sku="sku-01",
                categoria="suave",
                sinal="observada",
                metodo="sba",
                sum_abs=10,
                sum_y=50,
                sum_err=-5,
                mase_soma=14,
                n_mase=7,
                n=7,
            ),
            dict(
                loja="loja-01",
                sku="sku-02",
                categoria="suave",
                sinal="observada",
                metodo="sba",
                sum_abs=30,
                sum_y=50,
                sum_err=5,
                mase_soma=7,
                n_mase=7,
                n=7,
            ),
        ]
    )
    out = agregar_metricas(registros)
    suave = out[(out["categoria"] == "suave") & (out["metodo"] == "sba")].iloc[0]
    assert suave["wmape"] == pytest.approx(0.4)
    assert suave["vies"] == pytest.approx(0.0)
    assert suave["mase"] == pytest.approx(1.5)
    todas = out[out["categoria"] == "todas"].iloc[0]
    assert todas["wmape"] == pytest.approx(0.4)
    assert todas["n_series"] == 2
