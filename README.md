# LAIAS Radar

[![CI](https://github.com/vitorazevedop7/laias-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/vitorazevedop7/laias-radar/actions/workflows/ci.yml)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-19-61dafb?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-Flash--Lite-8E75B2?logo=googlegemini&logoColor=white)

**O que aconteceu em IA na saúde, resumido toda semana.** Um radar que varre ~140 fontes (revistas científicas,
preprints, portais de notícia e canais do YouTube), filtra o que interessa a quem estuda e ensina medicina, dá nota,
resume em português com IA e transforma os melhores itens em rascunhos de post para a liga revisar.

Feito para a LAIAS — Liga Acadêmica de IA Aplicada à Saúde (Faculdade de Ciências Médicas de MG) — e em uso por ela.
No ar em **[laias-radar.onrender.com](https://laias-radar.onrender.com)**: qualquer pessoa lê os destaques da semana;
membros da liga entram com Google para varrer as fontes e gerar rascunhos.
O site roda no plano grátis do Render: se ninguém o visitou nos últimos minutos, a primeira tela leva até ~40 s para abrir.

Autor: **Vitor Augusto Viana Azevedo**.

> **In English —** LAIAS Radar is a weekly "AI in healthcare" radar built for a medical school's student league. It
> collects from ~140 sources (journals, PubMed, Europe PMC, medRxiv, arXiv, news sites and YouTube channels), filters
> and deduplicates, scores each item for the league's audience, and uses Gemini to re-rank the top items and write
> Portuguese summaries and social-media drafts — always as drafts that a person reviews. FastAPI + PostgreSQL +
> React/TypeScript, Google OAuth (PKCE) with roles, Alembic migrations, 93 automated tests in CI, a weekly GitHub Actions
> run, and a R$ 0/month deployment (Render + Neon). A blind, stratified evaluation on 80 production items shows the
> Gemini re-ranking tracks relevance far better than the rules alone (Spearman 0.86 vs 0.61) with a 93%-precise
> off-topic veto ([details](docs/avaliacao.md)).

[![Demonstração do LAIAS Radar (1 min) — clique para ver o vídeo](docs/video/preview.gif)](docs/video/laias-radar-demo.mp4)

▶ **[Vídeo de demonstração (1 min)](docs/video/laias-radar-demo.mp4)** — gravado e montado por código
([`video/`](video/README.md): roteiro no Chrome sem janela + Remotion).

![Abertura do LAIAS Radar](docs/img/hero.webp)

| Destaques da semana | Um item aberto |
|---|---|
| ![Lista de destaques com abas por tipo, temas e nota](docs/img/radar.webp) | ![Item com nota da IA, motivo e resumo em português](docs/img/item.webp) |

![Fontes agrupadas por tipo, com gestão pela tela](docs/img/fontes.webp)

## Arquitetura

```mermaid
flowchart LR
    subgraph Fontes["~140 fontes"]
        F1[Revistas e PubMed]
        F2[Europe PMC, medRxiv, arXiv]
        F3[Notícias e Google Notícias]
        F4[Canais do YouTube]
    end
    GA[GitHub Actions<br/>toda segunda] --> C
    U[Membro da liga<br/>botão Varrer] --> C
    Fontes --> C[Coletores<br/>um protocolo só]
    C --> R[Filtro de assunto<br/>+ deduplicação]
    R --> H[Nota por regras<br/>explicável, sem IA]
    H --> DB[(PostgreSQL)]
    DB --> G[Gemini Flash-Lite<br/>reavalia os 100 primeiros,<br/>resume os 30 destaques]
    G --> DB
    DB --> API[FastAPI]
    API --> W[React + TypeScript]
    W --> P[Pessoa revisa<br/>Rascunho → Revisado → Aprovado]
```

## Destaques técnicos

- **Coleta extensível**: cada tipo de fonte (RSS, YouTube, Google Notícias, arXiv, medRxiv, Europe PMC, PubMed)
  implementa o mesmo protocolo (`backend/app/collectors/base.py`). Cada fonte busca desde a última leitura com
  sucesso (7 a 30 dias), então semana sem varredura ou fonte fora do ar não perde itens.
- **Relevância em duas etapas**: regras explicáveis dão a nota inicial (tema, Brasil/SUS, formação médica, evidência,
  repercussão); depois o Gemini reavalia os 100 primeiros e veta o que está fora do tema. Sem IA, o sistema
  continua funcionando só com as regras.
- **IA medida, não suposta**: numa amostra estratificada de 80 itens de produção, rotulada às cegas, o veto da IA
  acerta 93% das vezes (kappa 0,83) e a nota dela acompanha o interesse bem melhor que a das regras (Spearman 0,86
  contra 0,61; diferença +0,25, IC 95% de +0,11 a +0,42). Método, erros e limitações em
  [`docs/avaliacao.md`](docs/avaliacao.md).
- **IA com orçamento**: usa o plano grátis do Gemini, para depois de falhas seguidas (ex.: sobrecarga HTTP 503) e
  retoma de onde parou na rodada seguinte. A tela mostra o progresso enquanto a IA trabalha.
- **Pessoa no controle**: tudo o que a IA escreve nasce como rascunho e passa por Revisado → Aprovado. Nada é
  publicado sozinho.
- **Segurança**: login com Google (OpenID Connect + PKCE), papéis de membro e admin conferidos a cada requisição,
  segredos só em variáveis de ambiente, proteção contra SSRF ao testar fontes novas (o servidor não busca endereços
  de rede interna) e travas que impedem subir em produção com login desligado.
- **Deploy de custo zero**: uma imagem Docker (React compilado servido pelo FastAPI) no Render, banco no Neon e a
  rodada semanal (varredura + IA) no GitHub Actions. Ver [`docs/deploy.md`](docs/deploy.md).

**Stack:** Python 3.12, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL · React, TypeScript, Vite · Gemini Flash-Lite ·
Docker, GitHub Actions, Render, Neon · pytest.

## O que o Radar faz

1. **Varre ~140 fontes** sem chave de API:
   revistas de saúde digital, PubMed, Europe PMC, medRxiv, arXiv, portais de notícia (inclusive brasileiros),
   buscas no Google Notícias e 34 canais do YouTube. Botão "Varrer as fontes agora" ou `POST /api/scan`
   (`/api/collect` também funciona; a tela usa `/scan` porque bloqueadores de anúncio barram URLs terminadas em `/collect`).
2. **Filtra pelo assunto**: fica o que fala de IA ou de tecnologia em saúde (fontes só de IA em saúde entram inteiras);
   o resto sai. Junta a mesma história vinda de veículos diferentes e conta as menções.
3. **Dá nota pensando no público da LAIAS** (estudantes, residentes, professores): IA + saúde, Brasil/SUS,
   português, formação médica, impacto clínico, IA generativa, evidência forte, data e repercussão.
4. **Mostra só os destaques**: os 30 mais relevantes da semana, no máximo 4 por veículo e com cotas por tipo
   (artigos, preprints, notícias, vídeos), com abas por tipo, filtro por tema e busca.
5. **Resume** em português e **gera rascunhos** de post (blog, legenda, carrossel). Todo rascunho nasce como
   "Rascunho" e passa por "Revisado" → "Aprovado": uma pessoa sempre revisa antes de publicar.

6. **Leitura aberta, ações com login**: qualquer pessoa lê os destaques, os resumos e as fontes (com o aviso de que
   os resumos da IA não foram revisados). Varrer, gerar rascunhos e ver os rascunhos exige login com Google de quem
   está na lista do `.env`. Administradores também **adicionam, testam, ligam/desligam, mudam o peso e removem fontes
   pela tela**. `PUBLIC_READ=false` fecha tudo atrás do login.

Temas e a nota inicial vêm de regras (provedor *heurístico*, sem IA). Com `AI_PROVIDER=gemini`, logo depois da varredura o **Gemini Flash-Lite** (plano grátis) reavalia os 100 itens de maior nota (tira o que está fora do tema e dá a nota final), escreve em português o resumo dos destaques da semana (30, mais os empatados com o último) e os rascunhos de post pedidos na tela. Se a IA falhar ou a cota acabar, fica o resumo automático. Tudo o que a IA escreve é rascunho: alguém revisa antes de publicar. Detalhes em [`docs/ia.md`](docs/ia.md).

Varredura automática semanal: toda segunda pelo GitHub Actions (`.github/workflows/weekly.yml`). Cada fonte busca
desde a última vez em que foi lida com sucesso (no mínimo 7 e no máximo 30 dias): semana sem varredura ou fonte fora do ar
não perde itens.

## Fontes

Na primeira vez que a API sobe, as fontes de `backend/app/sources.yaml` são copiadas para o banco; depois disso,
quem manda é a tela (ou a API `/api/sources`). Pela tela dá para adicionar site/RSS, canal do YouTube (link, @nome ou ID)
e buscas no Google Notícias — toda fonte nova é testada antes de salvar. Por segurança, o servidor não busca endereços
de rede interna.

## Como rodar

Pré-requisitos: Docker, [uv](https://docs.astral.sh/uv/) e Node 22+.

```bash
cp .env.example .env            # nunca versione o .env; sem Google, use AUTH_DISABLED=true (admin local)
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
Para usar contas reais, configure o login com Google: [`docs/login-google.md`](docs/login-google.md).

**No servidor**, de graça: banco no Neon, telas + API no Render e a rodada semanal (varredura + IA, toda segunda)
no GitHub Actions. Passo a passo em [`docs/deploy.md`](docs/deploy.md), com a alternativa de VPS paga.
Rodada semanal à mão: `uv run python -m app.weekly`.

Testes e lint (os mesmos do CI): `cd backend && uv run pytest -q && uv run ruff check .`;
`cd frontend && npm run lint && npm run build`.
Reprocessar notas depois de mudar a heurística ou os pesos das fontes: `uv run python -m app.rescore` (resumos escritos pela IA são mantidos).
Rodar à mão a etapa de IA (reavaliação + resumos) da semana atual (ou de outra: `2026-W49`): `uv run python -m app.ai.enrich`.
Migrações (Alembic) rodam sozinhas no startup; para criar uma nova: `uv run alembic revision --autogenerate -m "..."`.

## Estrutura

```
backend/    FastAPI + SQLAlchemy 2 + PostgreSQL (ver backend/README.md)
  app/sources.yaml  carga inicial das fontes (depois, editadas pela tela)
  app/auth.py       login com Google e permissões
  app/collectors/   coletores: feeds (RSS, YouTube, Google Notícias, arXiv), Europe PMC, medRxiv, PubMed
  app/migrations/   migrações do banco (Alembic)
  app/ai/           provedores de IA: "heuristico" (regras) e "gemini" (llm.py, enrich.py)
frontend/   React + Vite + TypeScript
  src/VitalSigns.tsx   animação do hero (terminal × saúde)
Dockerfile, render.yaml   imagem e Render; compose.prod.yml + deploy/ para VPS (docs/deploy.md)
.github/workflows/  CI (testes, lint, build), rodada semanal (varredura + IA) e visita que mantém o site acordado
docs/       deploy, avaliação e decisões sobre a IA, login com Google e referências de design
eval/       amostra rotulada às cegas e tela de rotular (avaliação da IA)
```

## Próximos passos

- **Rótulos humanos na avaliação da IA**: hoje os rótulos foram dados por outro modelo (Claude); falta um membro da
  liga rotular a mesma amostra, na tela que já existe em [`eval/`](eval/README.md).
- **Testes do frontend** (hoje o CI faz lint, type-check e build).
- **Busca de palestrantes** para os eventos da liga.

Decisões e cuidados com a IA (privacidade do plano grátis, limites, troca de provedor) em [`docs/ia.md`](docs/ia.md);
design em [`docs/design.md`](docs/design.md).

Durante o desenvolvimento, o Claude Code consulta uma seleção de skills do [ECC](https://github.com/affaan-m/ECC)
(licença MIT: FastAPI, Postgres, testes, React, segurança…). Elas ficam só na máquina de quem desenvolve
(`.claude/skills/`, fora do git) e não fazem parte do Radar.

## Licença

[MIT](LICENSE) © Vitor Augusto Viana Azevedo
