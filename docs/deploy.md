# Radar no servidor — caminho grátis (Neon + GitHub Actions + Render)

Decisão de 07/12/2026: o MVP roda **sem custo** em três serviços gratuitos. A VM grátis da Oracle foi descartada:
no Brasil o cadastro só aceitou CNPJ. Se um dia a liga pagar um servidor, a seção
[Alternativa: VPS paga](#alternativa-vps-paga) usa os mesmos arquivos.

## Como fica

```
 GitHub Actions (toda segunda, 8h)          Render (grátis)                 Neon (grátis)
 varredura + IA da semana  ───────────────────────────────────────────────▶  PostgreSQL
                                            telas + API (/api)  ──────────▶
 diretoria ──https──▶ laias-radar.onrender.com
```

| Peça | Arquivo | O que faz |
|---|---|---|
| Neon | — | Banco PostgreSQL. O Radar usa ~15 MB; o plano grátis tem 0,5–1 GB |
| GitHub Actions | `.github/workflows/weekly.yml` + `backend/app/weekly.py` | Toda segunda às 8h varre as ~140 fontes e roda a IA (reavaliação + resumos), direto no Neon; às 14h, uma repescagem completa o que o Gemini não conseguiu (ele às vezes fica sobrecarregado) |
| Render | `render.yaml` + `Dockerfile` | Serve as telas e a API, com HTTPS e endereço `…onrender.com`. Cada push na `master` publica sozinho |

**O preço do grátis:** o Render "dorme" depois de 15 min sem acesso. Quem abrir o Radar depois disso espera
**~1 minuto** na primeira tela; depois fica normal.

**Acordado no horário útil:** o workflow `.github/workflows/keep-awake.yml` ("Radar acordado") visita
`https://<seu-app>.onrender.com/api/ping` com `curl` a cada 10 min, das 8h às 22h50 de Brasília. Dá ~465 h/mês,
abaixo das 750 h grátis do Render. Num fork, troque o endereço na variável `PING_URL` (Settings → Secrets and
variables → Actions → Variables). O `/api/ping` não consulta o banco, então o Neon continua dormindo quando ninguém
usa o Radar. O GitHub às vezes atrasa ou pula uma rodada; no pior caso alguém espera ~40 s na primeira tela.

Por que não o cron-job.org (testado em 08–10/12/2026): com o site dormindo, as visitas dele não acordavam o servidor
(erros "output too large" e limite de 30 s da conta grátis), enquanto um `curl` comum acorda em ~37 s.

**O botão "Varrer as fontes agora"** continua funcionando: a varredura roda no Render (medido em 07/12/2026: 74 s e
no máximo 166 MB dos 512 MB do plano grátis). A IA roda logo depois, em segundo plano (~10 min). Se o Render
dormir antes do fim, nada se perde: a próxima rodada continua de onde parou.

Limites dos planos grátis vêm de levantamentos de 2026; confira na página de cada serviço ao criar a conta.

## Passo a passo

**Você** cria as contas e cola as chaves nos painéis (o lugar certo para segredo: nunca no código nem no chat).
O Claude ajuda e confere.

### 1. Neon (banco)

1. Em <https://neon.tech>, **Sign up** com a conta do GitHub. Plano **Free** (não pede cartão).
2. **Create project**: nome `laias-radar`, Postgres **17**, região **AWS US East (N. Virginia)**.
3. No painel do projeto → **Connect**: **desligue "Connection pooling"** e copie o endereço
   (`postgresql://…neon.tech/neondb?sslmode=require`). Esse é o `DATABASE_URL`. Guarde no gerenciador de senhas.

### 2. Levar os dados do computador para o Neon (recomendado)

Assim o Radar começa com as fontes editadas na tela, os itens e os resumos. No PowerShell, com o banco local ligado:

```powershell
docker exec laias-radar-db-1 pg_dump -U laias --no-owner --no-privileges --clean --if-exists laias_radar -f /tmp/radar.sql
```

```powershell
$env:NEON_URL = Read-Host "Cole o endereço do Neon"
```

```powershell
docker exec -e NEON_URL=$env:NEON_URL laias-radar-db-1 sh -c 'psql "$NEON_URL" -v ON_ERROR_STOP=1 -q -f /tmp/radar.sql'
```

(O `Read-Host` evita que a senha do banco fique no histórico do PowerShell.)
Pulando este passo, o Radar cria as tabelas sozinho e começa vazio.

### 3. GitHub (rodada semanal)

No repositório → **Settings → Secrets and variables → Actions → New repository secret**:

| Nome | Valor |
|---|---|
| `DATABASE_URL` | o endereço do Neon |
| `GEMINI_API_KEY` | a chave do AI Studio |
| `NCBI_API_KEY` | opcional (PubMed) |

Teste: aba **Actions → Radar semanal → Run workflow**. Leva ~5–15 min; o log mostra "Varredura: …" e "IA: …".

### 4. Render (telas + API)

1. Em <https://render.com>, **Sign up** com o GitHub. Autorize o Render a ver o repositório `laias-radar`.
2. **New → Blueprint** → escolha o repositório. O Render lê o `render.yaml` e pede os valores:

| Variável | Valor |
|---|---|
| `DATABASE_URL` | o endereço do Neon |
| `GEMINI_API_KEY` | a chave do AI Studio |
| `PUBLIC_URL` e `CORS_ORIGINS` | `https://laias-radar.onrender.com` (confira o endereço que o Render mostrar; se for outro, corrija depois em **Environment**) |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | do cliente OAuth do Radar |
| `AUTH_ADMIN_EMAILS` | e-mail de quem gerencia as fontes |
| `AUTH_ALLOWED_EMAILS` / `AUTH_ALLOWED_DOMAINS` | demais membros |

`SESSION_SECRET` é gerado pelo próprio Render. O primeiro deploy leva alguns minutos.

### 5. Google (login)

No [Google Cloud Console](https://console.cloud.google.com/apis/credentials), no cliente OAuth do Radar, adicione o
**URI de redirecionamento autorizado** `https://laias-radar.onrender.com/api/auth/callback` (com o endereço real).
Se a tela de consentimento estiver em "Teste", os e-mails da diretoria precisam estar em *Usuários de teste*.

### 6. Conferir

Abra o endereço, entre com o Google, veja os destaques. No servidor, a API se recusa a subir com
`AUTH_DISABLED=true` ou sem `SESSION_SECRET`, e a documentação `/docs` fica desligada.

## Manutenção

- **Atualizar:** é só dar push na `master`; o Render publica sozinho. Migrações do banco rodam no startup.
- **Logs:** Render → serviço → **Logs**; rodada semanal → GitHub → **Actions**.
- **Backup:** uma vez por mês, baixe uma cópia do Neon para a pasta atual do seu computador (com Docker ligado):

  ```powershell
  $env:NEON_URL = Read-Host "Cole o endereço do Neon"
  ```

  ```powershell
  docker run --rm -e NEON_URL=$env:NEON_URL -v "${PWD}:/out" postgres:17-alpine sh -c 'pg_dump "$NEON_URL" --no-owner --no-privileges -f /out/radar-$(date +%F).sql'
  ```

- **Rodada semanal parou?** O GitHub desliga agendamentos de repositórios **públicos** sem atividade por 60 dias:
  em **Actions**, clique em "Enable workflow". Em repositório privado, o plano grátis dá 2.000 min/mês (a rodada
  usa ~15 por semana).

## Alternativa: VPS paga

Para um servidor sempre ligado (sem a espera de ~1 min), qualquer VPS Linux com Docker serve
(Hostinger, Hetzner, DigitalOcean…). Os arquivos já estão prontos:

- `compose.prod.yml`: PostgreSQL + Radar + Caddy (HTTPS automático), com `.env` contendo `DOMAIN`,
  `POSTGRES_PASSWORD`, `SESSION_SECRET` e as demais variáveis do `.env.example`;
- `deploy/backup.sh` (cron semanal, guarda 8 cópias) e `deploy/restore.sh`.

Resumo: apontar o domínio para o IP da VPS, liberar as portas 80/443, instalar o Docker, clonar o repositório,
criar o `.env` e rodar `docker compose -f compose.prod.yml up -d --build`. A rodada semanal pode continuar no
GitHub Actions (com o `DATABASE_URL` apontando para o banco da VPS) ou virar um cron chamando
`docker compose -f compose.prod.yml exec app python -m app.weekly`.
