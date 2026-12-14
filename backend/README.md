# LAIAS Radar — backend

API em FastAPI que varre ~140 fontes, filtra o que é IA/tecnologia em saúde, dá nota, resume com IA e gera
rascunhos de post. Em produção também serve o frontend compilado (`app/web.py`). Visão geral do produto no
[README principal](../README.md).

## Como rodar

```powershell
# na raiz do repositório
docker compose up -d db            # PostgreSQL em localhost:5433
cd backend
uv sync
uv run uvicorn app.main:app --port 8000 --reload   # migrações (Alembic) rodam no startup; docs em /docs
uv run python -m app.seed          # (opcional) 12 itens DEMO fictícios; --force para inserir mesmo com dados
```

Configuração por variáveis de ambiente / `.env` (veja [`../.env.example`](../.env.example)).

| Comando | O que faz |
|---|---|
| `uv run pytest -q` | testes (SQLite em memória, sem rede nem chave de API) |
| `uv run ruff check .` | lint (o mesmo do CI) |
| `uv run python -m app.weekly` | rodada semanal: varredura + IA (é o que o GitHub Actions roda) |
| `uv run python -m app.ai.enrich [2026-W49]` | só a etapa de IA (reavaliação + resumos) de uma semana |
| `uv run python -m app.rescore` | refaz as notas depois de mudar a heurística ou os pesos (mantém o que a IA escreveu) |
| `uv run alembic revision --autogenerate -m "..."` | cria uma migração nova |

## Endpoints (`/api`)

Leitura é aberta a visitantes (`PUBLIC_READ=true`, o padrão); ações exigem login com Google; gestão de fontes
exige papel de admin. O papel é conferido a cada requisição.

| Acesso | Método | Rota | Descrição |
|---|---|---|---|
| público | GET | `/ping`, `/health` | health check leve / status com banco, provedor de IA e nº de itens |
| leitura | GET | `/items?week=&theme=&kind=&q=` | destaques da semana, por relevância |
| leitura | GET | `/items/{id}`, `/themes?week=` | um item / contagem por tema |
| leitura | GET | `/ai/status` | progresso da IA na semana (a tela mostra enquanto ela trabalha) |
| leitura | GET | `/sources` | fontes cadastradas |
| login | POST | `/scan` `{source, days, max_results}` | varre as fontes ativas (ou uma); a IA roda depois, em segundo plano |
| login | GET | `/runs` | últimas varreduras, por fonte |
| login | POST · GET · PATCH · DELETE | `/items/{id}/drafts`, `/drafts…` | rascunhos (`blog`, `legenda`, `carrossel`): Rascunho → Revisado → Aprovado |
| admin | POST · PATCH · DELETE | `/sources/test`, `/sources…` | testa, cria, liga/desliga, muda o peso e remove fontes |
| — | GET · POST | `/auth/login`, `/auth/callback`, `/auth/me`, `/auth/logout` | OpenID Connect + PKCE com Google |

Falha de uma fonte (rede, tempo esgotado, site fora do ar) não derruba a varredura: a execução daquela fonte volta
com `status: "erro"` e a mensagem em português, e as demais seguem.

## Estrutura

| Caminho | Papel |
|---|---|
| `app/collectors/` | protocolo `Collector` (`base.py`) e coletores: feeds (RSS, YouTube, Google Notícias, arXiv), Europe PMC, medRxiv, PubMed |
| `app/services.py` | varredura: coleta, filtro de assunto, deduplicação entre veículos e gravação |
| `app/topics.py` | detecção de assunto e tema em inglês e português |
| `app/ai/heuristic.py` | provedor `heuristico`: nota explicável por regras, resumo e rascunhos sem rede |
| `app/ai/llm.py`, `review.py`, `enrich.py` | provedor `gemini`: reavaliação do topo, resumos e rascunhos em JSON, com orçamento e retomada |
| `app/highlights.py` | os 30 destaques da semana, com teto por veículo e cotas por tipo |
| `app/auth.py` | login com Google, sessão assinada e papéis (membro, admin) |
| `app/netguard.py` | proteção contra SSRF: o servidor não busca endereços de rede interna |
| `app/migrations/` | migrações do banco (Alembic) |
| `app/sources.yaml` | carga inicial das fontes; depois quem manda é a tela |

Novo coletor: implemente o protocolo de `app/collectors/base.py`. Novo provedor de IA: implemente `Summarizer` e
`DraftWriter` de `app/ai/base.py` e registre em `app/ai/__init__.py` (escolhido por `AI_PROVIDER`).
Decisões sobre a IA em [`../docs/ia.md`](../docs/ia.md).
