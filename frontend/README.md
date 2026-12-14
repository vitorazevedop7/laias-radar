# LAIAS Radar — frontend

Tela do Radar em React 19 + TypeScript + Vite, sem framework de UI: CSS próprio, layout responsivo do celular ao
desktop e animações que respeitam `prefers-reduced-motion`. Em produção, o build é servido pelo próprio FastAPI
(uma imagem só); em desenvolvimento, o Vite faz proxy de `/api` para a API em `:8000`.

## Como rodar

```powershell
npm install
npm run dev      # http://localhost:5173 (precisa da API rodando: ver ../backend/README.md)
npm run lint     # oxlint
npm run build    # type-check (tsc) + build de produção em dist/
```

## Estrutura

| Arquivo | Papel |
|---|---|
| `src/App.tsx` | página: hero, destaques da semana com abas por tipo, filtro por tema e busca, item aberto e rascunhos |
| `src/api.ts` | tipos e chamadas à API (mesmos contratos dos `schemas.py` do backend) |
| `src/Auth.tsx` | sessão: visitante lê; membro varre e gera rascunhos; admin gerencia fontes |
| `src/SourcesSection.tsx` | fontes agrupadas por tipo; admin adiciona, testa, liga/desliga, muda o peso e remove |
| `src/ScanStatus.tsx`, `src/AiStatus.tsx` | confirmação da varredura e progresso da IA enquanto ela trabalha |
| `src/VitalSigns.tsx`, `src/Terminal.tsx` | animação do hero (terminal × sinais vitais) |
| `src/smoothScroll.ts` | rolagem suave com Lenis |
| `src/labels.ts` | rótulos em português dos tipos, temas e status |
