import { useCallback, useEffect, useState } from "react";
import { api, type CollectSummary } from "./api";

/** Estado da varredura das fontes, para a tela sempre dizer se ela rodou, quando e com que resultado. */
export type Scan =
  | { state: "idle" }
  | { state: "running"; startedAt: number }
  | { state: "ok"; startedAt: number; finishedAt: number; summary: Pick<CollectSummary, "found" | "new" | "sources_ok" | "sources_error"> }
  | { state: "error"; startedAt: number; finishedAt: number; message: string };

type Finished = Extract<Scan, { state: "ok" | "error" }>;

const STORAGE_KEY = "laias.lastScan";

function readLast(): Finished | null {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    const v = raw ? (JSON.parse(raw) as Finished) : null;
    return v && (v.state === "ok" || v.state === "error") ? v : null;
  } catch {
    return null;
  }
}

const n = (x: number) => x.toLocaleString("pt-BR");

export function formatDuration(ms: number): string {
  const s = Math.max(0, Math.round(ms / 1000));
  return s < 60 ? `${s} s` : `${Math.floor(s / 60)} min ${String(s % 60).padStart(2, "0")} s`;
}

function formatWhen(ts: number): string {
  const d = new Date(ts);
  const today = new Date();
  const yesterday = new Date(today.getTime() - 86_400_000);
  const hour = d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  if (d.toDateString() === today.toDateString()) return `hoje às ${hour}`;
  if (d.toDateString() === yesterday.toDateString()) return `ontem às ${hour}`;
  return `${d.toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" })} às ${hour}`;
}

/** Controla a varredura: chama a API, mede o tempo, guarda o último resultado e mostra a aba como "varrendo". */
export function useScan(onDone: () => Promise<void> | void) {
  const [scan, setScan] = useState<Scan>({ state: "idle" });
  const [last, setLast] = useState<Finished | null>(readLast);
  const [panelOpen, setPanelOpen] = useState(false);

  const finish = useCallback((result: Finished) => {
    setScan(result);
    setLast(result);
    setPanelOpen(true);
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(result));
    } catch {
      /* armazenamento indisponível: só não lembra depois de recarregar */
    }
  }, []);

  const run = useCallback(async () => {
    const startedAt = Date.now();
    setScan({ state: "running", startedAt });
    setPanelOpen(false);
    try {
      const s = await api.collect();
      const summary = { found: s.found, new: s.new, sources_ok: s.sources_ok, sources_error: s.sources_error };
      finish({ state: "ok", startedAt, finishedAt: Date.now(), summary });
      await onDone();
    } catch (e) {
      finish({ state: "error", startedAt, finishedAt: Date.now(), message: (e as Error).message });
    }
  }, [finish, onDone]);

  // Na aba do navegador, deixa claro que a varredura ainda está rodando (útil com a aba em segundo plano).
  useEffect(() => {
    if (scan.state !== "running") return;
    const original = document.title;
    document.title = `Varrendo… · ${original}`;
    return () => {
      document.title = original;
    };
  }, [scan.state]);

  return { scan, last, run, running: scan.state === "running", panelOpen, closePanel: () => setPanelOpen(false) };
}

function useElapsed(startedAt: number | null) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    if (startedAt === null) return;
    setNow(Date.now());
    const t = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(t);
  }, [startedAt]);
  return startedAt === null ? 0 : now - startedAt;
}

/** Linha embaixo do botão: "varrendo há 37 s" ou "última varredura: hoje às 10:43 · 5 novos". */
export function ScanLine({ scan, last }: { scan: Scan; last: Finished | null }) {
  const elapsed = useElapsed(scan.state === "running" ? scan.startedAt : null);
  if (scan.state === "running") {
    return (
      <p className="scan-line running" role="status" aria-live="polite">
        <span className="scan-dot" aria-hidden="true" />
        Varrendo as fontes há {formatDuration(elapsed)} · costuma levar de 1 a 2 minutos. Pode continuar usando a página.
      </p>
    );
  }
  if (!last) return <p className="scan-line">Nenhuma varredura feita neste navegador ainda.</p>;
  if (last.state === "error") {
    return (
      <p className="scan-line bad">
        Última tentativa {formatWhen(last.finishedAt)} falhou: {last.message}
      </p>
    );
  }
  return (
    <p className="scan-line">
      <span className="scan-check" aria-hidden="true">✓</span> Última varredura {formatWhen(last.finishedAt)} ·{" "}
      {n(last.summary.sources_ok)} fontes lidas · {last.summary.new === 0 ? "nada novo" : `${n(last.summary.new)} novos`}
    </p>
  );
}

/** Painel de resultado: fica na tela até a pessoa fechar, para não haver dúvida se a varredura aconteceu. */
export function ScanResultPanel({ scan, onClose }: { scan: Scan; onClose: () => void }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  if (scan.state !== "ok" && scan.state !== "error") return null;
  const took = formatDuration(scan.finishedAt - scan.startedAt);

  if (scan.state === "error") {
    return (
      <div className="scan-panel bad" role="alert">
        <div className="scan-panel-head">
          <strong>A varredura não terminou</strong>
          <button type="button" className="scan-close" onClick={onClose} aria-label="Fechar aviso">
            ×
          </button>
        </div>
        <p>{scan.message}</p>
        <p className="scan-panel-meta">
          Falhou {formatWhen(scan.finishedAt)}, depois de {took}. Nada foi gravado. Confira se a API está no ar e tente de
          novo.
        </p>
      </div>
    );
  }

  const s = scan.summary;
  return (
    <div className="scan-panel" role="status" aria-live="polite">
      <div className="scan-panel-head">
        <strong>
          <span className="scan-check" aria-hidden="true">✓</span> Varredura concluída
        </strong>
        <button type="button" className="scan-close" onClick={onClose} aria-label="Fechar aviso">
          ×
        </button>
      </div>
      <ul className="scan-stats">
        <li>
          <b>{n(s.sources_ok)}</b> fontes lidas
        </li>
        <li>
          <b>{n(s.found)}</b> itens encontrados
        </li>
        <li>
          <b>{n(s.new)}</b> {s.new === 1 ? "novo" : "novos"} sobre IA e saúde
        </li>
      </ul>
      <p className="scan-panel-meta">
        {s.new === 0
          ? "Nenhuma novidade desde a última varredura: o radar já estava em dia. "
          : "Os novos itens já estão no radar. "}
        {s.sources_error > 0 &&
          `${s.sources_error} ${s.sources_error === 1 ? "fonte não respondeu" : "fontes não responderam"} (detalhes em “Onde o Radar procura”). `}
        Terminou {formatWhen(scan.finishedAt)}, em {took}.
      </p>
      <a className="scan-link" href="#radar" onClick={onClose}>
        Ver o radar →
      </a>
    </div>
  );
}
