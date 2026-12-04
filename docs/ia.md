# IA do Radar — decisão e cuidados

Registro de 04/12/2026. Atualize este arquivo quando a escolha mudar.

## Decisão

1. **MVP com IA gratuita.** A primeira versão usa um provedor de LLM no plano grátis, só para ter o produto funcionando de ponta a ponta.
2. **IA paga fica como evolução.** Se a liga/empresa aceitar pagar (por qualidade, privacidade ou limites maiores), trocamos de provedor.
3. **Trocar de IA é configuração, não reescrita.** A escolha é feita por `AI_PROVIDER` no `.env` (`backend/app/ai/__init__.py`).
   Todo provedor implementa os protocolos `Summarizer` e `DraftWriter` de `backend/app/ai/base.py`.
4. **O heurístico continua como reserva.** Se a IA falhar ou a cota acabar, o item é processado pelo provedor
   `heuristico` e a varredura nunca para.

## Papel da IA no MVP

| Tarefa | Quem faz | Volume |
|---|---|---|
| Filtrar pelo assunto e dar a nota inicial | Regras (heurístico) — grátis, sempre igual e explicável | todos os itens (milhares/semana) |
| Reavaliar o topo: vetar o que está fora do tema e dar a nota final | **IA**, nos 100 melhores das regras + destaques | ~10–15 pedidos/semana (lotes de 10) |
| Resumo em português e pontos principais | **IA**, nos destaques da semana | ~30–40 itens/semana |
| Rascunhos de post (blog, legenda, carrossel) | **IA**, quando alguém pede na tela | poucos/semana |

Os demais itens continuam com o resumo heurístico. Se a IA falhar, o item do topo também fica com ele.

## Cuidados com a IA gratuita

- **Privacidade.** No plano grátis de vários provedores (Gemini incluso), o que enviamos pode ser usado para treinar
  os modelos e pode ser lido por revisores humanos. Para artigos e notícias públicas isso é aceitável. **Não enviar**
  dados internos da liga, de pacientes ou rascunhos sigilosos enquanto estivermos no plano grátis.
- **Limites baixos e instáveis.** Os planos grátis têm teto de pedidos por minuto e por dia, e os provedores mudam
  esses números (e até retiram o plano grátis) sem aviso. Por isso a reserva heurística é obrigatória.
- **Qualidade em português varia.** Como todo conteúdo gerado é rascunho revisado por uma pessoa, aceitamos
  qualidade menor no MVP.
- **Medir o custo antes de descartar o pago.** Registrar quantos itens e tokens o MVP consome por semana. Com esse
  número, o custo da versão paga vira uma conta concreta para apresentar.

## Escolha do provedor gratuito (em análise)

Volume de referência: com o papel acima, a IA recebe só algumas dezenas de pedidos por semana (o banco tinha
1.440 itens em 04/12/2026, mas a maioria fica com as regras). Qualquer plano grátis da tabela comporta isso, então
o critério de escolha é **qualidade do texto em português**, não o limite de pedidos.

Limites abaixo vêm de levantamentos de terceiros de nov–dez/2026 e **não estão confirmados** nas páginas oficiais;
conferir no painel de cada provedor antes de decidir.

| Provedor | Modelo grátis | Limite aproximado | Observações |
|---|---|---|---|
| Google Gemini | Flash-Lite | ~15 req/min, ~500 req/dia | Bom em português, contexto grande (dá para mandar vários itens por pedido). Usa os dados no plano grátis. Pro saiu do grátis em abr/2026. |
| Google Gemini | Flash (mais novo) | ~5 req/min, ~20 req/dia | Melhor qualidade; a cota diária basta para o volume reduzido. |
| Groq | gpt-oss-120b, Qwen | ~30 req/min, ~1.000 req/dia, ~200 mil tokens/dia | Muito rápido; o teto de tokens limita a ~100–150 itens/dia. |
| OpenRouter | modelos `:free` | ~20 req/min, ~50 req/dia | Pouco para o volume (sobe para ~1.000/dia após comprar US$ 10 em créditos). |
| Ollama (local) | Qwen, Llama etc. | sem limite | Grátis e privado; exige máquina boa e o português costuma ser mais fraco. |
| Mistral, Cerebras, GitHub Models | — | instável | Planos grátis retirados ou alterados em 2026. |

Fontes: [Gemini — limites do plano grátis](https://aipromptshub.co/blog/gemini-api-free-tier-rate-limits),
[Gemini — uso de dados e preços](https://www.cloudzero.com/blog/gemini-pricing/),
[comparativo OpenRouter](https://openrouter.ai/blog/tutorials/free-llm-apis-compared/),
[comparativo Requesty](https://www.requesty.ai/blog/free-llm-apis).

Gemini, Groq, OpenRouter e Ollama aceitam o formato de chamada compatível com a OpenAI: um único provedor genérico
(endereço, modelo e chave no `.env`) cobre todos, e trocar de um para outro não exige código.

## Resultado do teste (04/12/2026)

Os 20 itens do topo da semana foram enviados aos três finalistas, com resumos em lotes de 5 itens e legendas de
Instagram para os 3 primeiros. Relatório completo (só local): `reports/Teste de IA gratuita 2026-12-04 1311.md`.

| Modelo | Respondeu | Tempo por pedido | Fidelidade | Português |
|---|---|---|---|---|
| Gemini Flash (`gemini-3.8-flash`) | 1 de 7 pedidos em 2 tentativas (erro 503 "alta demanda" e tempo esgotado) | ~107 s | Muito boa no que voltou | Muito bom, vírgula decimal |
| **Gemini Flash-Lite** (`gemini-3.5-flash-lite`) | 20/20 resumos; 1 de 3 legendas (503) | ~12 s | Boa: números e ressalvas corretos; enfeitou um item que não tinha texto | Bom; usa ponto decimal (69.6%) |
| Groq (`openai/gpt-oss-120b`) | 19/20 resumos; 3/3 legendas | ~3 s | **Falhou**: trocou o resumo de dois artigos, mudou um p-valor (p<0,001 → p<0,05) e inventou "chegou ao Brasil" numa legenda | Mistura inglês ("fellowship", "downstream", "EHR") |

**Escolha: Gemini Flash-Lite no plano grátis.** Foi o único fiel e disponível. Cuidados na implementação:
- repetir o pedido com espera quando vier 503;
- se ainda falhar, usar o heurístico (não a Groq: os erros dela são do tipo que não pode ir para um post médico);
- conferir que cada resumo voltou com o `id` do item certo (ou mandar um item por pedido);
- pedir vírgula decimal no prompt;
- não chamar a IA para itens sem texto, que ficam com o heurístico.

O Gemini Flash escreveu melhor, mas no plano grátis está indisponível na prática. Ele é o candidato natural
para a versão paga.

## Implementação (04/12/2026)

- `AI_PROVIDER=gemini` + `GEMINI_API_KEY` no `.env`. Modelo em `GEMINI_MODEL`.
- Depois de cada varredura, roda em segundo plano a etapa de IA da semana (`app/ai/enrich.py`), em duas partes:
  1. **Reavaliação** (`app/ai/review.py`, decidido em 04/12/2026 após teste): a IA lê os 100 itens de maior nota das
     regras, em lotes de 10, e devolve para cada um se é IA em saúde (**veto**: o que ela marca como fora do tema sai
     dos destaques, mas continua na busca), uma **nota de 0 a 100** e o motivo. Nos itens avaliados, a nota da IA
     vira a nota final; nos demais vale a das regras. Itens que entram nos destaques sem estar entre os 100 (por
     cota de tipo, ex.: vídeos) também são avaliados. Cada resposta é conferida pelo id e pelo começo do título.
  2. **Resumos** dos destaques da semana — a mesma lista que a tela mostra (`app/highlights.py`: maior nota final,
     no máximo 4 por veículo, cotas por tipo). Pula os que já têm resumo da IA e os sem texto (< 80 caracteres);
     **um item por pedido**, com pausa de 4,5 s.
  Cada parte para depois de 3 falhas e continua na próxima varredura. À mão: `uv run python -m app.ai.enrich`.
- **Empates são aceitos** (decisão do usuário): a IA dá notas agrupadas (90, 85, 80…). Itens empatados com o último
  destaque entram todos (até 10 a mais), e a pessoa que revisa escolhe entre eles. Por isso a lista pode passar de 30.
- Na tela, o item mostra a nota final, "Nota da IA: N — motivo" e a nota das regras com o motivo delas.
- Rascunhos (blog, legenda, carrossel) são pedidos à IA na hora; se ela falhar em ~1 min, sai o rascunho automático.
- Pedidos com erro 429/5xx ou falha de rede são repetidos com espera; os demais erros não.
- Recalcular notas (`app.rescore`) não apaga resumos escritos pela IA.
- Na tela, o item mostra "resumo: IA (Gemini) — confira antes de publicar".

## Limite e cobrança

- **No plano grátis não há cobrança.** O Google só cobra se alguém ativar o faturamento ("Configurar faturamento")
  no projeto da chave. Sem isso, passar do limite só faz a API responder erro 429 até a cota renovar.
- **Não ative o faturamento nesse projeto** enquanto o MVP for grátis. Se um dia ativar, todo o uso do projeto passa
  a ser pago e os dados deixam de ser usados para treino.
- Uso esperado: ~30 resumos por semana + rascunhos pedidos na tela. O limite grátis do Flash-Lite fica em torno
  de 15 pedidos/minuto e 500/dia (números de terceiros; conferir em "Limite de taxa" no AI Studio).
- O Radar se protege sozinho: no máximo 30 pedidos por rodada, pausa entre pedidos e parada após 3 falhas.

## Segurança das chaves

- Chaves só no `.env` (ignorado pelo git e pelo Docker); o frontend não recebe nenhuma variável do `.env`.
- O código manda a chave só no cabeçalho `Authorization`; ela não aparece em URL, log, erro nem `repr`.
- Auditoria de 04/12/2026: nenhuma chave no histórico do git, em arquivo versionado ou fora do `.env`.
  As chaves do teste passaram pelo chat com o Claude e devem ser trocadas antes do uso real.
