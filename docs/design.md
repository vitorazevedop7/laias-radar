# Design — LAIAS Radar v0.1

## Referências estudadas

Engenharia reversa com a skill `reverse-engineer-anything` (REA via CDP, mais um script de inspeção de estilos computados) em 03/12/2026.
Usamos só como inspiração: nada de código, texto, imagem ou efeito-assinatura foi copiado.

### alliahealth.co
- **Tipografia**: display serifado fino (PP Museum, peso 200–300, 64px no h1, tracking −0,72px) + grotesca (PP Neue Montreal) no texto, 20px/30px.
- **Cor**: tinta navy `#0F2537`, fundos em gradientes "aurora" (teal → lima → menta), CTA em pílula com gradiente teal→lima.
- **Estrutura**: navegação em **pílula flutuante** com vidro fosco; listas editoriais separadas por **réguas finas** (marca à esquerda, frase à direita); seções altas com muito respiro.
- **Movimento**: Lenis (rolagem suave), sem GSAP; o movimento vem dos fundos e das entradas.

### alternative-medicine-128.webflow.io (template Webflow)
- **Tipografia**: serifada humanista (Gentium Basic, 90px no h1) + Karla.
- **Cor**: creme quente `#FCF4E6`, verde-sálvia `#5FA573` (CTA), seções charcoal `#2F2F2F` para contraste, rodapé sálvia-acinzentado `#BDCDC1`.
- **Formas**: fotos com máscaras orgânicas (pétalas), links com seta em círculo contornado, botões em pílula.

## O que levamos para o Radar

| Da referência | No Radar |
|---|---|
| Nav em pílula com vidro (Allia) | Nav fixa em pílula, com status da API em mono |
| Réguas finas entre linhas (Allia) | Lista do radar em linhas editoriais com régua, rank e medidor |
| Fundo claro para leitura longa (Allia) | Página inteira em fundo claro; o radar em branco, separado por uma régua |
| Verde clínico (ambas) | **Claro clínico**: fundo `#F5F8F6`, tinta verde-petróleo `#12312B`, destaque teal `#0F766E` (14/12/2026; antes, floresta + lima neon, que lia como terminal/game). Todo par texto/fundo passa no WCAG AA (≥ 4,5:1) |
| Display + texto | **Host Grotesk** (display 500, tracking −4%) + **JetBrains Mono** (o lado "terminal") |

A tipografia (e a primeira paleta) foi sorteada por `taste-skill` (`start.mjs deal --page software`), registradas em `.taste-skill/history.json` (local).
A taste-skill é feita para sites de marketing; no Radar (ferramenta interna) aplicamos o sistema dela — tokens, uma família de botões, micro-interações de hover/press, entrada única do hero, nada de violeta, pausa em animação contínua, `prefers-reduced-motion` — mas não o gate completo de landing page.

## A animação do hero: "VitalSigns"

`frontend/src/VitalSigns.tsx` — terminal × saúde.

- ~2.400 pontos 3D rasterizados como **caracteres monoespaçados** (rampa ` .·:-=+*#%@`), com brilho por profundidade: um terminal que "enxerga" em 3D.
- A nuvem alterna a cada 7,5 s entre uma **dupla hélice de DNA** (os dados) e um **coração** (a clínica), com um redemoinho na transição.
- Embaixo, um **ECG** varre a tela como num monitor (cursor, rastro que esmaece, lacuna à frente). Cada pico R acende a nuvem; no coração, o pico também faz o órgão "bater" (lub-dub).
- O ponteiro inclina a cena. Ao lado, um terminal digita os comandos do Radar com **dados reais da API** (itens da semana, nota do topo).
- Desempenho: Canvas 2D, caracteres agrupados por cor (4 trocas de `fillStyle` por quadro), DPR ≤ 2, pausa fora da tela e com a aba oculta.
- Acessibilidade: botão de pausa (44px), `aria-hidden` no canvas, quadro estático com `prefers-reduced-motion`.
