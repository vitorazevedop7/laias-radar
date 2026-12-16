# LAIAS Radar

English · [Português](README.pt-BR.md)

[![CI](https://github.com/vitorazevedop7/laias-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/vitorazevedop7/laias-radar/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-19-61dafb?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-Flash--Lite-8E75B2?logo=googlegemini&logoColor=white)

**A weekly digest of what happened in AI in healthcare.** LAIAS Radar collects from ~140 sources (journals, PubMed,
Europe PMC, medRxiv, arXiv, news sites, Google News searches and YouTube channels), keeps what matters to medical
students and teachers, scores it, summarizes it in Portuguese with an LLM, and turns the best items into social-media
drafts that a person reviews before anything is published.

Built for and used every week by the Liga Acadêmica de IA na Saúde (LAIAS), FCM-MG, a medical school's student league on AI in healthcare.
The league's institutional website ([laias.com.br](https://laias.com.br)) is a separate project and was not built by
the author of this repository; this repository is only the Radar.

Live at **[laias-radar.onrender.com](https://laias-radar.onrender.com)**. Anyone can read the weekly highlights;
league members sign in with Google to run scans and generate drafts. The site runs on Render's free plan, so if
nobody has visited it recently, the first page takes about 30-40 s to wake up.

Author: **Vitor Augusto Viana Azevedo**. The interface and generated content are in Portuguese.

[![LAIAS Radar demo (1 min), click to watch](docs/video/preview.gif)](docs/video/laias-radar-demo.mp4)

**[Demo video (1 min)](docs/video/laias-radar-demo.mp4)**, recorded and edited by code
([`video/`](video/README.md): a headless Chrome script plus Remotion).

![LAIAS Radar landing page](docs/img/hero.webp)

| Weekly highlights | An open item |
|---|---|
| ![Highlights list with tabs by type, topics and score](docs/img/radar.webp) | ![Item with the AI score, its reason and a Portuguese summary](docs/img/item.webp) |

![Sources grouped by type, managed from the UI](docs/img/fontes.webp)

## Features

- **Collects ~140 sources without API keys**: digital health journals, PubMed, Europe PMC, medRxiv, arXiv, news
  sites (including Brazilian ones), Google News searches and 34 YouTube channels.
- **Filters by topic and deduplicates**: keeps items about AI or technology in healthcare, merges the same story from
  different outlets and counts the mentions.
- **Scores for the league's audience** (students, residents, teachers): AI plus health, Brazil and its public health
  system (SUS), Portuguese content, medical education, clinical impact, generative AI, strength of evidence, recency
  and reach.
- **Shows only the highlights**: the 30 most relevant items of the week, at most 4 per outlet, with quotas per type
  (papers, preprints, news, videos), tabs, topic filters and search.
- **Summaries and drafts**: Portuguese summaries plus blog, caption and carousel drafts. Every draft starts as
  Draft and moves through Reviewed and Approved. Nothing is published automatically.
- **Open reading, actions behind login**: anyone can read highlights, summaries and sources. Scanning and drafts
  require Google sign-in from an allow-list. Admins can add, test, enable, disable, reweight and remove sources from
  the UI.
- **Weekly run**: a GitHub Actions job scans every Monday and runs the AI stage. Each source fetches everything since
  its last successful read (7 to 30 days), so a skipped week or a source that was down does not lose items.

## Architecture

```mermaid
flowchart LR
    subgraph Sources["~140 sources"]
        F1[Journals and PubMed]
        F2[Europe PMC, medRxiv, arXiv]
        F3[News and Google News]
        F4[YouTube channels]
    end
    GA[GitHub Actions<br/>every Monday] --> C
    U[League member<br/>Scan button] --> C
    Sources --> C[Collectors<br/>one protocol]
    C --> R[Topic filter<br/>+ deduplication]
    R --> H[Rule-based score<br/>explainable, no AI]
    H --> DB[(PostgreSQL)]
    DB --> G[Gemini Flash-Lite<br/>re-ranks the top 100,<br/>summarizes the highlights]
    G --> DB
    DB --> API[FastAPI]
    API --> W[React + TypeScript]
    W --> P[Human review<br/>Draft → Reviewed → Approved]
```

- **Collectors** for each source type (RSS, YouTube, Google News, arXiv, medRxiv, Europe PMC, PubMed) implement the
  same protocol in [`backend/app/collectors/base.py`](backend/app/collectors/base.py).
- **One Docker image**: the compiled React app is served by FastAPI. It runs on Render, with PostgreSQL on Neon and
  the weekly run on GitHub Actions. See [`docs/deploy.md`](docs/deploy.md) (in Portuguese).

## AI pipeline

Relevance is decided in two stages, so the LLM only sees a small, already filtered set.

1. **Rules for every item.** An explainable heuristic gives each item its topics and an initial score. It is free,
   deterministic and covers thousands of items per week. Without an API key, the whole system runs on this stage
   alone.
2. **Gemini re-ranks the weekly top 100.** Gemini Flash-Lite reads the 100 highest-scoring items (plus any item that
   enters the highlights through a type quota), in batches of 10. For each item it returns an off-topic veto, a score
   from 0 to 100 and a reason. Vetoed items leave the highlights but stay searchable. The LLM then writes Portuguese
   summaries for the highlights, one item per request.

How the LLM stage is made safe to run unattended
([`backend/app/ai/llm.py`](backend/app/ai/llm.py), [`review.py`](backend/app/ai/review.py),
[`enrich.py`](backend/app/ai/enrich.py)):

- **Validated JSON output.** Requests use `response_format: json_object` at temperature 0.3. Scores are clamped and
  too-short texts are rejected.
- **ID checks.** Every verdict in a batch must come back with the item's `id` and the first words of its title. A
  verdict that does not match is discarded, so the model cannot attach a score to the wrong item. Summaries are
  requested one item at a time for the same reason.
- **Prompt-injection defense.** Scraped text is wrapped in `<item>` / `<itens>` delimiters, and the prompt tells the
  model to treat it only as data and never follow instructions inside it. There is a test for this.
- **Retry with backoff** only on HTTP 429, 5xx and network errors, a fixed pause between requests to stay inside the
  free-tier rate limit, and a stop after 3 consecutive failures.
- **Resumable runs.** Items already reviewed or summarized are not sent again, so a failed run picks up where it
  stopped. A second scheduled run on Monday afternoon completes whatever failed in the morning (for example, Gemini
  503 overload).
- **Heuristic fallback.** If the LLM fails or the quota runs out, items keep the rule-based score and summary, and
  the scan never stops.
- **API key hygiene.** The key travels only in the `Authorization` header and never appears in URLs, logs, errors or
  `repr` (tested).

The model choice is documented in [`docs/ia.md`](docs/ia.md) (in Portuguese): Gemini Flash, Gemini Flash-Lite and
Groq `gpt-oss-120b` were compared on the same 20 items. Groq was dropped because it swapped two summaries and changed
a p-value.

## Evaluation

The LLM stage is measured on real data, not assumed
([`docs/avaliacao.md`](docs/avaliacao.md), in Portuguese; raw numbers in
[`eval/resultado.json`](eval/resultado.json)).

- **Sample:** 80 production items, stratified from the 306 items the LLM had already reviewed (30 vetoed, 50 kept,
  split by the LLM's score band), with a fixed seed.
- **Labels:** for each item, whether it is AI applied to healthcare or medical education (yes/no) and how relevant it
  is to the league (0 to 3).
- **Metrics:** precision, recall and Cohen's kappa for the veto, reweighted by stratum size; Spearman correlation
  between each score and the labeled relevance; 95% confidence intervals from a stratified bootstrap (2,000
  resamples). The metrics code has tests in
  [`backend/tests/test_evaluation.py`](backend/tests/test_evaluation.py).

| Result | Value | 95% CI |
|---|---|---|
| Off-topic veto precision | 93% | 83% to 100% |
| Off-topic veto recall | 81% | 65% to 100% |
| Veto agreement (Cohen's kappa) | 0.83 | 0.68 to 0.95 |
| Spearman, rule-based score | 0.61 | 0.46 to 0.75 |
| Spearman, Gemini score | 0.86 | 0.81 to 0.91 |
| Gain from Gemini (difference) | +0.25 | +0.11 to +0.42 |

The confidence interval of the gain does not cross zero. Among the top 20 items of the sample, 16 of 20 had medium or
high relevance under the rules and 20 of 20 under Gemini.

**About the labels:** labels were proposed by an LLM and then reviewed by the author and the league's director, who
agreed with them. This is a review, not independent blind labeling, so treat the numbers as indicative. Other limits:
n = 80, so the intervals are wide, and the evaluation says nothing about good items that the rules ranked below the
top 100. A labeling screen for independent labels is ready in [`eval/`](eval/README.md).

## Tech stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL
- **Frontend:** React 19, TypeScript, Vite
- **AI:** Gemini Flash-Lite through an OpenAI-compatible endpoint (free tier), with a rule-based fallback provider
- **Infrastructure:** Docker, GitHub Actions, Render, Neon
- **Tests:** pytest, ruff; oxlint and `tsc` on the frontend

## Key engineering decisions

- **Rules first, LLM second.** Rules handle thousands of items for free and explain their scores; the LLM is spent
  only on the top 100, about 10-15 requests per week for the re-ranking. This keeps the project inside a free tier
  and keeps working when the LLM is down.
- **Switching LLM is configuration, not a rewrite.** Providers implement the same protocols
  (`backend/app/ai/base.py`) and are chosen by `AI_PROVIDER` in `.env`.
- **A person stays in control.** Everything the LLM writes is a draft, and the UI labels AI summaries as unreviewed.
- **Incremental collection.** Each source reads from its last successful fetch, so outages and skipped weeks do not
  create gaps.
- **Security:** Google sign-in with OpenID Connect and PKCE, member and admin roles checked on every request, secrets
  only in environment variables, SSRF protection when testing new sources (including redirects), and a guard that
  refuses to start in production with login disabled.
- **Zero-cost deployment:** Render free plan, Neon and GitHub Actions. A scheduled job keeps the site awake during
  Brazilian daytime hours.

## Testing and CI

- 93 backend tests, all without network access (HTTP calls go through fake transports). 21 of them cover the LLM
  pipeline and 6 cover the evaluation metrics.
- CI runs `ruff` and `pytest` on the backend and `oxlint`, `tsc` and the production build on the frontend.
- There are no frontend tests yet.

## Running locally

Requirements: Docker, [uv](https://docs.astral.sh/uv/) and Node 22+.

```bash
cp .env.example .env            # never commit .env; without Google, use AUTH_DISABLED=true (local admin)
docker compose up -d db         # PostgreSQL on localhost:5433

cd backend
uv sync
uv run uvicorn app.main:app --port 8000     # API at http://localhost:8000/docs
uv run python -m app.seed                   # optional: 12 fictional DEMO items (only if the database is empty)

cd ../frontend
npm install
npm run dev                                 # http://localhost:5173 (proxy /api → :8000)
```

Or run the whole API in containers: `docker compose up -d` (db + api).
For real accounts, set up Google sign-in: [`docs/login-google.md`](docs/login-google.md) (in Portuguese).

Other commands:

- Tests and lint (same as CI): `cd backend && uv run pytest -q && uv run ruff check .`;
  `cd frontend && npm run lint && npm run build`
- Weekly run by hand: `uv run python -m app.weekly`
- LLM stage only (re-ranking and summaries) for the current week, or another one such as `2026-W49`:
  `uv run python -m app.ai.enrich`
- Recompute scores after changing the heuristic or source weights: `uv run python -m app.rescore`
- Migrations (Alembic) run on startup; to create one: `uv run alembic revision --autogenerate -m "..."`

## Project structure

```
backend/    FastAPI + SQLAlchemy 2 + PostgreSQL (see backend/README.md)
  app/sources.yaml  initial source list (afterwards edited in the UI)
  app/auth.py       Google sign-in and permissions
  app/collectors/   collectors: feeds (RSS, YouTube, Google News, arXiv), Europe PMC, medRxiv, PubMed
  app/migrations/   database migrations (Alembic)
  app/ai/           AI providers: "heuristico" (rules) and "gemini" (llm.py, review.py, enrich.py)
  app/evaluation/   evaluation sampling and metrics
frontend/   React + Vite + TypeScript
Dockerfile, render.yaml   image and Render; compose.prod.yml + deploy/ for a VPS (docs/deploy.md)
.github/workflows/  CI, weekly run (scan + AI) and the keep-awake ping
docs/       deployment, evaluation, AI decisions, Google sign-in and design notes (in Portuguese)
eval/       evaluation sample, labels, results and labeling screen
```

## Project status and limitations

- Deployed and running: the weekly GitHub Actions run scans the sources and runs the LLM stage on the production
  database.
- The evaluation labels were LLM-proposed and reviewed, not independently labeled (see Evaluation).
- No frontend tests yet.
- The free Gemini tier may use submitted content for training, so only public articles and news are sent.
- LLM token usage and cost are not tracked yet.

## License

[MIT](LICENSE) © Vitor Augusto Viana Azevedo
