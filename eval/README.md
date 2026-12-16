# Avaliação da IA

Mede se a reavaliação do Gemini (veto "fora do tema" e nota) concorda com os rótulos de referência, e se ordena os itens
melhor que as regras sozinhas. Resultado e discussão em [`../docs/avaliacao.md`](../docs/avaliacao.md).

1. **Amostra** — itens que a IA já reavaliou, estratificados: os vetados entram em proporção maior, os mantidos
   por faixa de nota da IA. Semente fixa, então dá para refazer.
   `cd backend && uv run python -m app.evaluation.sample` → `amostra.json`
2. **Rótulos** — a tela não mostra a nota das regras nem a da IA. Os rótulos atuais foram propostos por um LLM
   (Claude), às cegas em relação ao ranking, e depois revisados pelo autor e pelo diretor da liga, que concordaram com
   eles. Isso é uma revisão, não uma rotulagem humana independente e às cegas. Para cada item: é IA aplicada à
   saúde ou à formação médica (sim/não) e quanto interessa à liga (0 a 3).
   `python eval/servir.py` → http://127.0.0.1:8765 → `rotulos.json`
3. **Métricas** — precisão, revocação e kappa do veto (reponderados pelo tamanho de cada estrato), Spearman
   entre cada nota e o interesse da pessoa, e intervalos de 95% por bootstrap.
   `cd backend && uv run python -m app.evaluation.metrics` → `resultado.json`

O código das métricas tem testes em `backend/tests/test_evaluation.py`.
