import Lenis from "lenis";
import "lenis/dist/lenis.css";

/**
 * Rolagem suave (smooth scroll) com o Lenis: a roda do mouse desliza e desacelera em vez de pular em degraus.
 * - Toque no celular continua nativo (o Lenis só suaviza roda e trackpad).
 * - Quem pede "reduzir movimento" no sistema recebe a rolagem normal, 1:1.
 * - Gavetas e listas com rolagem própria continuam rolando normalmente.
 * - Enquanto uma gaveta está aberta (body.locked), a página de trás não rola.
 */

export function startSmoothScroll(): Lenis {
  const lenis = new Lenis({
    lerp: 0.085, // menor = mais "macio"; 0.1 é o padrão do Lenis
    wheelMultiplier: 0.9, // um pouco menos de distância por giro da roda
    autoRaf: true,
    anchors: true, // links "#radar", "#fontes"… respeitam o scroll-padding-top do CSS (altura do menu)
    stopInertiaOnNavigate: true,
    allowNestedScroll: true,
    respectReducedMotion: true,
  });

  // Gaveta aberta trava o body (classe "locked"): pausa o Lenis junto, e retoma ao fechar.
  const sync = () => (document.body.classList.contains("locked") ? lenis.stop() : lenis.start());
  new MutationObserver(sync).observe(document.body, { attributes: true, attributeFilter: ["class"] });

  return lenis;
}
