import { useEffect, useRef, useState } from "react";

/**
 * VitalSigns — a cena do hero.
 *
 * Uma nuvem de ~2.400 pontos 3D é rasterizada como caracteres monoespaçados
 * (um "terminal" que enxerga em profundidade). A nuvem alterna entre uma dupla
 * hélice de DNA (os dados) e um coração que bate (a clínica). Embaixo, um
 * traçado de ECG varre a tela como num monitor; cada pico R acende a nuvem.
 * O ponteiro inclina a cena. Com prefers-reduced-motion, um único quadro parado.
 */

const RAMP = " .·:-=+*#%@";
const N = 2400;
const TAU = Math.PI * 2;
const BPM = 68;
const MORPH_EVERY = 7.5; // s em cada forma
const MORPH_DUR = 2.2; // s de transição

type Vec = Float32Array; // x,y,z intercalados

function buildHelix(): Vec {
  const p = new Float32Array(N * 3);
  const turns = 2.1;
  const R = 0.52;
  const H = 2.3;
  const rungs = 26;
  for (let i = 0; i < N; i++) {
    let x: number, y: number, z: number;
    if (i < N * 0.62) {
      // fitas
      const strand = i % 2;
      const t = Math.random();
      const a = t * TAU * turns + strand * Math.PI;
      const r = R + (Math.random() - 0.5) * 0.05;
      x = Math.cos(a) * r;
      z = Math.sin(a) * r;
      y = (t - 0.5) * H;
    } else {
      // pares de base
      const k = Math.floor(Math.random() * rungs);
      const t = (k + 0.5) / rungs;
      const a = t * TAU * turns;
      const u = Math.random() * 2 - 1;
      x = Math.cos(a) * R * u;
      z = Math.sin(a) * R * u;
      y = (t - 0.5) * H + (Math.random() - 0.5) * 0.02;
    }
    p[i * 3] = x;
    p[i * 3 + 1] = y;
    p[i * 3 + 2] = z;
  }
  return p;
}

function buildHeart(): Vec {
  const p = new Float32Array(N * 3);
  for (let i = 0; i < N; i++) {
    const t = Math.random() * TAU;
    // concentra pontos perto do plano médio: o contorno fica nítido, o centro não satura
    const u = Math.random() * 2 - 1;
    const zz = Math.sign(u) * Math.pow(Math.abs(u), 1.9);
    const shell = Math.pow(Math.max(0, 1 - zz * zz), 0.5);
    const hx = (16 * Math.pow(Math.sin(t), 3)) / 17;
    const hy = (13 * Math.cos(t) - 5 * Math.cos(2 * t) - 2 * Math.cos(3 * t) - Math.cos(4 * t)) / 17;
    const s = 0.98 + Math.random() * 0.04;
    p[i * 3] = hx * shell * s * 1.05;
    p[i * 3 + 1] = hy * shell * s * 1.05 + 0.12;
    p[i * 3 + 2] = zz * 0.42;
  }
  return p;
}

/** ECG sintético de um batimento, x em [0,1). */
function ecg(x: number): number {
  const g = (c: number, w: number, a: number) => a * Math.exp(-((x - c) ** 2) / (2 * w * w));
  return g(0.16, 0.025, 0.13) + g(0.34, 0.008, -0.14) + g(0.37, 0.009, 1) + g(0.4, 0.01, -0.28) + g(0.62, 0.045, 0.27);
}

/** Pulso (0..1) que acompanha o pico R e o "dub" logo depois. */
function pulse(beatPhase: number): number {
  const lub = Math.exp(-((beatPhase - 0.37) ** 2) / 0.0016);
  const dub = 0.55 * Math.exp(-((beatPhase - 0.55) ** 2) / 0.0022);
  return Math.min(1, lub + dub);
}

const ease = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

export interface VitalSignsHandle {
  shape: "dna" | "coração";
}

export function VitalSigns({ onShape }: { onShape?: (s: "dna" | "coração") => void }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [paused, setPaused] = useState(false);
  const pausedRef = useRef(false);
  pausedRef.current = paused;

  useEffect(() => {
    const canvas = canvasRef.current!;
    const ctx = canvas.getContext("2d", { alpha: true })!;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const helix = buildHelix();
    const heart = buildHeart();
    const cur = new Float32Array(N * 3);

    let cols = 0,
      rows = 0,
      cw = 8,
      ch = 14,
      dpr = 1,
      lum = new Float32Array(0),
      ecgRows = new Int16Array(0);
    const fontPx = () => (canvas.clientWidth < 640 ? 10 : 12);
    let font = "";

    const resize = () => {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      const w = canvas.clientWidth,
        h = canvas.clientHeight;
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      font = `500 ${fontPx()}px "JetBrains Mono", ui-monospace, monospace`;
      ctx.font = font;
      cw = ctx.measureText("M").width;
      ch = fontPx() * 1.18;
      cols = Math.max(1, Math.floor(w / cw));
      rows = Math.max(1, Math.floor(h / ch));
      lum = new Float32Array(cols * rows);
      ecgRows = new Int16Array(cols).fill(-1);
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);

    // ponteiro → inclinação suave
    let tx = 0,
      ty = 0,
      mx = 0,
      my = 0;
    const onMove = (e: PointerEvent) => {
      const r = canvas.getBoundingClientRect();
      tx = ((e.clientX - r.left) / r.width - 0.5) * 2;
      ty = ((e.clientY - r.top) / r.height - 0.5) * 2;
    };
    window.addEventListener("pointermove", onMove, { passive: true });

    // só anima quando visível
    let visible = true;
    const io = new IntersectionObserver(([e]) => (visible = e.isIntersecting), { threshold: 0 });
    io.observe(canvas);

    const buckets: number[][] = [[], [], [], []];
    const colors = ["rgba(198,241,157,0.28)", "rgba(198,241,157,0.55)", "rgba(198,241,157,0.9)", "#f4ffe9"];
    let lastShape: "dna" | "coração" | null = null;
    let sweep = 0; // coluna do cursor do ECG

    let t = reduce ? 3.2 : 0;
    let last = performance.now();
    let raf = 0;

    const frame = (now: number) => {
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      if (!pausedRef.current && visible && !document.hidden) t += dt;

      const w = canvas.clientWidth,
        h = canvas.clientHeight;

      // forma atual + transição
      const cycle = t % (MORPH_EVERY * 2);
      const inHeart = cycle >= MORPH_EVERY;
      const into = inHeart ? cycle - MORPH_EVERY : cycle;
      let m = into < MORPH_DUR ? ease(into / MORPH_DUR) : 1; // 0 = forma anterior, 1 = alvo
      if (t < MORPH_EVERY && t < MORPH_DUR) m = 1; // primeiro ciclo já começa no DNA
      const from = inHeart ? helix : heart;
      const to = inHeart ? heart : helix;
      const heartW = inHeart ? m : 1 - m; // peso do coração (0..1)
      const shapeNow = heartW > 0.5 ? "coração" : "dna";
      if (shapeNow !== lastShape) {
        lastShape = shapeNow;
        onShape?.(shapeNow);
      }

      const beat = (t * BPM) / 60;
      const bp = beat % 1;
      const pl = pulse(bp);

      // pontos interpolados com um leve redemoinho durante a troca
      const swirl = Math.sin(m * Math.PI) * 0.9;
      for (let i = 0; i < N; i++) {
        const k = i * 3;
        let x = from[k] + (to[k] - from[k]) * m;
        let y = from[k + 1] + (to[k + 1] - from[k + 1]) * m;
        let z = from[k + 2] + (to[k + 2] - from[k + 2]) * m;
        if (swirl > 0.001) {
          const a = swirl * (0.6 + 0.4 * Math.sin(i * 12.9898));
          const c = Math.cos(a),
            s = Math.sin(a);
          const nx = x * c - z * s;
          z = x * s + z * c;
          x = nx;
          y += Math.sin(i * 78.233 + t * 3) * 0.04 * swirl;
        }
        const beatScale = 1 + 0.075 * pl * heartW;
        cur[k] = x * beatScale;
        cur[k + 1] = y * beatScale;
        cur[k + 2] = z * beatScale;
      }

      // rotação: o DNA gira inteiro, o coração só oscila para continuar legível
      mx += (tx - mx) * 0.05;
      my += (ty - my) * 0.05;
      const spin = t * 0.55;
      const sway = Math.sin(t * 0.6) * 0.55;
      const yaw = spin * (1 - heartW) + sway * heartW + mx * 0.5;
      const pitch = -0.18 + my * 0.25;
      const cy = Math.cos(yaw),
        sy = Math.sin(yaw),
        cp = Math.cos(pitch),
        sp = Math.sin(pitch);

      lum.fill(0);
      const ecgBand = Math.max(5, Math.round(rows * 0.16));
      const sceneRows = rows - ecgBand;
      const scale = Math.min(cols * cw * 0.42, sceneRows * ch * 0.4);
      const ox = w * 0.5,
        oy = sceneRows * ch * 0.46;
      const gain = (0.9 + 0.45 * heartW) * (1 + pl * (0.3 + 0.4 * heartW));

      for (let i = 0; i < N; i++) {
        const k = i * 3;
        const x0 = cur[k],
          y0 = cur[k + 1],
          z0 = cur[k + 2];
        const x1 = x0 * cy + z0 * sy;
        const z1 = -x0 * sy + z0 * cy;
        const y2 = y0 * cp - z1 * sp;
        const z2 = y0 * sp + z1 * cp;
        const f = 2.8 / (2.8 + z2);
        const px = ox + x1 * scale * f;
        const py = oy - y2 * scale * f;
        const c = Math.floor(px / cw),
          r = Math.floor(py / ch);
        if (c < 0 || c >= cols || r < 0 || r >= sceneRows) continue;
        lum[r * cols + c] += (0.55 + 0.45 * (1 - (z2 + 1) / 2)) * 0.34 * gain;
      }

      ctx.clearRect(0, 0, w, h);
      ctx.font = font;
      ctx.textBaseline = "top";
      for (const b of buckets) b.length = 0;
      for (let idx = 0; idx < lum.length; idx++) {
        const L = lum[idx];
        if (L < 0.12) continue;
        buckets[L < 0.45 ? 0 : L < 0.9 ? 1 : L < 1.5 ? 2 : 3].push(idx);
      }
      for (let b = 0; b < 4; b++) {
        ctx.fillStyle = colors[b];
        for (const idx of buckets[b]) {
          const L = lum[idx];
          const ci = Math.min(RAMP.length - 1, 1 + Math.floor(L * 3.2));
          ctx.fillText(RAMP[ci], (idx % cols) * cw, Math.floor(idx / cols) * ch);
        }
      }

      // ECG: o cursor varre a faixa de baixo; atrás dele fica o traçado
      const baseRow = rows - Math.ceil(ecgBand * 0.35);
      const amp = ecgBand * 0.75;
      const beatsAcross = Math.max(2.2, cols / 46);
      const head = Math.floor(((t * BPM) / 60 / beatsAcross) * cols) % cols;
      if (reduce) {
        for (let c = 0; c < cols; c++) ecgRows[c] = baseRow - Math.round(ecg(((c / cols) * beatsAcross) % 1) * amp);
      } else {
        // preenche as colunas entre o último cursor e o atual
        let c = sweep;
        let guard = 0;
        while (c !== head && guard++ < cols) {
          c = (c + 1) % cols;
          const beatAt = ((t * BPM) / 60) - ((head - c + cols) % cols) / cols * beatsAcross;
          ecgRows[c] = baseRow - Math.round(ecg(((beatAt % 1) + 1) % 1) * amp);
        }
        sweep = head;
      }
      const gap = 6;
      for (let c = 0; c < cols; c++) {
        const ahead = (c - head + cols) % cols;
        if (!reduce && ahead > 0 && ahead <= gap) continue;
        const r = ecgRows[c];
        if (r < 0) continue;
        const prev = ecgRows[(c - 1 + cols) % cols];
        const age = reduce ? 0.3 : ((head - c + cols) % cols) / cols;
        ctx.fillStyle = age < 0.04 ? "#f4ffe9" : `rgba(198,241,157,${(0.95 - age * 0.75).toFixed(3)})`;
        if (prev >= 0 && Math.abs(prev - r) > 1) {
          const [a, bb] = prev < r ? [prev, r] : [r, prev];
          for (let rr = a + 1; rr < bb; rr++) ctx.fillText("│", c * cw, rr * ch);
        }
        ctx.fillText(r < baseRow - 1 ? "╵" : r > baseRow ? "╷" : "─", c * cw, r * ch);
      }
      if (!reduce) {
        ctx.fillStyle = "#f4ffe9";
        const hr = ecgRows[head];
        if (hr >= 0) ctx.fillText("█", head * cw, hr * ch);
      }

      if (!reduce) raf = requestAnimationFrame(frame);
    };

    raf = requestAnimationFrame(frame);
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      io.disconnect();
      window.removeEventListener("pointermove", onMove);
    };
  }, [onShape]);

  return (
    <div className="vitals">
      <canvas ref={canvasRef} className="vitals-canvas" aria-hidden="true" />
      <button
        type="button"
        className="vitals-pause"
        onClick={() => setPaused((p) => !p)}
        aria-pressed={paused}
        aria-label={paused ? "Retomar animação" : "Pausar animação"}
      >
        {paused ? "▶" : "❚❚"}
      </button>
    </div>
  );
}
