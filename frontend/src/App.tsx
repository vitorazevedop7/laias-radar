import { useCallback, useEffect, useMemo, useState } from "react";
import { api, type Draft, type DraftKind, type DraftStatus, type Health, type Item, type ItemsResponse } from "./api";
import { VitalSigns } from "./VitalSigns";
import { Terminal } from "./Terminal";

const KIND_LABEL: Record<DraftKind, string> = { blog: "Post de blog", legenda: "Legenda", carrossel: "Carrossel" };
const STATUS_LABEL: Record<DraftStatus, string> = { rascunho: "Rascunho", revisado: "Revisado", aprovado: "Aprovado" };

function fmtDate(iso: string | null) {
  if (!iso) return "sem data";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString("pt-BR", { day: "2-digit", month: "short", year: "numeric" });
}
function weekLabel(w: string) {
  const m = /^(\d{4})-W(\d{2})$/.exec(w);
  return m ? `Semana ${Number(m[2])} · ${m[1]}` : w;
}

/* ------------------------------------------------------------------ */

function Nav({ health }: { health: Health | null | "erro" }) {
  const ok = health && health !== "erro";
  return (
    <header className="nav">
      <a className="brand" href="#topo" aria-label="LAIAS Radar, início">
        <svg viewBox="0 0 32 32" aria-hidden="true">
          <circle cx="16" cy="16" r="13" fill="none" stroke="currentColor" strokeWidth="1.6" opacity=".35" />
          <circle cx="16" cy="16" r="7.5" fill="none" stroke="currentColor" strokeWidth="1.6" opacity=".6" />
          <path d="M3 16h6l2.2-5 3.6 10 2.6-7 1.6 2H29" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
        <span>
          LAIAS <b>Radar</b>
        </span>
      </a>
      <nav aria-label="Seções">
        <a href="#radar">Radar</a>
        <a href="#rascunhos">Rascunhos</a>
        <a href="#proximos">Próximos passos</a>
      </nav>
      <span className={`api-dot ${ok ? "on" : health === "erro" ? "off" : ""}`} title="Status da API">
        {ok ? `API · ${health.items} itens · IA: ${health.ai_provider}` : health === "erro" ? "API offline" : "conectando…"}
      </span>
    </header>
  );
}

/* ------------------------------------------------------------------ */

function Hero({ data, onCollect, collecting }: { data: ItemsResponse | null; onCollect: () => void; collecting: boolean }) {
  const [shape, setShape] = useState<"dna" | "coração">("dna");
  const onShape = useCallback((s: "dna" | "coração") => setShape(s), []);
  const top = data?.items[0];
  const count = data?.items.length ?? 0;
  const lines = useMemo(
    () => [
      "$ laias radar coletar --fonte pubmed --dias 7",
      count ? `  ↳ ${count} itens em ${data ? weekLabel(data.week).toLowerCase() : ""}` : "  ↳ aguardando a primeira coleta",
      "$ laias radar resumir --idioma pt-BR",
      "  ↳ resumo · tema · nota de relevância",
      "$ laias radar ordenar --por relevancia",
      top ? `  ↳ topo: ${top.relevance}/100 · ${top.theme.toLowerCase()}` : "  ↳ pronto para ordenar",
    ],
    [count, data, top],
  );

  return (
    <section className="hero" id="topo" data-enter>
      <div className="hero-scene">
        <VitalSigns onShape={onShape} />
      </div>
      <div className="wrap hero-grid">
        <div className="hero-copy">
          <p className="eyebrow">Liga Acadêmica de IA Aplicada à Saúde · FCM-MG</p>
          <h1>
            <span>O que aconteceu em IA na saúde,</span> <span className="dim">resumido toda semana.</span>
          </h1>
          <p className="lede">
            O Radar busca artigos novos no PubMed, resume cada um em português, dá um tema e uma nota de relevância — e
            transforma o melhor em rascunho de post. Uma pessoa da liga sempre revisa antes de publicar.
          </p>
          <div className="actions">
            <a className="btn primary" href="#radar">
              Abrir o radar da semana
            </a>
            <button className="btn ghost" type="button" onClick={onCollect} disabled={collecting}>
              {collecting ? "Coletando no PubMed…" : "Coletar artigos agora"}
            </button>
          </div>
        </div>
        <Terminal lines={lines} status={`monitor: forma=${shape} · 68 bpm · fonte=pubmed`} />
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ */

function Meter({ value }: { value: number }) {
  return (
    <span className="meter" aria-label={`Relevância ${value} de 100`}>
      <span style={{ width: `${Math.max(4, Math.min(100, value))}%` }} />
    </span>
  );
}

function Radar({
  data,
  error,
  loading,
  week,
  setWeek,
  theme,
  setTheme,
  q,
  setQ,
  onOpen,
  onCollect,
  collecting,
}: {
  data: ItemsResponse | null;
  error: string | null;
  loading: boolean;
  week: string;
  setWeek: (w: string) => void;
  theme: string;
  setTheme: (t: string) => void;
  q: string;
  setQ: (q: string) => void;
  onOpen: (it: Item) => void;
  onCollect: () => void;
  collecting: boolean;
}) {
  const [themes, setThemes] = useState<{ theme: string; count: number }[]>([]);
  useEffect(() => {
    api.themes(week || data?.week).then(setThemes).catch(() => setThemes([]));
  }, [week, data?.week]);

  const items = data?.items ?? [];

  return (
    <section className="radar" id="radar">
      <div className="wrap">
        <div className="radar-head">
          <div>
            <p className="eyebrow mono">{data ? weekLabel(data.week) : "Radar"}</p>
            <h2>Radar da semana, do mais relevante ao menos</h2>
          </div>
          <div className="radar-tools">
            {data && data.weeks.length > 1 && (
              <label className="field">
                <span>Semana</span>
                <select value={week || data.week} onChange={(e) => setWeek(e.target.value)}>
                  {data.weeks.map((w) => (
                    <option key={w} value={w}>
                      {weekLabel(w)}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <label className="field search">
              <span>Buscar</span>
              <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="título, tema, revista…" />
            </label>
          </div>
        </div>

        {themes.length > 0 && (
          <div className="chips" role="group" aria-label="Filtrar por tema">
            <button type="button" className={`chip ${!theme ? "on" : ""}`} onClick={() => setTheme("")}>
              Todos <i>{themes.reduce((a, t) => a + t.count, 0)}</i>
            </button>
            {themes.map((t) => (
              <button key={t.theme} type="button" className={`chip ${theme === t.theme ? "on" : ""}`} onClick={() => setTheme(theme === t.theme ? "" : t.theme)}>
                {t.theme} <i>{t.count}</i>
              </button>
            ))}
          </div>
        )}

        {error ? (
          <div className="empty">
            <p className="mono">$ curl /api/health → {error}</p>
            <p>
              A API não respondeu. Suba o banco e o backend com <code>docker compose up -d</code> (ou{" "}
              <code>uv run uvicorn app.main:app</code> dentro de <code>backend/</code>) e recarregue.
            </p>
          </div>
        ) : loading && !data ? (
          <ol className="rows skeleton" aria-busy="true">
            {Array.from({ length: 5 }).map((_, i) => (
              <li key={i} className="row" />
            ))}
          </ol>
        ) : items.length === 0 ? (
          <div className="empty">
            <p className="mono">$ laias radar listar → 0 itens</p>
            <p>Nenhum item nesta seleção. Rode a primeira coleta no PubMed para preencher o radar.</p>
            <button className="btn primary" type="button" onClick={onCollect} disabled={collecting}>
              {collecting ? "Coletando…" : "Coletar artigos agora"}
            </button>
          </div>
        ) : (
          <ol className="rows">
            {items.map((it, i) => (
              <li key={it.id}>
                <button type="button" className="row" onClick={() => onOpen(it)}>
                  <span className="rank mono">{String(i + 1).padStart(2, "0")}</span>
                  <span className="row-main">
                    <span className="row-title">{it.title}</span>
                    <span className="row-sum">{it.summary_pt}</span>
                    <span className="row-meta mono">
                      <span className="tag">{it.theme}</span>
                      {it.journal ?? "—"} · {fmtDate(it.published_at)}
                    </span>
                  </span>
                  <span className="row-score">
                    <b className="mono">{it.relevance}</b>
                    <Meter value={it.relevance} />
                  </span>
                </button>
              </li>
            ))}
          </ol>
        )}
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ */

function DraftEditor({ draft, onChange, onDelete }: { draft: Draft; onChange: (d: Draft) => void; onDelete: (id: number) => void }) {
  const [content, setContent] = useState(draft.content);
  const [saving, setSaving] = useState(false);
  useEffect(() => setContent(draft.content), [draft.content]);
  const dirty = content !== draft.content;

  const save = async (patch: Partial<Pick<Draft, "content" | "status">>) => {
    setSaving(true);
    try {
      onChange(await api.updateDraft(draft.id, patch));
    } finally {
      setSaving(false);
    }
  };

  return (
    <article className="draft">
      <header>
        <span className="tag">{KIND_LABEL[draft.kind]}</span>
        <select
          className={`status s-${draft.status}`}
          value={draft.status}
          onChange={(e) => save({ status: e.target.value as DraftStatus })}
          aria-label="Status do rascunho"
        >
          {(Object.keys(STATUS_LABEL) as DraftStatus[]).map((s) => (
            <option key={s} value={s}>
              {STATUS_LABEL[s]}
            </option>
          ))}
        </select>
      </header>
      {draft.slides && draft.slides.length > 0 && (
        <ol className="slides">
          {draft.slides.map((s, i) => (
            <li key={i}>
              <span className="mono">{i + 1}/{draft.slides!.length}</span>
              <p>{s}</p>
            </li>
          ))}
        </ol>
      )}
      <textarea value={content} onChange={(e) => setContent(e.target.value)} rows={draft.kind === "blog" ? 12 : 8} aria-label={`Texto do rascunho: ${KIND_LABEL[draft.kind]}`} />
      {draft.hashtags.length > 0 && <p className="hashtags mono">{draft.hashtags.join(" ")}</p>}
      <footer>
        <button className="btn small primary" type="button" disabled={!dirty || saving} onClick={() => save({ content })}>
          {saving ? "Salvando…" : "Salvar texto"}
        </button>
        <button className="btn small ghost" type="button" onClick={() => navigator.clipboard?.writeText(content)}>
          Copiar texto
        </button>
        <button className="btn small link" type="button" onClick={() => onDelete(draft.id)}>
          Excluir rascunho
        </button>
      </footer>
    </article>
  );
}

function ItemDrawer({ item, onClose, onDraftsChanged }: { item: Item; onClose: () => void; onDraftsChanged: () => void }) {
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [busy, setBusy] = useState<DraftKind | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    api.drafts(item.id).then(setDrafts).catch(() => setDrafts([]));
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    document.body.classList.add("locked");
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.classList.remove("locked");
    };
  }, [item.id, onClose]);

  const generate = async (kind: DraftKind) => {
    setBusy(kind);
    setErr(null);
    try {
      const d = await api.createDraft(item.id, kind);
      setDrafts((ds) => [d, ...ds]);
      onDraftsChanged();
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="drawer-wrap" onClick={onClose}>
      <aside className="drawer" role="dialog" aria-modal="true" aria-labelledby="drawer-title" onClick={(e) => e.stopPropagation()}>
        <button className="close" type="button" onClick={onClose} aria-label="Fechar">
          ✕
        </button>
        <p className="eyebrow mono">
          {item.source.toUpperCase()} · {item.source_id} · {fmtDate(item.published_at)}
        </p>
        <h3 id="drawer-title">{item.title}</h3>
        <p className="authors">
          {item.authors.join(", ")}
          {item.journal ? ` — ${item.journal}` : ""}
        </p>

        <div className="score-card">
          <div>
            <b className="mono">{item.relevance}</b>
            <span>/100</span>
          </div>
          <div>
            <Meter value={item.relevance} />
            <p>{item.relevance_reason}</p>
          </div>
          <span className="tag">{item.theme}</span>
        </div>

        <h4>Resumo</h4>
        <p className="summary">{item.summary_pt}</p>
        {item.key_points.length > 0 && (
          <ul className="points">
            {item.key_points.map((p) => (
              <li key={p}>{p}</li>
            ))}
          </ul>
        )}
        <p className="method mono">
          resumo: {item.summary_method === "heuristico" ? "heurístico (sem IA ainda)" : "modelo de linguagem"} ·{" "}
          <a href={item.url} target="_blank" rel="noreferrer">
            abrir no PubMed ↗
          </a>
        </p>

        <h4>Gerar rascunho</h4>
        <div className="gen">
          {(Object.keys(KIND_LABEL) as DraftKind[]).map((k) => (
            <button key={k} className="btn ghost" type="button" disabled={!!busy} onClick={() => generate(k)}>
              {busy === k ? "Gerando…" : KIND_LABEL[k]}
            </button>
          ))}
        </div>
        <p className="review-note">Todo rascunho nasce como “Rascunho”. Só publique depois que alguém da liga marcar como “Aprovado”.</p>
        {err && <p className="err">{err}</p>}

        <div className="drafts">
          {drafts.map((d) => (
            <DraftEditor
              key={d.id}
              draft={d}
              onChange={(nd) => {
                setDrafts((ds) => ds.map((x) => (x.id === nd.id ? nd : x)));
                onDraftsChanged();
              }}
              onDelete={async (id) => {
                await api.deleteDraft(id);
                setDrafts((ds) => ds.filter((x) => x.id !== id));
                onDraftsChanged();
              }}
            />
          ))}
        </div>
      </aside>
    </div>
  );
}

/* ------------------------------------------------------------------ */

function DraftsBoard({ drafts, items, onOpen }: { drafts: Draft[]; items: Map<number, Item>; onOpen: (it: Item) => void }) {
  const cols: DraftStatus[] = ["rascunho", "revisado", "aprovado"];
  return (
    <section className="board" id="rascunhos">
      <div className="wrap">
        <p className="eyebrow mono">Fluxo de revisão</p>
        <h2>Rascunhos de post, do texto gerado à aprovação</h2>
        <div className="board-cols">
          {cols.map((s) => {
            const list = drafts.filter((d) => d.status === s);
            return (
              <div key={s} className="board-col">
                <h3>
                  {STATUS_LABEL[s]} <i className="mono">{list.length}</i>
                </h3>
                {list.length === 0 ? (
                  <p className="muted">Nada aqui ainda.</p>
                ) : (
                  list.map((d) => {
                    const it = items.get(d.item_id);
                    return (
                      <button key={d.id} type="button" className="card" onClick={() => it && onOpen(it)} disabled={!it}>
                        <span className="tag">{KIND_LABEL[d.kind]}</span>
                        <b>{d.title}</b>
                        <span className="mono muted">{fmtDate(d.updated_at)}</span>
                      </button>
                    );
                  })
                )}
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}

function Roadmap() {
  const steps = [
    { tag: "agora", title: "PubMed toda semana", text: "Coleta, resumo heurístico, tema, nota e rascunhos com um clique." },
    { tag: "próximo", title: "Mais fontes", text: "RSS de revistas e portais, sites de notícias e canais do YouTube no mesmo radar." },
    { tag: "próximo", title: "IA de verdade nos resumos", text: "Escolher o modelo; a chave fica no .env e nunca vai para o GitHub." },
    { tag: "depois", title: "Envio semanal", text: "Os destaques da semana num e-mail ou mensagem para a diretoria." },
    { tag: "depois", title: "Palestrantes", text: "Autores brasileiros que aparecem no radar viram sugestões de convite." },
  ];
  return (
    <section className="roadmap" id="proximos">
      <div className="wrap">
        <p className="eyebrow mono">Versão 0.1 · para planejar</p>
        <h2>Próximos passos do Radar</h2>
        <ol className="steps">
          {steps.map((s) => (
            <li key={s.title}>
              <span className={`tag t-${s.tag}`}>{s.tag}</span>
              <b>{s.title}</b>
              <p>{s.text}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ */

export default function App() {
  const [health, setHealth] = useState<Health | null | "erro">(null);
  const [data, setData] = useState<ItemsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [week, setWeek] = useState("");
  const [theme, setTheme] = useState("");
  const [q, setQ] = useState("");
  const [open, setOpen] = useState<Item | null>(null);
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [collecting, setCollecting] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [h, d] = await Promise.all([api.health(), api.items({ week, theme, q })]);
      setHealth(h);
      setData(d);
      setError(null);
    } catch (e) {
      setHealth("erro");
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, [week, theme, q]);

  const loadDrafts = useCallback(() => {
    api.drafts().then(setDrafts).catch(() => setDrafts([]));
  }, []);

  useEffect(() => {
    const t = window.setTimeout(load, q ? 250 : 0);
    return () => window.clearTimeout(t);
  }, [load, q]);
  useEffect(loadDrafts, [loadDrafts]);

  const collect = async () => {
    setCollecting(true);
    try {
      const run = await api.collect();
      setToast(run.status === "ok" ? `PubMed: ${run.found} encontrados, ${run.new} novos.` : `Coleta falhou: ${run.error ?? "erro desconhecido"}`);
      await load();
    } catch (e) {
      setToast(`Coleta falhou: ${(e as Error).message}`);
    } finally {
      setCollecting(false);
      window.setTimeout(() => setToast(null), 5000);
    }
  };

  const itemMap = useMemo(() => new Map((data?.items ?? []).map((i) => [i.id, i])), [data]);
  const closeDrawer = useCallback(() => setOpen(null), []);

  return (
    <>
      <a className="skip" href="#radar">
        Pular para o radar
      </a>
      <Nav health={health} />
      <main>
        <Hero data={data} onCollect={collect} collecting={collecting} />
        <Radar
          data={data}
          error={error}
          loading={loading}
          week={week}
          setWeek={setWeek}
          theme={theme}
          setTheme={setTheme}
          q={q}
          setQ={setQ}
          onOpen={setOpen}
          onCollect={collect}
          collecting={collecting}
        />
        <DraftsBoard drafts={drafts} items={itemMap} onOpen={setOpen} />
        <Roadmap />
      </main>
      <footer className="foot">
        <div className="wrap">
          <span>LAIAS Radar · Liga Acadêmica de IA Aplicada à Saúde — FCM-MG</span>
          <span className="mono">v0.1 · fonte: PubMed (NCBI E-utilities)</span>
        </div>
      </footer>
      {open && <ItemDrawer item={open} onClose={closeDrawer} onDraftsChanged={loadDrafts} />}
      {toast && (
        <div className="toast" role="status">
          {toast}
        </div>
      )}
    </>
  );
}
