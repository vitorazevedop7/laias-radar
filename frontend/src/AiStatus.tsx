import { useCallback, useEffect, useRef, useState } from "react";
import { api, type AiStatus } from "./api";

const POLL_MS = 5000;
const MAX_POLL_MS = 25 * 60_000; // segurança: nunca pergunta para sempre

/**
 * Acompanha a etapa de IA que roda depois da varredura (reavaliar o topo e escrever os resumos).
 * Enquanto ela trabalha, pergunta o andamento a cada 5 s; quando termina, chama onDone (recarregar a lista).
 * As perguntas também mantêm o servidor grátis acordado enquanto alguém está com o Radar aberto.
 */
export function useAiStatus(scans: number, onDone: () => Promise<void> | void) {
  const [status, setStatus] = useState<AiStatus | null>(null);
  const [justFinished, setJustFinished] = useState(false);
  const wasRunning = useRef(false);
  const onDoneRef = useRef(onDone);
  onDoneRef.current = onDone;

  const check = useCallback(async () => {
    try {
      const s = await api.aiStatus();
      setStatus(s);
      if (s.running) setJustFinished(false);
      if (wasRunning.current && !s.running) {
        setJustFinished(true);
        await onDoneRef.current();
      }
      wasRunning.current = s.running;
      return s.running;
    } catch {
      return false; // falha de rede: não insiste; a próxima varredura pergunta de novo
    }
  }, []);

  useEffect(() => {
    let stop = false;
    let timer = 0;
    const started = Date.now();
    const loop = async () => {
      const running = await check();
      if (!stop && running && Date.now() - started < MAX_POLL_MS) timer = window.setTimeout(loop, POLL_MS);
    };
    loop();
    return () => {
      stop = true;
      window.clearTimeout(timer);
    };
  }, [scans, check]); // na abertura da página e depois de cada varredura

  return { status, justFinished, dismiss: () => setJustFinished(false) };
}

const PHASE: Record<string, string> = {
  "na fila": "começando",
  revisando: "reavaliando os destaques (tira o que está fora do tema e dá a nota)",
  resumindo: "escrevendo os resumos em português",
};

/** Linha de aviso: IA trabalhando (com progresso), recém-terminada ou o quanto da semana já tem resumo. */
export function AiLine({ status, justFinished }: { status: AiStatus | null; justFinished: boolean }) {
  if (!status?.enabled) return null;
  const { summarized, eligible } = status;
  const pct = eligible ? Math.round((summarized / eligible) * 100) : 0;

  if (status.running) {
    return (
      <div className="ai-line running" role="status" aria-live="polite">
        <p>
          <span className="scan-dot" aria-hidden="true" />
          IA trabalhando: {PHASE[status.phase] ?? "processando"} · {summarized} de {eligible} resumos prontos. A lista se
          atualiza sozinha quando terminar (costuma levar uns 10 min).
        </p>
        <div className="ai-bar" aria-hidden="true">
          <span style={{ width: `${pct}%` }} />
        </div>
      </div>
    );
  }
  if (justFinished) {
    return status.last_ok === false || summarized < eligible ? (
      <p className="ai-line" role="status">
        A IA parou com {summarized} de {eligible} resumos prontos (o Gemini grátis às vezes fica sobrecarregado). Os que
        faltam ficam com o resumo automático e são completados na próxima rodada. A lista foi atualizada.
      </p>
    ) : (
      <p className="ai-line" role="status">
        <span className="scan-check" aria-hidden="true">✓</span> IA terminou: {summarized} de {eligible} destaques com
        resumo e nota da IA. A lista foi atualizada.
      </p>
    );
  }
  if (!eligible) return null;
  return (
    <p className="ai-line quiet">
      Resumos da IA nesta semana: {summarized} de {eligible} destaques
      {summarized < eligible ? " · os que faltam são completados na próxima rodada (segunda, 8h e 14h)" : " ✓"}
    </p>
  );
}
