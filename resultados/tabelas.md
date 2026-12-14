# Tabelas medidas

Semente 42. 48 séries, 364 dias, 40 origens. Dias com ruptura: 12,9%. Demanda perdida: 19,6%.

| Categoria | Séries | Dias com ruptura | Demanda perdida |
|---|---:|---:|---:|
| Todas | 48 | 12,9% | 19,6% |
| Suave | 12 | 14,5% | 10,3% |
| Errática | 11 | 18,2% | 19,6% |
| Intermitente | 12 | 10,8% | 28,7% |
| Irregular | 13 | 8,8% | 36,6% |

## WMAPE, MASE e viés no agregado

| Método | WMAPE observada | WMAPE corrigida | Δ WMAPE (p.p.) | MASE observada | MASE corrigida | Viés observada | Viés corrigida |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ingênuo | 89,6% | 88,5% | -1,1 | 0,93 | 0,92 | -28,7% | -23,7% |
| Ingênuo sazonal | 94,6% | 92,2% | -2,3 | 0,96 | 0,94 | -19,8% | -13,0% |
| Média móvel | 76,3% | 77,1% | 0,8 | 0,81 | 0,82 | -19,7% | -12,9% |
| ETS aditivo | 78,0% | 77,6% | -0,5 | 0,82 | 0,82 | -19,5% | -12,7% |
| Croston | 76,8% | 77,8% | 1,0 | 0,82 | 0,82 | -15,8% | -9,7% |
| SBA | 76,4% | 77,0% | 0,6 | 0,81 | 0,81 | -20,0% | -14,2% |

A correção reduziu o WMAPE agregado em 3 de 6 métodos. Δ negativo significa que a série corrigida errou menos que a venda observada.

## WMAPE por categoria

| Categoria | Método | WMAPE observada | WMAPE corrigida | Δ WMAPE (p.p.) |
|---|---|---:|---:|---:|
| Suave | Ingênuo | 56,2% | 54,9% | -1,3 |
| Suave | Ingênuo sazonal | 57,3% | 52,3% | -4,9 |
| Suave | Média móvel | 41,7% | 41,4% | -0,3 |
| Suave | ETS aditivo | 42,5% | 40,1% | -2,4 |
| Suave | Croston | 41,6% | 41,9% | 0,3 |
| Suave | SBA | 42,1% | 41,7% | -0,4 |
| Errática | Ingênuo | 101,4% | 99,6% | -1,8 |
| Errática | Ingênuo sazonal | 107,7% | 106,6% | -1,1 |
| Errática | Média móvel | 83,2% | 85,1% | 1,9 |
| Errática | ETS aditivo | 85,9% | 86,7% | 0,8 |
| Errática | Croston | 84,1% | 85,9% | 1,8 |
| Errática | SBA | 83,3% | 84,8% | 1,5 |
| Intermitente | Ingênuo | 136,2% | 137,8% | 1,6 |
| Intermitente | Ingênuo sazonal | 139,4% | 140,5% | 1,2 |
| Intermitente | Média móvel | 131,7% | 132,8% | 1,2 |
| Intermitente | ETS aditivo | 132,5% | 133,5% | 1,0 |
| Intermitente | Croston | 132,6% | 133,7% | 1,2 |
| Intermitente | SBA | 130,9% | 132,0% | 1,1 |
| Irregular | Ingênuo | 116,3% | 116,2% | -0,1 |
| Irregular | Ingênuo sazonal | 128,2% | 127,4% | -0,9 |
| Irregular | Média móvel | 112,6% | 113,5% | 1,0 |
| Irregular | ETS aditivo | 114,7% | 115,2% | 0,4 |
| Irregular | Croston | 113,6% | 114,5% | 0,9 |
| Irregular | SBA | 112,3% | 113,1% | 0,7 |

## Reposição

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
