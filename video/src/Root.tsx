import { Composition } from "remotion";
import { RadarDemo, DEMO_DURATION } from "./RadarDemo";

// Vídeo de demonstração do LAIAS Radar (README do projeto).
// A gravação da tela (public/walkthrough.mp4) é feita pelo roteiro em video/record.py.
export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="RadarDemo"
      component={RadarDemo}
      durationInFrames={DEMO_DURATION}
      fps={30}
      width={1440}
      height={900}
    />
  );
};
