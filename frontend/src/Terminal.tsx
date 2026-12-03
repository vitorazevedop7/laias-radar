import { useEffect, useState } from "react";

/** Terminal que digita os comandos uma vez, no carregamento. */
export function Terminal({ lines, status }: { lines: string[]; status: string }) {
  const reduce = typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const full = lines.join("\n");
  const [n, setN] = useState(reduce ? full.length : 0);

  useEffect(() => {
    if (reduce) {
      setN(full.length);
      return;
    }
    setN(0);
    let i = 0;
    let timer: number;
    const step = () => {
      i++;
      setN(i);
      if (i >= full.length) return;
      const ch = full[i - 1];
      // comandos são digitados; saídas aparecem rápido, como um processo respondendo
      const lineStart = full.lastIndexOf("\n", i - 1) + 1;
      const isCmd = full.startsWith("$", lineStart);
      const delay = ch === "\n" ? 380 : isCmd ? 26 + Math.random() * 40 : 6;
      timer = window.setTimeout(step, delay);
    };
    timer = window.setTimeout(step, 650);
    return () => window.clearTimeout(timer);
  }, [full, reduce]);

  const shown = full.slice(0, n).split("\n");
  const done = n >= full.length;

  return (
    <div className="term" role="img" aria-label={`Terminal do LAIAS Radar: ${lines.join(". ")}`}>
      <div className="term-bar" aria-hidden="true">
        <span />
        <span />
        <span />
        <em>laias@radar ~ </em>
      </div>
      <pre className="term-body" aria-hidden="true">
        {shown.map((l, i) => (
          <div key={i} className={l.startsWith("$") ? "cmd" : "out"}>
            {l}
            {i === shown.length - 1 && !done && <i className="caret" />}
          </div>
        ))}
        {done && (
          <div className="out live">
            <b>●</b> {status}
            <i className="caret" />
          </div>
        )}
      </pre>
    </div>
  );
}
