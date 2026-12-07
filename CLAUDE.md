# LAIAS Radar — guia para o Claude

- Produto e decisões: `README.md`; design e referências: `docs/design.md`.
- Textos para o usuário em **português do Brasil**; identificadores de código em inglês.
- Segredos só no `.env` (ignorado pelo git). Nunca escreva chave real em código, testes ou docs.
- Conteúdo gerado (resumos, rascunhos de post) é sempre rascunho: uma pessoa revisa antes de publicar. Não crie fluxos que publiquem sozinhos.
- Backend: `cd backend && uv run pytest -q` antes de commitar. Frontend: `cd frontend && npm run build` (faz o type-check).
- Novo coletor → implementar o protocolo em `backend/app/collectors/base.py`. Novo provedor de IA → `backend/app/ai/` + seleção por `AI_PROVIDER`.
- Skills do projeto em `.claude/skills/` (seleção do ECC, MIT: FastAPI, Postgres, testes, React, segurança…). Ficam só locais (`.gitignore`): não voltam para o git.
