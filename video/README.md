# Vídeo de demonstração do LAIAS Radar

O vídeo do README (`docs/video/laias-radar-demo.mp4`) sai daqui, em duas etapas:

1. **Gravação da tela** — `record.py` abre o Radar local num Chrome sem janela e segue um roteiro
   (abrir o radar, filtrar, abrir um item, gerar um rascunho, ver as fontes e a tela de visitante),
   com cursor e cliques visíveis. Precisa do Radar rodando em `localhost:5173` (membro) e `localhost:8001`
   (visitante, `AUTH_DISABLED=false`). Os quadros viram `public/walkthrough.mp4` com o ffmpeg.
2. **Montagem** — [Remotion](https://www.remotion.dev) (`src/RadarDemo.tsx`): título, uma legenda por cena,
   transições e encerramento.

```bash
npm install
npm run dev                                   # Remotion Studio, para ver e ajustar
npx remotion render RadarDemo out/laias-radar-demo.mp4 --codec=h264 --crf=20
```
