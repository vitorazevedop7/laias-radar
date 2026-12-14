# Login com Google

Como configurar o login (OpenID Connect + PKCE) para rodar o Radar com contas reais. Sem isso, o modo local
(`AUTH_DISABLED=true`) entra direto como admin.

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
