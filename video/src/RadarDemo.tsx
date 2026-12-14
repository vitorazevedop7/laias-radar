import { Video } from "@remotion/media";
import { fade } from "@remotion/transitions/fade";
import { linearTiming, TransitionSeries } from "@remotion/transitions";
import { loadFont as loadGrotesk } from "@remotion/google-fonts/HostGrotesk";
import { loadFont as loadMono } from "@remotion/google-fonts/JetBrainsMono";
import { AbsoluteFill, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";

const { fontFamily: grotesk } = loadGrotesk("normal", { weights: ["400", "500"], subsets: ["latin", "latin-ext"] });
const { fontFamily: mono } = loadMono("normal", { weights: ["400"], subsets: ["latin", "latin-ext"] });

const FPS = 30;
const FADE = 15; // 0,5 s entre as cenas
const BG = "#f5f8f6";
const INK = "#12312b";
const ACCENT = "#0f766e";
const MUTED = "#4f6660";

// Trechos da gravação (segundos em public/walkthrough.mp4) e a legenda de cada um.
const SHOTS = [
  { name: "Abertura", from: 0, to: 6.5, caption: "Toda semana, ~140 fontes de IA na saúde num lugar só" },
  { name: "Destaques", from: 6.5, to: 23.1, caption: "Os destaques da semana, por tipo e por tema" },
  { name: "Item", from: 23.1, to: 30.1, caption: "Nota da IA, o motivo e o resumo em português" },
  { name: "Rascunho", from: 30.1, to: 45.3, caption: "Um clique vira rascunho de post, que alguém da liga revisa" },
  { name: "Fontes", from: 45.3, to: 56.4, caption: "Administradores cuidam das fontes pela tela" },
  { name: "Visitante", from: 60.5, to: 65.2, caption: "Leitura aberta a todos; ações só para membros", top: true },
];
const INTRO = 3.5 * FPS;
const OUTRO = 5 * FPS;
const shotFrames = (s: (typeof SHOTS)[number]) => Math.round((s.to - s.from) * FPS);
export const DEMO_DURATION =
  INTRO + OUTRO + SHOTS.reduce((n, s) => n + shotFrames(s), 0) - FADE * (SHOTS.length + 1);

const Rise: React.FC<{ delay: number; children: React.ReactNode }> = ({ delay, children }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = spring({ frame: frame - delay, fps, config: { damping: 200 } });
  return <div style={{ opacity: p, transform: `translateY(${(1 - p) * 24}px)` }}>{children}</div>;
};

const Intro: React.FC = () => (
  <AbsoluteFill style={{ background: BG, color: INK, fontFamily: grotesk, justifyContent: "center", padding: "0 120px" }}>
    <Rise delay={0}>
      <p style={{ fontFamily: mono, color: ACCENT, fontSize: 30, margin: 0 }}>LAIAS · Liga Acadêmica de IA Aplicada à Saúde</p>
    </Rise>
    <Rise delay={6}>
      <h1 style={{ fontSize: 132, fontWeight: 500, letterSpacing: "-0.035em", lineHeight: 1, margin: "28px 0 0" }}>
        LAIAS <span style={{ color: ACCENT }}>Radar</span>
      </h1>
    </Rise>
    <Rise delay={12}>
      <p style={{ fontSize: 50, color: MUTED, margin: "32px 0 0", letterSpacing: "-0.02em" }}>
        O que aconteceu em IA na saúde, resumido toda semana.
      </p>
    </Rise>
  </AbsoluteFill>
);

const Outro: React.FC = () => (
  <AbsoluteFill style={{ background: BG, color: INK, fontFamily: grotesk, justifyContent: "center", padding: "0 120px" }}>
    <Rise delay={0}>
      <h2 style={{ fontSize: 88, fontWeight: 500, letterSpacing: "-0.03em", lineHeight: 1.05, margin: 0 }}>
        Varre, filtra, resume.
        <br />
        <span style={{ color: MUTED }}>Uma pessoa sempre revisa.</span>
      </h2>
    </Rise>
    <Rise delay={8}>
      <p style={{ fontFamily: mono, fontSize: 30, color: ACCENT, margin: "48px 0 0", lineHeight: 1.6 }}>
        FastAPI · PostgreSQL · React + TypeScript · Gemini
        <br />
        Docker · GitHub Actions · Render · Neon
      </p>
    </Rise>
    <Rise delay={14}>
      <p style={{ fontSize: 40, margin: "40px 0 0" }}>laias-radar.onrender.com</p>
    </Rise>
  </AbsoluteFill>
);

const Caption: React.FC<{ text: string; total: number; top?: boolean }> = ({ text, total, top }) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [FADE, FADE + 10, total - FADE - 8, total - FADE], [0, 1, 1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  return (
    <AbsoluteFill
      style={{ justifyContent: top ? "flex-start" : "flex-end", alignItems: "center", paddingTop: 110, paddingBottom: 56 }}
    >
      <div
        style={{
          opacity,
          fontFamily: grotesk,
          fontSize: 40,
          color: "#fff",
          background: "rgba(18, 49, 43, 0.9)",
          border: `1px solid rgba(15, 118, 110, 0.45)`,
          borderRadius: 999,
          padding: "18px 40px",
          letterSpacing: "-0.01em",
          boxShadow: "0 12px 40px rgba(18,49,43,.25)",
        }}
      >
        {text}
      </div>
    </AbsoluteFill>
  );
};

export const RadarDemo: React.FC = () => {
  return (
    <AbsoluteFill style={{ background: BG }}>
      <TransitionSeries name="Cenas">
        <TransitionSeries.Sequence name="Abertura (título)" durationInFrames={INTRO}>
          <Intro />
        </TransitionSeries.Sequence>
        {SHOTS.map((s) => (
          <TransitionSeries.Sequence key={s.name} name={s.name} durationInFrames={shotFrames(s)}>
            <Video name={`Tela: ${s.name}`} src={staticFile("walkthrough.mp4")} trimBefore={Math.round(s.from * FPS)} muted />
            <Caption text={s.caption} total={shotFrames(s)} top={"top" in s && s.top} />
          </TransitionSeries.Sequence>
        )).flatMap((seq, i) => [
          <TransitionSeries.Transition key={`t${i}`} presentation={fade()} timing={linearTiming({ durationInFrames: FADE })} />,
          seq,
        ])}
        <TransitionSeries.Transition presentation={fade()} timing={linearTiming({ durationInFrames: FADE })} />
        <TransitionSeries.Sequence name="Encerramento" durationInFrames={OUTRO}>
          <Outro />
        </TransitionSeries.Sequence>
      </TransitionSeries>
    </AbsoluteFill>
  );
};
