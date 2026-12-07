# LAIAS Radar

Radar semanal de **IA aplicada à saúde** da LAIAS — Liga Acadêmica de IA Aplicada à Saúde (Faculdade de Ciências Médicas de MG).

Para quem: o diretor de inovação da liga, que precisa

- acompanhar novidades de IA na saúde (artigos, notícias, vídeos);
- postar no Instagram e no blog da liga;
- encontrar palestrantes para os alunos.

## O que o Radar já faz (v0.3)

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

6. **Login com Google**: só entra quem estiver na lista do `.env`. Administradores também **adicionam, testam,
   ligam/desligam, mudam o peso e removem fontes pela tela** (seção "Onde o Radar procura").

Temas e a nota inicial vêm de regras (provedor *heurístico*, sem IA). Com `AI_PROVIDER=gemini`, logo depois da varredura o **Gemini Flash-Lite** (plano grátis) reavalia os 100 itens de maior nota (tira o que está fora do tema e dá a nota final), escreve em português o resumo dos destaques da semana (30, mais os empatados com o último) e os rascunhos de post pedidos na tela. Se a IA falhar ou a cota acabar, fica o resumo automático. Tudo o que a IA escreve é rascunho: alguém revisa antes de publicar. Detalhes em [`docs/ia.md`](docs/ia.md).

Varredura automática semanal: toda segunda pelo GitHub Actions (`.github/workflows/weekly.yml`). Cada fonte busca
desde a última vez em que foi lida com sucesso (no mínimo 7 e no máximo 30 dias): semana sem varredura ou fonte fora do ar
não perde itens.

Ainda não: envio semanal, busca de palestrantes.

## Login com Google

1. No [Google Cloud Console](https://console.cloud.google.com/apis/credentials), crie um projeto e configure a
   **tela de consentimento OAuth** (tipo "Externo"; com o app em "Teste", adicione os e-mails da diretoria como usuários de teste).
2. Em **Credenciais → Criar credenciais → ID do cliente OAuth**, escolha **Aplicativo da Web** e cadastre o
   URI de redirecionamento autorizado: `http://localhost:5173/api/auth/callback` (em produção, `https://SEU-DOMINIO/api/auth/callback`).
3. No `.env`: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, um `SESSION_SECRET` aleatório, `PUBLIC_URL` e quem pode entrar:
   - `AUTH_ADMIN_EMAILS`: e-mails que também gerenciam fontes (ex.: o diretor de inovação);
   - `AUTH_ALLOWED_EMAILS` / `AUTH_ALLOWED_DOMAINS`: demais membros (e-mails ou domínios inteiros).
4. Troque `AUTH_DISABLED` para `false` e reinicie a API.

Tirar alguém da lista corta o acesso na hora (o papel é conferido a cada requisição).
`AUTH_DISABLED=true` é só para uso local sem Google: entra direto como admin "Modo local". Nunca use num servidor na internet.

## Fontes

Na primeira vez que a API sobe, as fontes de `backend/app/sources.yaml` são copiadas para o banco; depois disso,
quem manda é a tela (ou a API `/api/sources`). Pela tela dá para adicionar site/RSS, canal do YouTube (link, @nome ou ID)
e buscas no Google Notícias — toda fonte nova é testada antes de salvar. Por segurança, o servidor não busca endereços
de rede interna.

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

**No servidor**, de graça: banco no Neon, telas + API no Render e a rodada semanal (varredura + IA, toda segunda)
no GitHub Actions. Passo a passo em [`docs/deploy.md`](docs/deploy.md), com a alternativa de VPS paga.
Rodada semanal à mão: `uv run python -m app.weekly`.

Testes do backend: `cd backend && uv run pytest -q`.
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
.github/workflows/  rodada semanal (varredura + IA)
docs/       decisões e referências de design
.claude/skills/     skills do projeto (seleção do ECC)
```

## Decisões em aberto

- **Frontend**: começamos com React + Vite + TS (SPA simples servida separada da API). Dá para trocar por Next.js se o blog público morar aqui.
- **IA**: MVP com IA gratuita e heurístico como reserva; pago depois, se aprovado. Decisão, cuidados e candidatos em [`docs/ia.md`](docs/ia.md). Escolha do MVP: Gemini Flash-Lite (plano grátis), já implementado. A chave vai só no `.env` (`GEMINI_API_KEY`) e **nunca** vai para o GitHub.

Design: ver [docs/design.md](docs/design.md).
