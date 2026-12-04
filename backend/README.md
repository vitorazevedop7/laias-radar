# LAIAS Radar — backend (v0)

API em FastAPI que coleta notícias/artigos sobre IA em saúde (PubMed), resume, classifica por tema,
pontua a relevância e gera rascunhos de posts (blog, legenda, carrossel). **Todo rascunho deve ser revisado por uma pessoa antes de publicar.**

## Como rodar

```powershell
# na raiz do repositório
docker compose up -d db            # PostgreSQL em localhost:5433
cd backend
uv sync
uv run uvicorn app.main:app --port 8000 --reload   # cria as tabelas na inicialização
uv run python -m app.seed          # (opcional) 12 itens DEMO fictícios; --force para inserir mesmo com dados
uv run pytest -q                   # testes (SQLite em memória, sem rede)
```

Tudo em contêiner: `docker compose up --build` (API em http://localhost:8000, docs em `/docs`).
Configuração por variáveis de ambiente / `.env` (veja `../.env.example`).

## Endpoints (`/api`)

| Método | Rota | Descrição |
|---|---|---|
| GET | `/health` | status, banco, provedor de IA, nº de itens |
| GET | `/items?week=&theme=&q=&limit=50` | itens da semana (padrão: a mais recente), por relevância |
| GET | `/items/{id}` | um item |
| GET | `/themes?week=` | contagem por tema |
| POST | `/scan` (ou `/collect`) `{source, days=7, max_results=40}` | coleta síncrona do PubMed; dedupe por (fonte, PMID) |
| GET | `/runs?limit=10` | últimas coletas |
| POST | `/items/{id}/drafts` `{kind}` | gera rascunho (`blog`, `legenda`, `carrossel`) |
| GET | `/drafts?item_id=&status=` | lista rascunhos |
| PATCH | `/drafts/{id}` | edita `content`, `title`, `slides`, `status` |
| DELETE | `/drafts/{id}` | remove rascunho |

Falhas de coleta (rede, tempo esgotado, PubMed fora do ar) não viram erro HTTP: a `CollectionRun` volta com `status: "erro"` e a mensagem em português.

## Estrutura

- `app/collectors/` — interface `Collector` + `PubMedCollector` (esearch + efetch). Novas fontes (RSS, YouTube, sites) implementam a mesma interface.
- `app/ai/` — protocolos `Summarizer` e `DraftWriter`; provedor `heuristico` (sem rede, determinístico) escolhido por `AI_PROVIDER`.
- `app/seed.py` — dados demo (journal "Demo — dados fictícios").

## Decisões pendentes

- **IA**: ainda não decidida. Hoje o resumo é heurístico (o texto do resumo original segue em inglês e isso é sinalizado). Para plugar um LLM, criar `app/ai/llm.py` com as duas interfaces e registrar em `app/ai/__init__.py` (`get_ai`). Nenhuma chave de API é necessária agora.
- **Migrações**: v0 usa `Base.metadata.create_all` na inicialização. Próximo passo: Alembic (mudanças de colunas não são aplicadas em tabelas já existentes).
- **Agendamento semanal**: a coleta é manual (`POST /scan`). Falta um agendador (cron/APScheduler/tarefa do Docker) e rodar fora da requisição.
- Outros: autenticação (não há), e-mail de contato para o NCBI (não enviado de propósito), busca de palestrantes (fase futura).
