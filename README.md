# LAIAS Radar

Radar semanal de **IA aplicada à saúde** da LAIAS — Liga Acadêmica de IA Aplicada à Saúde (Faculdade de Ciências Médicas de MG).

Para quem: o diretor de inovação da liga, que precisa

- acompanhar novidades de IA na saúde (artigos, notícias, vídeos);
- postar no Instagram e no blog da liga;
- encontrar palestrantes para os alunos.

## O que a versão 0.2 já faz

1. **Varre ~140 fontes** sem chave de API (lista em `backend/app/sources.yaml`, editável):
   revistas de saúde digital, PubMed, Europe PMC, medRxiv, arXiv, portais de notícia (inclusive brasileiros),
   buscas no Google Notícias e 34 canais do YouTube. Botão "Varrer as fontes agora" ou `POST /api/collect`.
2. **Filtra pelo assunto**: fica o que fala de IA ou de tecnologia em saúde (fontes só de IA em saúde entram inteiras);
   o resto sai. Junta a mesma história vinda de veículos diferentes e conta as menções.
3. **Dá nota pensando no público da LAIAS** (estudantes, residentes, professores): IA + saúde, Brasil/SUS,
   português, formação médica, impacto clínico, IA generativa, evidência forte, data e repercussão.
4. **Mostra só os destaques**: os 30 mais relevantes da semana, no máximo 4 por veículo e com cotas por tipo
   (artigos, preprints, notícias, vídeos), com abas por tipo, filtro por tema e busca.
5. **Resume** em português e **gera rascunhos** de post (blog, legenda, carrossel). Todo rascunho nasce como
   "Rascunho" e passa por "Revisado" → "Aprovado": uma pessoa sempre revisa antes de publicar.

Resumos e notas ainda vêm do provedor *heurístico* (sem IA, determinístico) — a IA ainda não foi escolhida.

Ainda não: IA real nos resumos, varredura automática semanal, envio semanal, busca de palestrantes.

## Como rodar

Pré-requisitos: Docker, [uv](https://docs.astral.sh/uv/) e Node 22+.

```bash
cp .env.example .env            # nunca versione o .env
docker compose up -d db         # PostgreSQL em localhost:5433

cd backend
uv sync
uv run uvicorn app.main:app --port 8000     # API em http://localhost:8000/docs
uv run python -m app.seed                   # opcional: 12 itens DEMO fictícios (só se o banco estiver vazio)

cd ../frontend
npm install
npm run dev                                 # http://localhost:5173 (proxy /api → :8000)
```

Ou a API inteira em contêiner: `docker compose up -d` (db + api).

Testes do backend: `cd backend && uv run pytest -q`.
Reprocessar resumos/notas depois de mudar a heurística, os pesos das fontes ou o provedor de IA: `uv run python -m app.rescore`.
Migrações (Alembic) rodam sozinhas no startup; para criar uma nova: `uv run alembic revision --autogenerate -m "..."`.

## Estrutura

```
backend/    FastAPI + SQLAlchemy 2 + PostgreSQL (ver backend/README.md)
  app/sources.yaml  lista de fontes da varredura (peso, idioma, tipo)
  app/collectors/   coletores: feeds (RSS, YouTube, Google Notícias, arXiv), Europe PMC, medRxiv, PubMed
  app/migrations/   migrações do banco (Alembic)
  app/ai/           provedores de IA (Summarizer, DraftWriter) — hoje "heuristico"
frontend/   React + Vite + TypeScript
  src/VitalSigns.tsx   animação do hero (terminal × saúde)
docs/       decisões e referências de design
.claude/skills/     skills do projeto (seleção do ECC)
```

## Decisões em aberto

- **Frontend**: começamos com React + Vite + TS (SPA simples servida separada da API). Dá para trocar por Next.js se o blog público morar aqui.
- **IA**: provedor ainda não escolhido. O ponto de extensão é `backend/app/ai/__init__.py` (`AI_PROVIDER`). A chave vai em `.env` (`ANTHROPIC_API_KEY` ou equivalente) e **nunca** vai para o GitHub.
- **Agendamento semanal**: cron / tarefa agendada chamando `POST /api/collect`.

Design: ver [docs/design.md](docs/design.md).
