"""Critérios do experimento, fixados antes de ler o resultado do replay.

Nada aqui é dado de operação real. São escolhas de um varejo genérico, em
unidades, para o simulador produzir sazonalidade semanal, intermitência e
ruptura. O replay só lê estas constantes.

Referências:
- Hyndman e Athanasopoulos, Forecasting: Principles and Practice, 3ª ed.
  (FPP3), seções 5.2, 5.8 e 5.10, e o capítulo 8. https://otexts.com/fpp3/
- Croston (1972), Forecasting and stock control for intermittent demands.
- Syntetos e Boylan (2005), The accuracy of intermittent demand estimates.
- Syntetos, Boylan e Croston (2005), On the categorization of demand patterns.
"""

from datetime import date
from typing import NamedTuple

SEMENTE = 42

# Segunda-feira. O índice do dia % 7 é o dia da semana em todas as séries.
DATA_INICIO = date(2023, 1, 2)
N_LOJAS = 4
N_DIAS = 364  # 52 semanas

# Segunda a domingo. A média é 1: a semana não muda o nível, só redistribui.
SAZONALIDADE_SEMANAL = (0.75, 0.80, 0.90, 1.00, 1.20, 1.45, 0.90)
FATORES_LOJA = (0.80, 1.00, 1.20, 1.40)


class Perfil(NamedTuple):
    nome: str
    p: float
    media: float
    cv: float
    tendencia: float


# p: probabilidade de o dia ter demanda. media/cv: tamanho quando tem.
# tendencia: variação relativa do tamanho do primeiro ao último dia.
PERFIS = (
    Perfil("suave", 0.92, 8, 0.35, 0.10),
    Perfil("suave", 0.88, 15, 0.30, 0.00),
    Perfil("suave", 0.95, 5, 0.40, -0.05),
    Perfil("erratica", 0.80, 10, 0.90, 0.08),
    Perfil("erratica", 0.85, 6, 1.00, 0.00),
    Perfil("erratica", 0.78, 20, 0.85, 0.12),
    Perfil("intermitente", 0.28, 6, 0.35, 0.00),
    Perfil("intermitente", 0.22, 10, 0.30, 0.05),
    Perfil("intermitente", 0.35, 4, 0.40, 0.00),
    Perfil("irregular", 0.18, 12, 1.10, 0.00),
    Perfil("irregular", 0.25, 8, 1.20, 0.10),
    Perfil("irregular", 0.15, 15, 0.95, 0.00),
)

# Limiares propostos por Syntetos, Boylan e Croston (2005).
LIMIAR_ADI = 1.32
LIMIAR_CV2 = 0.49

# Origem rolante com treino crescente (FPP3, seção 5.10).
HORIZONTE = 7
PASSO = 7
MIN_TREINO = 84  # 12 semanas; a primeira origem cai num domingo
M_SAZONAL = 7
JANELA_MEDIA = 28

# Reposição do gerador e da política avaliada.
LEAD_TIME = 3
CICLO_REVISAO = 7
PERIODO_PROTECAO = LEAD_TIME + CICLO_REVISAO
# Folga do gerador: 1 cobre a média do período de proteção; valores menores
# apertam o estoque de propósito para criar ruptura. Não é um método avaliado.
FOLGA_ESTOQUE = 0.85

# ETS(A,N,A): o par com menor erro quadrático de um passo, no treino, é o que sai.
# ponytail: grade em vez de máxima verossimilhança; troque por statsmodels
# se a grade deixar de acompanhar a sazonalidade.
ALFAS_ETS = (0.1, 0.3, 0.5)
GAMAS_ETS = (0.05, 0.2)

# Alfa baixo e fixo. A correção SBA depende deste alfa (Syntetos e Boylan, 2005).
ALFA_CROSTON = 0.1

# A pergunta é respondida pelo WMAPE contra a demanda verdadeira, no agregado
# e por categoria. A categoria não entra no ajuste. O MASE é a métrica
# escalada do FPP3. O viés só diz se a previsão ficou baixa ou alta.
METRICA_PRINCIPAL = "wmape"

METODOS = ("ingenuo", "ingenuo_sazonal", "media_movel", "ets", "croston", "sba")
SINAIS = ("observada", "corrigida")
REFERENCIA = "media_verdadeira_treino"

ORDEM_CATEGORIA = ("todas", "suave", "erratica", "intermitente", "irregular")

ROTULOS_METODO = {
    "ingenuo": "Ingênuo",
    "ingenuo_sazonal": "Ingênuo sazonal",
    "media_movel": "Média móvel",
    "ets": "ETS aditivo",
    "croston": "Croston",
    "sba": "SBA",
    "media_verdadeira_treino": "Média verdadeira do treino",
}
ROTULOS_SINAL = {
    "observada": "Venda observada",
    "corrigida": "Demanda corrigida",
    "referencia": "Referência",
}
ROTULOS_CATEGORIA = {
    "todas": "Todas",
    "suave": "Suave",
    "erratica": "Errática",
    "intermitente": "Intermitente",
    "irregular": "Irregular",
    "insuficiente": "Insuficiente",
}
