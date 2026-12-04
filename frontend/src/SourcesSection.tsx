import { useCallback, useEffect, useMemo, useState } from "react";
import { api, type ItemKind, type NewSourceType, type Source, type SourceProbe } from "./api";
import { KIND_INFO, KINDS, SOURCE_TYPE_LABEL, fmtDate } from "./labels";

/* ------------------------------------------------------------------ */
/* Seção "Onde o Radar procura": leitura para todos, gestão para admins */

// Celular e tablet (menos de 4 colunas): as listas ficam longas demais; mostra as primeiras de cada tipo e um "ver todas".
const COMPACT_QUERY = "(max-width: 1100px)";
const COMPACT_LIMIT = 8;

function useMediaQuery(query: string) {
  const [matches, setMatches] = useState(() => window.matchMedia(query).matches);
  useEffect(() => {
    const mq = window.matchMedia(query);
    const onChange = () => setMatches(mq.matches);
    onChange();
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, [query]);
  return matches;
}

export function SourcesSection({ refresh, isAdmin }: { refresh: number; isAdmin: boolean }) {
  const [sources, setSources] = useState<Source[]>([]);
  const [managing, setManaging] = useState(false);
  const [adding, setAdding] = useState(false);
  const compact = useMediaQuery(COMPACT_QUERY);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const toggle = (k: string) =>
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(k)) next.delete(k);
      else next.add(k);
      return next;
    });

  const reload = useCallback(() => {
    api.sources().then(setSources).catch(() => setSources([]));
  }, []);
  useEffect(reload, [reload, refresh]);

  const active = sources.filter((s) => s.enabled);
  return (
    <section className="sources" id="fontes">
      <div className="wrap">
        <div className="sources-head">
          <div>
            <p className="eyebrow mono">
              {active.length} fontes ativas{sources.length - active.length === 1
                ? " · 1 desligada"
                : sources.length > active.length
                  ? ` · ${sources.length - active.length} desligadas`
                  : ""}
            </p>
            <h2>Onde o Radar procura</h2>
          </div>
          {isAdmin && (
            <div className="sources-actions">
              <button className="btn ghost" type="button" aria-pressed={managing} onClick={() => setManaging((m) => !m)}>
                {managing ? "Concluir" : "Gerenciar fontes"}
              </button>
              <button className="btn primary" type="button" onClick={() => setAdding(true)}>
                Adicionar fonte
              </button>
            </div>
          )}
        </div>
        {managing ? (
          <SourceManager sources={sources} onChanged={setSources} />
        ) : (
          <div className="source-cols">
            {KINDS.map((k) => {
              const list = active.filter((s) => s.kind === k);
              if (list.length === 0) return null;
              const cut = compact && !expanded.has(k) && list.length > COMPACT_LIMIT;
              const shown = cut ? list.slice(0, COMPACT_LIMIT) : list;
              return (
                <div key={k} className="source-col">
                  <h3>
                    {KIND_INFO[k].plural} <i className="mono">{list.length}</i>
                  </h3>
                  <ul id={`fontes-${k}`}>
                    {shown.map((s) => (
                      <li key={s.id} title={s.last_error ?? undefined}>
                        <StatusDot source={s} />
                        {s.name}
                        {s.lang === "pt" && <span className="lang">PT</span>}
                        {s.last_count != null && <span className="mono muted">{s.last_count}</span>}
                      </li>
                    ))}
                  </ul>
                  {compact && list.length > COMPACT_LIMIT && (
                    <button
                      type="button"
                      className="source-more"
                      aria-expanded={!cut}
                      aria-controls={`fontes-${k}`}
                      onClick={() => toggle(k)}
                    >
                      {cut ? `Ver todas as ${list.length}` : "Mostrar menos"}
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
      {adding && (
        <AddSourceDrawer
          onClose={() => setAdding(false)}
          onCreated={(s) => {
            setSources((list) => [s, ...list]);
            setAdding(false);
          }}
        />
      )}
    </section>
  );
}

function StatusDot({ source: s }: { source: Source }) {
  const label =
    s.last_status === "erro" ? "falhou na última varredura" : s.last_status === "ok" ? "ok na última varredura" : "ainda não varrida";
  return <span className={`dot ${s.last_status ?? ""}`} role="img" aria-label={label} />;
}

/* ------------------------------------------------------------------ */

function SourceManager({ sources, onChanged }: { sources: Source[]; onChanged: (s: Source[]) => void }) {
  const [filter, setFilter] = useState("");
  const [kind, setKind] = useState<ItemKind | "">("");
  const [confirming, setConfirming] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const shown = useMemo(() => {
    const f = filter.trim().toLowerCase();
    return sources.filter((s) => (!kind || s.kind === kind) && (!f || s.name.toLowerCase().includes(f)));
  }, [sources, filter, kind]);

  const replace = (updated: Source) => onChanged(sources.map((s) => (s.id === updated.id ? updated : s)));

  const update = async (s: Source, patch: Parameters<typeof api.updateSource>[1]) => {
    setError(null);
    replace({ ...s, ...patch }); // resposta otimista; volta se der erro
    try {
      replace(await api.updateSource(s.id, patch));
    } catch (e) {
      replace(s);
      setError(`${s.name}: ${(e as Error).message}`);
    }
  };

  const remove = async (s: Source) => {
    setError(null);
    try {
      await api.deleteSource(s.id);
      onChanged(sources.filter((x) => x.id !== s.id));
    } catch (e) {
      setError(`${s.name}: ${(e as Error).message}`);
    } finally {
      setConfirming(null);
    }
  };

  return (
    <div className="manager">
      <div className="manager-bar">
        <label className="field">
          <span className="mono">Procurar fonte</span>
          <input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="nome da fonte…" />
        </label>
        <label className="field">
          <span className="mono">Tipo</span>
          <select value={kind} onChange={(e) => setKind(e.target.value as ItemKind | "")}>
            <option value="">Todos</option>
            {KINDS.map((k) => (
              <option key={k} value={k}>
                {KIND_INFO[k].plural}
              </option>
            ))}
          </select>
        </label>
        <p className="mono muted hint">
          Peso 0–30: quanto a fonte pesa na nota. Desligar é melhor que remover: os itens já coletados ficam.
        </p>
      </div>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      <ul className="manager-list">
        {shown.map((s) => (
          <li key={s.id} className={s.enabled ? "" : "off"}>
            <label className="switch" title={s.enabled ? "Desligar" : "Ligar"}>
              <input type="checkbox" checked={s.enabled} onChange={(e) => update(s, { enabled: e.target.checked })} />
              <span aria-hidden="true" />
              <span className="sr">{s.enabled ? `Desligar ${s.name}` : `Ligar ${s.name}`}</span>
            </label>
            <div className="m-name">
              <b>{s.name}</b>
              <span className="mono muted">
                {SOURCE_TYPE_LABEL[s.type] ?? s.type} · {KIND_INFO[s.kind].label} · {s.lang.toUpperCase()}
                {s.ai_health ? " · só IA em saúde" : ""}
                {s.last_count != null ? ` · ${s.last_count} na última varredura` : ""}
              </span>
              {s.last_status === "erro" && s.last_error && <span className="m-err">{s.last_error}</span>}
            </div>
            <label className="m-weight">
              <span className="mono muted">peso</span>
              <input
                type="number"
                min={0}
                max={30}
                defaultValue={s.weight}
                onBlur={(e) => {
                  const v = Math.max(0, Math.min(30, Math.round(Number(e.target.value))));
                  e.target.value = String(v);
                  if (v !== s.weight) update(s, { weight: v });
                }}
                aria-label={`Peso de ${s.name}`}
              />
            </label>
            {confirming === s.id ? (
              <span className="m-confirm">
                <span>Remover?</span>
                <button className="btn small primary" type="button" onClick={() => remove(s)}>
                  Sim
                </button>
                <button className="btn small ghost" type="button" onClick={() => setConfirming(null)}>
                  Não
                </button>
              </span>
            ) : (
              <button className="btn small link" type="button" onClick={() => setConfirming(s.id)}>
                Remover
              </button>
            )}
          </li>
        ))}
        {shown.length === 0 && <li className="empty mono">Nenhuma fonte com esse filtro.</li>}
      </ul>
    </div>
  );
}

/* ------------------------------------------------------------------ */

const TYPE_HELP: Record<NewSourceType, { label: string; placeholder: string; hint: string }> = {
  rss: {
    label: "Endereço do feed (RSS ou Atom)",
    placeholder: "https://site.com.br/feed",
    hint: "Muitos sites têm o feed em /feed ou /rss. Revistas costumam ter um link “RSS” na página.",
  },
  youtube: {
    label: "Link do canal",
    placeholder: "https://www.youtube.com/@canal",
    hint: "Pode colar o link do canal, o @nome ou o ID que começa com UC.",
  },
  google_news: {
    label: "Termos da busca",
    placeholder: "inteligência artificial cardiologia",
    hint: "Use aspas para frases exatas. Para um site só: site:exemplo.com.br IA.",
  },
};

function AddSourceDrawer({ onClose, onCreated }: { onClose: () => void; onCreated: (s: Source) => void }) {
  const [type, setType] = useState<NewSourceType>("rss");
  const [address, setAddress] = useState("");
  const [lang, setLang] = useState<"pt" | "en">("pt");
  const [aiHealth, setAiHealth] = useState(false);
  const [probe, setProbe] = useState<SourceProbe | null>(null);
  const [name, setName] = useState("");
  const [kind, setKind] = useState<ItemKind>("noticia");
  const [weight, setWeight] = useState(15);
  const [busy, setBusy] = useState<"testar" | "salvar" | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    document.body.classList.add("locked");
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.classList.remove("locked");
    };
  }, [onClose]);

  // Mudou o que vai ser testado: o teste anterior não vale mais.
  useEffect(() => {
    setProbe(null);
    setError(null);
  }, [type, address, lang, aiHealth]);

  const body = { type, address: address.trim(), lang, ai_health: aiHealth };

  const test = async () => {
    setBusy("testar");
    setError(null);
    try {
      const p = await api.testSource(body);
      setProbe(p);
      if (!name) setName(p.title || (type === "google_news" ? `Google Notícias: ${address.trim()}` : ""));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(null);
    }
  };

  const save = async () => {
    setBusy("salvar");
    setError(null);
    try {
      onCreated(await api.createSource({ ...body, name: name.trim(), kind: type === "youtube" ? "video" : kind, weight }));
    } catch (e) {
      setError((e as Error).message);
      setBusy(null);
    }
  };

  const help = TYPE_HELP[type];
  return (
    <div className="drawer-wrap" onClick={onClose}>
      <aside className="drawer add-source" role="dialog" aria-modal="true" aria-labelledby="add-title" onClick={(e) => e.stopPropagation()}>
        <button className="close" type="button" onClick={onClose} aria-label="Fechar">
          ✕
        </button>
        <p className="eyebrow mono">Nova fonte · testada antes de salvar</p>
        <h3 id="add-title">Adicionar fonte</h3>

        <div className="seg" role="radiogroup" aria-label="Tipo de fonte">
          {(Object.keys(TYPE_HELP) as NewSourceType[]).map((t) => (
            <button key={t} type="button" role="radio" aria-checked={type === t} className={type === t ? "on" : ""} onClick={() => setType(t)}>
              {SOURCE_TYPE_LABEL[t]}
            </button>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (address.trim()) test();
          }}
        >
          <label className="field">
            <span className="mono">{help.label}</span>
            <input value={address} onChange={(e) => setAddress(e.target.value)} placeholder={help.placeholder} autoFocus />
          </label>
          <p className="mono muted hint">{help.hint}</p>
          <div className="row-fields">
            <label className="field">
              <span className="mono">Idioma</span>
              <select value={lang} onChange={(e) => setLang(e.target.value as "pt" | "en")}>
                <option value="pt">Português</option>
                <option value="en">Inglês</option>
              </select>
            </label>
            <label className="check">
              <input type="checkbox" checked={aiHealth} onChange={(e) => setAiHealth(e.target.checked)} />
              <span>Tudo desta fonte é sobre IA em saúde (não filtrar por assunto)</span>
            </label>
          </div>
          <button className="btn ghost" type="submit" disabled={!address.trim() || busy !== null}>
            {busy === "testar" ? "Testando…" : "Testar fonte"}
          </button>
        </form>

        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}

        {probe && (
          <div className="probe" aria-live="polite">
            <p className="probe-sum">
              <b className="mono">{probe.total}</b> itens no feed ·{" "}
              <b className="mono">{probe.on_topic}</b> sobre IA/tecnologia em saúde ·{" "}
              {probe.newest ? `mais recente em ${fmtDate(probe.newest)}` : "itens sem data"}
            </p>
            {probe.on_topic === 0 && (
              <p className="form-warn">Nada desta amostra passaria no filtro de assunto. Confira se é a fonte certa.</p>
            )}
            <ul>
              {probe.samples.map((s, i) => (
                <li key={i} className={s.on_topic ? "in" : "out"}>
                  <span aria-label={s.on_topic ? "entraria no radar" : "ficaria de fora"}>{s.on_topic ? "✓" : "–"}</span>
                  {s.title}
                </li>
              ))}
            </ul>

            <label className="field">
              <span className="mono">Nome no Radar</span>
              <input value={name} onChange={(e) => setName(e.target.value)} maxLength={128} />
            </label>
            {type !== "youtube" && (
              <label className="field">
                <span className="mono">O que essa fonte traz</span>
                <select value={kind} onChange={(e) => setKind(e.target.value as ItemKind)}>
                  <option value="noticia">Notícias</option>
                  <option value="artigo">Artigos científicos</option>
                  <option value="preprint">Preprints</option>
                </select>
              </label>
            )}
            <label className="field weight">
              <span className="mono">
                Peso na nota: <b>{weight}</b> / 30
              </span>
              <input type="range" min={0} max={30} value={weight} onChange={(e) => setWeight(Number(e.target.value))} />
              <span className="mono muted scale">
                <i>pouco confiável</i>
                <i>referência</i>
              </span>
            </label>
            <button className="btn primary" type="button" disabled={!name.trim() || busy !== null} onClick={save}>
              {busy === "salvar" ? "Salvando…" : "Adicionar ao Radar"}
            </button>
          </div>
        )}
      </aside>
    </div>
  );
}
