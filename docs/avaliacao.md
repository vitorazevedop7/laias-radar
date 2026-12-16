# Avaliação da IA

A nota do Radar sai em duas etapas: regras explicáveis dão a nota inicial e o Gemini Flash-Lite reavalia os 100
primeiros de cada semana, vetando o que está fora do tema e dando uma nota nova. Esta avaliação responde a duas
perguntas:

1. **O veto acerta?** Quando a IA tira um item por "fora do tema", ele está mesmo fora do tema? E quantos itens fora
   do tema ela deixa passar?
2. **A IA ordena melhor que as regras?** A nota da IA acompanha o interesse real dos itens melhor que a nota das regras?

## Como foi feita

- **População:** os 306 itens de produção que a IA já tinha reavaliado (65 vetados e 241 mantidos).
- **Amostra:** 80 itens, com semente fixa ([`sample.py`](../backend/app/evaluation/sample.py)). Os vetados entram
  em proporção maior (30), para dar números estáveis sobre o veto. Os outros 50 são mantidos, divididos pela faixa de
  nota da IA (alta ≥ 80, média ≥ 60, baixa).
- **Rótulos:** o rotulador inicial foi um LLM (Claude), às cegas em relação ao ranking. Para cada item, ele viu só título, fonte e o mesmo trecho de até 1200 caracteres que
  a IA recebeu, sem nenhuma nota. Ele respondeu duas perguntas:
  - É IA (ou dados/algoritmos) aplicada à saúde ou à formação médica? (sim/não)
  - Quanto interessa à liga? (0 a 3)

  Depois, o autor e o diretor da liga revisaram esses rótulos e concordaram com eles. Isso é uma revisão, não uma
  rotulagem humana independente e às cegas.
- **Métricas** ([`metrics.py`](../backend/app/evaluation/metrics.py), com testes):
  - no veto, "positivo" é "fora do tema". Cada item conta pelo tamanho do seu estrato, para os números valerem para
    os 306 e não só para a amostra, que tem vetados demais de propósito;
  - a ordem é medida pela correlação de Spearman entre cada nota e o interesse. Para a IA, item vetado conta como
    nota 0;
  - os intervalos de 95% vêm de 2000 reamostragens (bootstrap) dentro de cada estrato.

Para refazer, siga os três passos de [`eval/README.md`](../eval/README.md).

## Resultados

### Veto

| Métrica | Valor | IC 95% |
|---|---|---|
| Precisão (dos vetados, quantos estavam fora do tema) | **93%** | 83% a 100% |
| Revocação (dos fora do tema, quantos foram vetados) | **81%** | 65% a 100% |
| Kappa de Cohen (concordância descontando o acaso) | **0,83** | 0,68 a 0,95 |
| Acurácia | 94% | |

Cerca de 25% dos itens que chegam à IA estão fora do tema. As regras deixam passar notícias de tecnologia em geral,
criptografia, agentes de programação e política. A IA tira quase todas, e raramente tira algo que deveria ficar.

**Onde discordaram** (5 dos 80 itens):

- **Vetados, mas rotulados como do tema:**
  - um projeto das Fatecs que junta IA contra incêndios, Alzheimer e abelhas;
  - um instituto de medicina digital da UMass. O motivo da IA ("sem menção a IA") é defensável.

  Os dois ficam na fronteira e receberam interesse 1, o mínimo para quem está no tema.
- **Mantidos, mas fora do tema:**
  - um artigo de aprendizado de máquina genérico que cita a decisão clínica só como motivação;
  - um robô que descasca batatas e cita cirurgia de passagem;
  - um estudo de ansiedade com coleta por celular, sem IA.

  São erros de "parece saúde" ou "parece IA" que um texto curto não desfaz.

### Ordem

| Nota | Spearman com o interesse | IC 95% |
|---|---|---|
| Regras | 0,61 | 0,46 a 0,75 |
| **IA** | **0,86** | 0,81 a 0,91 |
| Diferença (IA − regras) | **+0,25** | +0,11 a +0,42 |

O intervalo da diferença não cruza o zero: a IA ordena melhor que as regras. O ganho não vem só do veto. Entre os
itens que a IA manteve, a correlação vai de 0,37 (regras) para 0,58 (IA).

Nos 20 itens que cada nota poria no topo da amostra, os de interesse médio ou alto (2 ou 3) foram 16 de 20 (80%) com
as regras e 20 de 20 (100%) com a IA.

## Limitações

- **Os rótulos vieram de um modelo e foram revisados, não feitos por pessoas às cegas.** O Claude (Anthropic) propôs
  os rótulos às cegas em relação às notas, com o critério acima; o autor e o diretor da liga revisaram e concordaram
  com eles. Uma revisão tende a aceitar o rótulo proposto, então o resultado fica mais perto da concordância entre o
  Gemini Flash-Lite e um modelo maior do que de uma rotulagem humana independente. Os dois modelos podem errar do
  mesmo jeito. Trate os números como indicativos.
  - **Próximo passo:** um membro da liga rotular a mesma amostra do zero, às cegas, na tela pronta (`python eval/servir.py`) e medir
    também a concordância entre as duas pessoas e o Claude.
- **Um rotulador só.** Sem um segundo rotulador, não dá para saber quanto do erro é da IA e quanto é ambiguidade do
  próprio critério. Os casos de fronteira acima sugerem que parte é ambiguidade.
- **n = 80.** Os intervalos são largos, principalmente na revocação do veto.
- **Só o topo.** A IA só vê os 100 primeiros pelas regras de cada semana. A avaliação não diz nada sobre itens bons
  que as regras deixaram abaixo dessa linha.
- **Texto curto.** Muitas notícias chegam sem resumo, só com o título, e a IA e o rotulador julgam com o que têm.
