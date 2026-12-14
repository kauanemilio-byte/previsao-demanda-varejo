# Previsão de demanda de varejo com correção de demanda censurada

[![testes](https://github.com/kauanemilio-byte/previsao-demanda-varejo/actions/workflows/testes.yml/badge.svg)](https://github.com/kauanemilio-byte/previsao-demanda-varejo/actions/workflows/testes.yml)

Quando um item falta na loja, a venda registrada é menor do que a demanda. Prever em cima dessa venda puxa a previsão para baixo e a reposição pede de menos. Este projeto gera um varejo **sintético** em que a demanda verdadeira fica guardada, corrige a censura da ruptura com uma regra simples e mede, num replay de origem rolante, se a correção melhora a previsão. Em seguida, a mesma previsão alimenta uma política de cobertura sem estoque de segurança.

Autor: Kauan Emilio Castilho Pessanha. Os nomes de loja e de item são `loja-01`, `sku-01` e assim por diante. Não há preço, custo, nem dado de operação real.

O notebook [`notebooks/analise.ipynb`](notebooks/analise.ipynb) repete as figuras e as tabelas.

## Pergunta

A correção da censura reduz o erro da previsão, medida contra a demanda verdadeira, em relação a prever direto sobre a venda observada?

A resposta usa o WMAPE, no agregado e por categoria de demanda. O MASE e o viés acompanham o WMAPE. A categoria não entra no ajuste dos modelos. O efeito prático é a taxa de atendimento e a cobertura de uma reposição semanal.

## Método

1. **Simulador.** Cada série diária é um Bernoulli-gama. A probabilidade de haver demanda no dia é fixa. Quando há, o tamanho segue uma gama com sazonalidade semanal (média 1 ao longo da semana) e uma tendência leve. Quatro lojas e doze itens cobrem padrões pensados como suaves, erráticos, intermitentes e irregulares. A semente é 42.
2. **Ruptura.** A venda é o mínimo entre a demanda e o estoque. O gerador repõe toda segunda, com entrega em 3 dias, num nível fixo igual a 85% da demanda média teórica dos 10 dias de proteção (`lead` + ciclo). Esse nível só existe para criar censura. Não é um dos métodos avaliados, e a média usada é a do processo, não a amostra.
3. **Correção.** No dia de ruptura, a demanda é pelo menos a venda. A regra troca essa venda pela média do mesmo dia da semana nos dias sem ruptura, se a média for maior. Dia sem ruptura não muda. A média dos dias com estoque continua baixa, porque a ruptura é mais comum quando a demanda é alta. A regra também não repõe a cauda perdida acima de uma venda que já foi grande.
4. **Previsores.** Ingênuo e ingênuo sazonal (semana de 7 dias), média móvel de 28 dias, ETS aditivo sem tendência (ETS(A,N,A), com uma grade pequena de alfa e gama) e, para demanda intermitente, Croston e a aproximação SBA. O alfa de Croston/SBA fica em 0,1. Previsão negativa é cortada em zero.
5. **Replay.** Origem rolante com treino crescente, como na validação cruzada temporal do FPP3 (seção 5.10). A primeira origem é o domingo da 12ª semana. O horizonte é a semana seguinte. O passo é de 7 dias. São 40 origens. Em cada origem a correção usa só o passado. O alvo é a demanda verdadeira, nunca a venda e nunca a série corrigida.
6. **Métricas.** WMAPE = soma do erro absoluto / soma da demanda (pondera pelo volume). MASE = erro absoluto / erro do ingênuo sazonal no treino (FPP3, seção 5.8); na média, cada série pesa igual. Viés = soma (previsto − real) / soma da demanda. Viés negativo é previsão baixa.
7. **Reposição.** Outra simulação, em circuito fechado. O passado até a 12ª semana é o do gerador e é igual para todos. Dali em diante cada sinal produz as próprias vendas: previsão baixa pede pouco, rompe, e essa venda entra no treino seguinte. O pedido de segunda de manhã sobe o estoque até a soma da previsão dos 10 dias seguintes. Não há estoque de segurança. Uma referência, fora da disputa de WMAPE, usa a média da demanda verdadeira já observada.

Os números abaixo saem desses critérios, gravados em [`demanda/criterios.py`](demanda/criterios.py) e copiados para `resultados/criterios.csv`. A folga de 0,85 foi escolhida para o gerador ter ruptura parcial. Ela não foi ajustada para fazer um método ganhar.

## Resultados

Semente 42. 48 séries, 364 dias, 40 origens. Em 12,9% dos dias houve ruptura, e 19,6% da demanda verdadeira se perdeu. A categoria da tabela é a da regra de Syntetos, Boylan e Croston aplicada à demanda verdadeira. O desenho tinha 12 séries em cada perfil; uma série desenhada como errática caiu em irregular.

Na tabela de categorias, “dias com ruptura” é a média entre séries. “Demanda perdida” pondera pelo volume.

| Categoria | Séries | Dias com ruptura | Demanda perdida |
|---|---:|---:|---:|
| Todas | 48 | 12,9% | 19,6% |
| Suave | 12 | 14,5% | 10,3% |
| Errática | 11 | 18,2% | 19,6% |
| Intermitente | 12 | 10,8% | 28,7% |
| Irregular | 13 | 8,8% | 36,6% |

A correção **diminui o viés negativo em todos os métodos** e **mexe pouco no WMAPE agregado**: ajuda 3 dos 6 (ingênuo, ingênuo sazonal e ETS) e piora os outros 3 por menos de 1 ponto percentual. Δ negativo significa que a série corrigida errou menos.

| Método | WMAPE observada | WMAPE corrigida | Δ WMAPE (p.p.) | MASE observada | MASE corrigida | Viés observada | Viés corrigida |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ingênuo | 89,6% | 88,5% | −1,1 | 0,93 | 0,92 | −28,7% | −23,7% |
| Ingênuo sazonal | 94,6% | 92,2% | −2,3 | 0,96 | 0,94 | −19,8% | −13,0% |
| Média móvel | 76,3% | 77,1% | 0,8 | 0,81 | 0,82 | −19,7% | −12,9% |
| ETS aditivo | 78,0% | 77,6% | −0,5 | 0,82 | 0,82 | −19,5% | −12,7% |
| Croston | 76,8% | 77,8% | 1,0 | 0,82 | 0,82 | −15,8% | −9,7% |
| SBA | 76,4% | 77,0% | 0,6 | 0,81 | 0,81 | −20,0% | −14,2% |

O WMAPE quase não se mexe porque a correção empurra o nível para cima, e isso corta o erro sistemático, mas a média dos dias com estoque não recupera o pico perdido. Em parte das séries o erro absoluto sobe. Nas séries suaves, em que o volume manda no WMAPE agregado, a correção ajuda 5 dos 6 métodos. O maior ganho é o ingênuo sazonal, de 57,3% para 52,3% (−4,9 p.p.), e o ETS, de 42,5% para 40,1% (−2,4 p.p.). Nas intermitentes o WMAPE fica em torno de 131–140% e a correção aumenta o erro em cerca de 1 p.p. em todos os métodos. A tabela completa está em [`resultados/tabelas.md`](resultados/tabelas.md).

A SBA multiplica a taxa de Croston por `1 − α/2` (aqui, 0,95). No artigo, isso corrige um viés para cima do Croston. Nestes dados o viés dominante é para baixo, por causa da censura. Por isso a SBA fica mais baixa que o Croston (viés corrigido de −14,2% contra −9,7%) mesmo com WMAPE parecido.

![WMAPE e viés por método](resultados/figuras/wmape.png)

A série abaixo é a que teve mais dias de ruptura entre as que têm demanda média de pelo menos uma unidade. A linha tracejada é a correção vista no fim do histórico. Ela levanta vários dias em que a venda foi a zero e não alcança os picos verdes: é o limite da média dos dias com estoque.

![Demanda, venda e correção numa série](resultados/figuras/serie_exemplo.png)

### Efeito na reposição

A correção **sobe a taxa de atendimento dos seis métodos**. O ingênuo observado atende 11,3% da demanda. Ele repete o último dia. Um zero de ruptura faz o pedido ir a zero, a loja continua sem estoque e a venda seguinte continua zero. Com a correção, esse zero censurado vira a média do dia da semana e o pedido volta. O atendimento do ingênuo sobe para 65,0%, com mais estoque (5,65 dias de cobertura).

Entre as previsões, Croston com correção tem o maior atendimento, 80,1%, com 3,74 dias de cobertura. A referência que conhece a média da demanda verdadeira do passado chega a 86,4% com 4,21 dias. O ingênuo corrigido segura mais estoque que essa referência (5,65 dias) e atende menos (65,0%): o estoque extra está mal colocado, porque a política persegue o último dia imputado.

Ninguém alcança a referência. Falta o erro que a imputação não tirou, e a política cobre a média, sem colchão. A própria referência deixa 13,6% da demanda sem atender.

| Sinal | Método | Atendimento | Dias com ruptura | Cobertura (dias) |
|---|---|---:|---:|---:|
| Venda observada | Ingênuo | 11,3% | 49,7% | 2,23 |
| Venda observada | Ingênuo sazonal | 60,3% | 24,6% | 2,34 |
| Venda observada | Média móvel | 73,5% | 16,4% | 2,79 |
| Venda observada | ETS aditivo | 57,6% | 25,2% | 1,82 |
| Venda observada | Croston | 76,5% | 14,5% | 3,20 |
| Venda observada | SBA | 72,8% | 16,9% | 2,78 |
| Demanda corrigida | Ingênuo | 65,0% | 19,6% | 5,65 |
| Demanda corrigida | Ingênuo sazonal | 78,1% | 13,7% | 4,03 |
| Demanda corrigida | Média móvel | 78,6% | 13,0% | 3,43 |
| Demanda corrigida | ETS aditivo | 75,5% | 15,4% | 3,27 |
| Demanda corrigida | Croston | 80,1% | 12,2% | 3,74 |
| Demanda corrigida | SBA | 77,6% | 13,9% | 3,36 |
| Referência | Média verdadeira do treino | 86,4% | 8,6% | 4,21 |

![Atendimento e cobertura](resultados/figuras/reposicao.png)

## Como reproduzir

Python 3.10 ou mais novo. Os comandos abaixo são de Linux ou macOS, a partir da raiz do repositório. No Windows, troque `.venv/bin` por `.venv\Scripts`.

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m demanda.simular --seed 42
.venv/bin/python -m demanda.replay
.venv/bin/pytest -q
```

`demanda.simular` grava `dados/painel.csv`. `demanda.replay` refaz o painel com a mesma semente, grava as tabelas em `resultados/` e as três figuras. O replay desta máquina levou cerca de 10 segundos. Os testes não repetem as 48 séries inteiras.

Para abrir o notebook, com o Jupyter instalado à parte: `jupyter notebook notebooks/analise.ipynb`.

## Organização do código

```
demanda/criterios.py   critérios fixados antes do resultado
demanda/simular.py     demanda, estoque, ruptura e categorias
demanda/corrigir.py    imputação pela média dos dias sem ruptura
demanda/prever.py      ingênuo, sazonal, média móvel, ETS, Croston, SBA
demanda/metricas.py    WMAPE, MASE, viés
demanda/replay.py      origem rolante e o comando principal
demanda/reposicao.py   política semanal em circuito fechado
demanda/figuras.py     as três figuras
testes/                pytest
```

Colunas do painel: `loja`, `sku`, `perfil` (nome do desenho), `categoria` (regra empírica), `adi`, `cv2`, `data`, `demanda`, `venda`, `venda_perdida`, `estoque`, `ruptura`.

## Dados

Somente sintéticos, gerados por `demanda.simular` com a semente 42. Nenhum dado de empresa, nenhuma loja real, nenhum preço. O calendário começa numa segunda-feira (2023-01-02) só para a semana cair no lugar. Não descreve uma operação.

## Limites

- O processo é Bernoulli-gama com sazonalidade semanal. Não é um varejo real, e uma semente só não mostra a incerteza do experimento.
- A imputação não corrige o viés de seleção e não estima a demanda acima de uma venda já alta. Zeros no fim da série não atualizam o intervalo de Croston até a próxima demanda.
- O ETS daqui é só o modelo aditivo sem tendência, com grade de 3 alfas e 2 gamas, não a seleção automática entre os trinta ETS. Croston e SBA não têm sazonalidade semanal.
- A reposição não tem estoque de segurança, custo de falta nem custo de estoque. A cobertura é em unidades e em dias, sem dinheiro.
- O replay mede o erro num histórico censurado fixo. A reposição deixa cada política criar as rupturas seguintes. São duas contas de propósito, e os números não são intercambiáveis.
- Versão mínima: sem modelo de aprendizado, sem previsão por quantil e sem amostra pública externa.

## Uso de IA

Este repositório foi implementado por um agente de código no Cursor (modelo Grok), a pedido de Kauan Emilio Castilho Pessanha, a partir de uma especificação de portfólio que pedia uma versão mínima, genérica e reproduzível. O agente escreveu o simulador, a correção, os previsores, o replay, a reposição, os testes, as figuras, o notebook e este texto.

Os números da seção Resultados são a saída de `python -m demanda.replay --seed 42` com as versões pinadas em `requirements.txt`. Não foram digitados à mão nem escolhidos para favorecer um método. A folga de estoque do gerador está em `demanda/criterios.py` desde o desenho do simulador.

O Kauan ainda precisa revisar o método, os critérios e os números antes de tratar este material como texto revisado por ele.

## Referências

Hyndman, R. J., & Athanasopoulos, G. (2021). *Forecasting: Principles and Practice* (3ª ed.). OTexts. https://otexts.com/fpp3/ — seções 5.2 (ingênuo e ingênuo sazonal), 5.8 (MASE) e 5.10 (origem rolante); capítulo 8 (suavização exponencial e ETS).

Croston, J. D. (1972). Forecasting and stock control for intermittent demands. *Operational Research Quarterly*, 23(3), 289–303.

Syntetos, A. A., & Boylan, J. E. (2005). The accuracy of intermittent demand estimates. *International Journal of Forecasting*, 21(2), 303–314. Aproximação SBA: previsão = (1 − α/2) × (z / p).

Syntetos, A. A., Boylan, J. E., & Croston, J. D. (2005). On the categorization of demand patterns. *Journal of the Operational Research Society*, 56(5), 495–503. Limiares usados aqui: ADI = 1,32 e CV² = 0,49.
