# LAIAS Radar

Radar semanal de **IA aplicada à saúde** da LAIAS — Liga Acadêmica de IA Aplicada à Saúde (Faculdade de Ciências Médicas de MG).

Para quem: o diretor de inovação da liga, que precisa

- acompanhar novidades de IA na saúde (artigos, notícias, vídeos);
- postar no Instagram e no blog da liga;
- encontrar palestrantes para os alunos.

## O que a versão 0.1 já faz

1. **Coleta** artigos novos no PubMed (NCBI E-utilities) — botão "Coletar artigos agora" ou `POST /api/collect`.
2. **Resume** cada item em português, com **tema** e **nota de relevância** (0–100). Por enquanto com um provedor *heurístico* (sem IA, determinístico) — a IA ainda não foi escolhida.
3. **Lista a semana** do mais relevante para o menos, com filtro por tema, busca e seletor de semana.
4. **Gera rascunhos** de post (blog, legenda, carrossel) com um clique. Todo rascunho nasce como "Rascunho" e passa por "Revisado" → "Aprovado": uma pessoa sempre revisa antes de publicar.

Ainda não: outras fontes (RSS, sites, YouTube), IA real nos resumos, envio semanal, busca de palestrantes, agendamento automático.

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
Reprocessar resumos/notas depois de mudar a heurística ou o provedor de IA: `uv run python -m app.rescore`.

## Estrutura

```
backend/    FastAPI + SQLAlchemy 2 + PostgreSQL (ver backend/README.md)
  app/collectors/   coletores (PubMed hoje; interface pronta para RSS/YouTube/sites)
  app/ai/           provedores de IA (Summarizer, DraftWriter) — hoje "heuristico"
frontend/   React + Vite + TypeScript
  src/VitalSigns.tsx   animação do hero (terminal × saúde)
docs/       decisões e referências de design
.claude/skills/     skills do projeto (seleção do ECC)
```

## Decisões em aberto

- **Frontend**: começamos com React + Vite + TS (SPA simples servida separada da API). Dá para trocar por Next.js se o blog público morar aqui.
- **IA**: provedor ainda não escolhido. O ponto de extensão é `backend/app/ai/__init__.py` (`AI_PROVIDER`). A chave vai em `.env` (`ANTHROPIC_API_KEY` ou equivalente) e **nunca** vai para o GitHub.
- **Migrações**: hoje `create_all` no startup; Alembic entra antes da primeira mudança de esquema.
- **Agendamento semanal**: cron / tarefa agendada chamando `POST /api/collect`.

Design: ver [docs/design.md](docs/design.md).
