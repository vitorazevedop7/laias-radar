# Radar no servidor — VM grátis da Oracle Cloud

Decisão de 07/12/2026: o MVP roda numa **VM "Always Free" da Oracle Cloud**, com Docker. Se a VM grátis sumir ou
não der conta, os mesmos arquivos funcionam numa VPS paga (Hetzner, DigitalOcean…) sem mudar código.

## Como fica no servidor

```
internet ──https──▶ Caddy (portas 80/443, certificado automático)
                      └──▶ app: FastAPI servindo a API (/api) e as telas
                             └──▶ db: PostgreSQL (só na rede interna)
```

- `Dockerfile` (na raiz): monta as telas e a API numa imagem só. Funciona em ARM (Ampere) e Intel/AMD.
- `compose.prod.yml`: banco + Radar + Caddy, todos reiniciando sozinhos.
- `deploy/Caddyfile`: HTTPS e cabeçalhos de segurança.
- `deploy/backup.sh` e `deploy/restore.sh`: backup semanal do banco e restauração.
- No servidor (`PUBLIC_URL` com https) a API **se recusa a subir** se `AUTH_DISABLED=true` ou se faltar
  `SESSION_SECRET`, e a documentação `/docs` fica desligada.

Os passos com tela da Oracle e do Google podem mudar de nome; os números da Oracle abaixo foram conferidos só em
fontes de terceiros — confira na página do *Free Tier* ao criar a conta.

## Passo a passo

Quem faz o quê: **você** cria as contas, digita cartão/senhas e cola as chaves no `.env` do servidor.
O Claude ajuda com os comandos e confere o resultado.

### 1. Conta na Oracle Cloud

1. Em <https://www.oracle.com/cloud/free/>, crie a conta *Free Tier*. Pedem cartão só para verificar
   identidade (pode aparecer uma cobrança temporária de verificação, estornada).
2. **Região inicial (home region)**: escolha **Brazil East (São Paulo)**. Ela não muda depois, e as VMs grátis
   só existem nela.
3. Não clique em "Upgrade to Pay As You Go" por enquanto (veja "Riscos" no fim).

### 2. Criar a VM

Menu ☰ → **Compute → Instances → Create instance**.

| Campo | Valor |
|---|---|
| Name | `laias-radar` |
| Image | **Canonical Ubuntu 24.04** |
| Shape | **Ampere → VM.Standard.A1.Flex**, 2 OCPU e 12 GB de memória (o grátis vai até 4 OCPU / 24 GB no total) |
| Networking | deixe criar a VCN nova, com **IP público** |
| Add SSH keys | **Generate a key pair for me** → baixe a **chave privada** (`.key`) e guarde bem (não vai para o git nem para o chat) |

Se aparecer **"Out of capacity"**: tente outro *Availability Domain*, tente de novo mais tarde (é comum), ou use
o shape `VM.Standard.E2.1.Micro` (1 GB; dá, mas o primeiro build fica lento — veja "Pouca memória" abaixo).

Anote o **IP público** da VM.

### 3. Abrir as portas 80 e 443

Na página da VM → **Subnet** (link) → **Security Lists** → *Default Security List* → **Add Ingress Rules**:

- Source CIDR `0.0.0.0/0`, protocolo TCP, *Destination port* `80`
- mais uma regra igual com a porta `443`

(A porta 22, do SSH, já vem aberta.)

### 4. Domínio

O login com Google exige HTTPS, e o HTTPS exige um nome. Opções:

- **subdomínio da liga** (ex.: `radar.laias.org.br`), se a liga já tem domínio — peça a quem cuida do DNS;
- **domínio próprio** (~R$ 40/ano no registro.br);
- **grátis**: um nome no [DuckDNS](https://www.duckdns.org/) (ex.: `laias-radar.duckdns.org`).

Em qualquer caso, crie um registro **A** apontando o nome para o IP público da VM.

### 5. Entrar na VM (do Windows, sem instalar nada)

No PowerShell, na pasta onde está a chave:

```powershell
icacls .\ssh-key.key /inheritance:r /grant:r "$($env:USERNAME):R"
```

```powershell
ssh -i .\ssh-key.key ubuntu@IP_DA_VM
```

Os comandos dos próximos passos rodam **dentro da VM** (no terminal que o `ssh` abriu).

### 6. Preparar a VM

```bash
sudo apt update && sudo apt -y upgrade
curl -fsSL https://get.docker.com | sudo sh        # instalador oficial do Docker
sudo usermod -aG docker ubuntu
# A imagem Ubuntu da Oracle bloqueia portas no firewall da própria VM: libera 80 e 443
sudo iptables -I INPUT 6 -p tcp -m state --state NEW --dport 80 -j ACCEPT
sudo iptables -I INPUT 6 -p tcp -m state --state NEW --dport 443 -j ACCEPT
sudo netfilter-persistent save
exit
```

Entre de novo com o `ssh` (para o grupo `docker` valer).

### 7. Baixar o código (repositório privado)

Crie uma chave **só de leitura** para a VM baixar o código:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/radar_deploy -N "" -C "vm-oracle-radar"
cat ~/.ssh/radar_deploy.pub
printf 'Host github.com\n  IdentityFile ~/.ssh/radar_deploy\n' >> ~/.ssh/config
```

No GitHub: repositório → **Settings → Deploy keys → Add deploy key**, cole a linha `ssh-ed25519 …`,
**deixe "Allow write access" desmarcado**. Depois:

```bash
git clone git@github.com:vitorazevedop7/laias-radar.git
cd laias-radar
```

### 8. O `.env` do servidor

```bash
openssl rand -base64 32    # rode 2x: uma para SESSION_SECRET, outra para POSTGRES_PASSWORD
nano .env
```

Conteúdo (troque os valores; salve com Ctrl+O, Enter, Ctrl+X):

```
DOMAIN=radar.seu-dominio.org
POSTGRES_PASSWORD=...gerado acima...
SESSION_SECRET=...gerado acima...
AI_PROVIDER=gemini
GEMINI_API_KEY=...chave do AI Studio...
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
AUTH_ADMIN_EMAILS=diretor@...
AUTH_ALLOWED_EMAILS=
AUTH_ALLOWED_DOMAINS=
AUTH_DISABLED=false
```

`PUBLIC_URL`, `CORS_ORIGINS` e `DATABASE_URL` são montados pelo `compose.prod.yml` a partir do `DOMAIN` e da senha.
Depois: `chmod 600 .env` (só o seu usuário lê).

### 9. Google (login)

No [Google Cloud Console](https://console.cloud.google.com/apis/credentials), no mesmo cliente OAuth do Radar,
adicione o **URI de redirecionamento autorizado**: `https://SEU-DOMINIO/api/auth/callback`.
Se a tela de consentimento estiver em "Teste", os e-mails da diretoria precisam estar em *Usuários de teste*.

### 10. Subir

```bash
docker compose -f compose.prod.yml up -d --build
docker compose -f compose.prod.yml ps        # app "healthy", caddy e db "Up"
```

O primeiro build leva alguns minutos. Abra `https://SEU-DOMINIO`: o Caddy pega o certificado sozinho no primeiro
acesso (se falhar, quase sempre é o DNS ainda não apontando para o IP ou as portas 80/443 fechadas).
Logs: `docker compose -f compose.prod.yml logs -f app`.

### 11. Levar os dados do computador para o servidor (opcional)

Para não começar do zero (fontes editadas na tela, itens e resumos). No **Windows**, com o banco local ligado:

```powershell
docker exec laias-radar-db-1 sh -c "pg_dump -U laias --clean --if-exists laias_radar | gzip > /tmp/radar-local.sql.gz"
```

```powershell
docker cp laias-radar-db-1:/tmp/radar-local.sql.gz .
```

```powershell
scp -i .\ssh-key.key .\radar-local.sql.gz ubuntu@IP_DA_VM:~/laias-radar/backups/
```

Na VM: `deploy/restore.sh backups/radar-local.sql.gz` (pede para digitar SIM).

### 12. Backup semanal

Na VM, `crontab -e` e acrescente:

```
0 4 * * 1 /home/ubuntu/laias-radar/deploy/backup.sh >> /home/ubuntu/laias-radar/backups/backup.log 2>&1
```

Toda segunda às 4h (horário do servidor, UTC) o banco vai para `backups/`, guardando os 8 últimos.
**Esses backups ficam na própria VM**: se a conta grátis for encerrada, eles somem junto. Uma vez por mês, baixe o
mais recente para o seu computador:

```powershell
scp -i .\ssh-key.key "ubuntu@IP_DA_VM:~/laias-radar/backups/radar-*.sql.gz" .
```

## Atualizar o Radar depois de um commit

```bash
cd ~/laias-radar && git pull && docker compose -f compose.prod.yml up -d --build
```

As migrações do banco rodam sozinhas quando a API sobe.

## Pouca memória (shape Micro, 1 GB)

Antes do primeiro build, crie 2 GB de swap:

```bash
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

## Riscos da VM grátis

- **A Oracle pode recuperar VMs grátis "ociosas"** (uso de CPU muito baixo por dias seguidos). O Radar fica
  parado a maior parte da semana, então o risco existe. Proteção: o backup semanal + a cópia mensal no seu
  computador; com eles, recriar a VM (ou ir para uma VPS paga) é refazer os passos 2–10 e restaurar.
- **Fazer "Upgrade to Pay As You Go"** tira esse risco de recuperação e mantém os recursos *Always Free* sem
  custo, mas aí qualquer recurso pago criado por engano passa a ser cobrado no cartão. Decisão da liga; se fizer,
  crie um **orçamento com alerta** (Billing → Budgets) de R$ 1.
- Sem SLA: se a VM cair, o Radar fica fora até alguém olhar.
