import { type ReactNode, useCallback, useEffect, useMemo, useState } from "react";
import {
  api,
  type Draft,
  type DraftKind,
  type DraftStatus,
  type Health,
  type Item,
  type ItemsResponse,
  type Me,
  UNAUTHORIZED_EVENT,
} from "./api";
import { AiLine, useAiStatus } from "./AiStatus";
import { ScanLine, ScanResultPanel, useScan } from "./ScanStatus";
import { LoginScreen, UserChip, loginErrorFromUrl } from "./Auth";
import { SourcesSection } from "./SourcesSection";
import { VitalSigns } from "./VitalSigns";
import { Terminal } from "./Terminal";
import { KIND_INFO, KINDS, fmtDate } from "./labels";

const KIND_LABEL: Record<DraftKind, string> = { blog: "Post de blog", legenda: "Legenda", carrossel: "Carrossel" };
const STATUS_LABEL: Record<DraftStatus, string> = { rascunho: "Rascunho", revisado: "Revisado", aprovado: "Aprovado" };
function weekLabel(w: string) {
  const m = /^(\d{4})-W(\d{2})$/.exec(w);
  return m ? `Semana ${Number(m[2])} · ${m[1]}` : w;
}

/* ------------------------------------------------------------------ */

const SECTIONS = [
  { href: "#radar", label: "Radar" },
  { href: "#rascunhos", label: "Rascunhos" },
  { href: "#fontes", label: "Fontes" },
  { href: "#proximos", label: "Próximos passos" },
];

function Nav({ health, me }: { health: Health | null | "erro"; me: Me }) {
  const sections = me.user ? SECTIONS : SECTIONS.filter((s) => s.href !== "#rascunhos");
  const ok = health && health !== "erro";
  const status = ok ? `API · ${health.items} itens · IA: ${health.ai_provider}` : health === "erro" ? "API offline" : "conectando…";
  // No celular e no tablet os links das seções ficam atrás do botão "Menu".
  const [open, setOpen] = useState(false);
  const close = useCallback(() => setOpen(false), []);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    const onClick = (e: MouseEvent) => !(e.target as Element).closest(".nav") && setOpen(false);
    const wide = window.matchMedia("(min-width: 901px)");
    const onWide = () => wide.matches && setOpen(false);
    window.addEventListener("keydown", onKey);
    document.addEventListener("click", onClick);
    wide.addEventListener("change", onWide);
    return () => {
      window.removeEventListener("keydown", onKey);
      document.removeEventListener("click", onClick);
      wide.removeEventListener("change", onWide);
    };
  }, [open]);

  return (
    <header className={`nav ${open ? "open" : ""}`}>
      <a className="brand" href="#topo" aria-label="LAIAS Radar, início" onClick={close}>
        <svg viewBox="0 0 32 32" aria-hidden="true">
          <circle cx="16" cy="16" r="13" fill="none" stroke="currentColor" strokeWidth="1.6" opacity=".35" />
          <circle cx="16" cy="16" r="7.5" fill="none" stroke="currentColor" strokeWidth="1.6" opacity=".6" />
          <path d="M3 16h6l2.2-5 3.6 10 2.6-7 1.6 2H29" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
        <span>
          LAIAS <b>Radar</b>
        </span>
      </a>
      <nav id="nav-sections" aria-label="Seções">
        {sections.map((s) => (
          <a key={s.href} href={s.href} onClick={close}>
            {s.label}
          </a>
        ))}
        <span className="nav-status mono">{status}</span>
      </nav>
      <span className={`api-dot ${ok ? "on" : health === "erro" ? "off" : ""}`} title={status}>
        <span className="api-text">{status}</span>
      </span>
      {me.user ? (
        <UserChip user={me.user} localMode={me.auth_disabled} />
      ) : (
        me.login_available && (
          <a className="btn small ghost nav-login" href="/api/auth/login">
            Entrar
          </a>
        )
      )}
      <button
        type="button"
        className="nav-toggle"
        aria-expanded={open}
        aria-controls="nav-sections"
        aria-label={open ? "Fechar menu" : "Abrir menu"}
        onClick={() => setOpen((v) => !v)}
      >
        <span aria-hidden="true" />
      </button>
    </header>
  );
}

/* ------------------------------------------------------------------ */

function Hero({
  data,
  onCollect,
  collecting,
  scanStatus,
}: {
  data: ItemsResponse | null;
  onCollect: (() => void) | null; // null = visitante (varrer exige login)
  collecting: boolean;
  scanStatus: ReactNode;
}) {
  const [shape, setShape] = useState<"dna" | "coração">("dna");
  const onShape = useCallback((s: "dna" | "coração") => setShape(s), []);
  const top = data?.items[0];
  const total = data?.total_collected ?? 0;
  const shown = data?.items.length ?? 0;
  const lines = useMemo(
    () => [
      "$ laias radar varrer --artigos --preprints --noticias --youtube",
      total
        ? `  ↳ ${total} itens de ${data?.sources_count ?? 0} fontes em ${data ? weekLabel(data.week).toLowerCase() : ""}`
        : "  ↳ aguardando a primeira varredura",
      "$ laias radar filtrar --publico laias --sem-duplicatas",
      total ? `  ↳ ${shown} destaques para a liga` : "  ↳ medicina · ia · tecnologia em saúde",
      "$ laias radar ordenar --por interesse",
      top ? `  ↳ topo: ${top.score}/100 · ${KIND_INFO[top.kind]?.label.toLowerCase() ?? top.kind} · ${top.source_name}` : "  ↳ pronto para ordenar",
    ],
    [total, shown, data, top],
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
            O Radar varre revistas científicas, preprints, portais de notícia e canais do YouTube, em português e inglês,
            e mostra só o que interessa a quem estuda e ensina medicina. O melhor vira rascunho de post — e uma pessoa da
            liga sempre revisa antes de publicar.
          </p>
          <div className="actions">
            <a className="btn primary" href="#radar">
              Abrir o radar da semana
            </a>
            {onCollect ? (
              <button className="btn ghost" type="button" onClick={onCollect} disabled={collecting}>
                {collecting ? "Varrendo as fontes…" : "Varrer as fontes agora"}
              </button>
            ) : (
              <a className="btn ghost" href="/api/auth/login">
                Entrar (membros da liga)
              </a>
            )}
          </div>
          {scanStatus}
        </div>
        <Terminal lines={lines} status={`monitor: forma=${shape} · 68 bpm · fontes=${data?.sources_count ?? 0}`} />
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
  kind,
  setKind,
  q,
  setQ,
  onOpen,
  onCollect,
  collecting,
  aiLine,
}: {
  data: ItemsResponse | null;
  error: string | null;
  loading: boolean;
  week: string;
  setWeek: (w: string) => void;
  theme: string;
  setTheme: (t: string) => void;
  kind: string;
  setKind: (k: string) => void;
  q: string;
  setQ: (q: string) => void;
  onOpen: (it: Item) => void;
  onCollect: (() => void) | null;
  collecting: boolean;
  aiLine: ReactNode;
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
            <h2>Destaques da semana para a liga</h2>
            {data && data.total_collected > 0 && (
              <p className="funnel mono">
                <b>{data.total_collected}</b> itens sobre IA e saúde, de <b>{data.sources_count}</b> fontes → <b>{items.length}</b> em destaque
              </p>
            )}
            {aiLine}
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

        <div className="kinds" role="tablist" aria-label="Filtrar por tipo">
          {[["", "Tudo"] as const, ...KINDS.map((k) => [k, KIND_INFO[k].plural] as const)].map(([k, label]) => (
            <button key={k || "all"} type="button" role="tab" aria-selected={kind === k} className={`kind-tab ${kind === k ? "on" : ""}`} onClick={() => setKind(k)}>
              {label}
            </button>
          ))}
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
            <p>Nenhum item nesta seleção.{onCollect ? " Rode uma varredura nas fontes para preencher o radar." : ""}</p>
            {onCollect && (
              <button className="btn primary" type="button" onClick={onCollect} disabled={collecting}>
                {collecting ? "Varrendo…" : "Varrer as fontes agora"}
              </button>
            )}
          </div>
        ) : (
          <ol className="rows">
            {items.map((it, i) => (
              <li key={it.id}>
                <button type="button" className={`row ${it.image_url ? "has-thumb" : ""}`} onClick={() => onOpen(it)}>
                  <span className="rank mono">{String(i + 1).padStart(2, "0")}</span>
                  {it.image_url && (
                    <span className={`thumb k-${it.kind}`}>
                      <img src={it.image_url} alt="" loading="lazy" referrerPolicy="no-referrer" />
                    </span>
                  )}
                  <span className="row-main">
                    <span className="row-kicker mono">
                      <span className={`kind k-${it.kind}`}>{KIND_INFO[it.kind]?.label ?? it.kind}</span>
                      {it.source_name}
                      {it.lang === "pt" && <span className="lang">PT</span>}
                      {it.mentions > 1 && <span className="hot">em {it.mentions} fontes</span>}
                    </span>
                    <span className="row-title">{it.title}</span>
                    <span className="row-sum">{it.summary_pt}</span>
                    <span className="row-meta mono">
                      <span className="tag">{it.theme}</span>
                      {fmtDate(it.published_at)}
                    </span>
                  </span>
                  <span className="row-score">
                    <b className="mono">{it.score}</b>
                    <Meter value={it.score} />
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

function ItemDrawer({
  item,
  onClose,
  onDraftsChanged,
  canDraft,
}: {
  item: Item;
  onClose: () => void;
  onDraftsChanged: () => void;
  canDraft: boolean; // visitante só lê
}) {
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [busy, setBusy] = useState<DraftKind | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    if (canDraft) api.drafts(item.id).then(setDrafts).catch(() => setDrafts([]));
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    document.body.classList.add("locked");
    return () => {
      window.removeEventListener("keydown", onKey);
      document.body.classList.remove("locked");
    };
  }, [item.id, onClose, canDraft]);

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
          {KIND_INFO[item.kind]?.label ?? item.kind} · {item.source_name} · {fmtDate(item.published_at)}
          {item.lang === "pt" ? " · PT" : ""}
        </p>
        <h3 id="drawer-title">{item.title}</h3>
        {(item.authors.length > 0 || item.journal) && (
          <p className="authors">
            {item.authors.join(", ")}
            {item.journal ? `${item.authors.length ? " — " : ""}${item.journal}` : ""}
          </p>
        )}
        {item.image_url && (
          <a className={`drawer-media k-${item.kind}`} href={item.url} target="_blank" rel="noreferrer" aria-label={KIND_INFO[item.kind]?.open}>
            <img src={item.image_url} alt="" referrerPolicy="no-referrer" />
            {item.kind === "video" && <span className="play" aria-hidden="true">▶</span>}
          </a>
        )}

        <div className="score-card">
          <div>
            <b className="mono">{item.score}</b>
            <span>/100</span>
          </div>
          <div>
            <Meter value={item.score} />
            {item.ai_score !== null ? (
              <>
                <p>
                  {item.ai_relevant === false ? "A IA marcou como fora do tema" : `Nota da IA: ${item.ai_score}`}
                  {item.ai_reason && ` — ${item.ai_reason}`}
                </p>
                <p className="mono">
                  Regras: {item.relevance}/100 · {item.relevance_reason}
                </p>
              </>
            ) : (
              <p>{item.relevance_reason}</p>
            )}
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
          resumo: {item.summary_method === "heuristico" ? "automático (sem IA)" : canDraft ? "IA (Gemini) — confira antes de publicar" : "IA (Gemini), não revisado pela liga"} ·{" "}
          <a href={item.url} target="_blank" rel="noreferrer">
            {KIND_INFO[item.kind]?.open ?? "abrir na fonte"} ↗
          </a>
          {item.mentions > 1 && ` · a mesma história apareceu em ${item.mentions} fontes`}
        </p>

        {canDraft ? (
          <>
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
          </>
        ) : (
          <p className="review-note">
            Membros da liga transformam este item em rascunho de post (blog, legenda ou carrossel), revisado antes de publicar.
          </p>
        )}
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
    { tag: "agora", title: "Varredura multifonte", text: "Revistas, preprints, notícias e YouTube, sem duplicatas, filtrados para o público da liga." },
    { tag: "agora", title: "Resumos e nota pela IA", text: "O Gemini reavalia o topo da semana e escreve os resumos em português; tudo é rascunho até alguém revisar." },
    { tag: "agora", title: "Varredura automática", text: "Toda segunda, sozinha, desde a última leitura de cada fonte." },
    { tag: "agora", title: "Leitura aberta", text: "Qualquer pessoa lê os destaques; membros geram rascunhos; administradores cuidam das fontes." },
    { tag: "próximo", title: "Palestrantes", text: "Autores brasileiros que aparecem no radar viram sugestões de convite." },
  ];
  return (
    <section className="roadmap" id="proximos">
      <div className="wrap">
        <p className="eyebrow mono">Versão 0.4 · para planejar</p>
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

/* ------------------------------------------------------------------ */
/* Raiz: confere a sessão antes de mostrar o Radar.                   */

export default function Root() {
  const [me, setMe] = useState<Me | null>(null);
  const [loginError] = useState(loginErrorFromUrl);
  const [failed, setFailed] = useState(false);

  const check = useCallback(() => {
    api
      .me()
      .then((m) => {
        setMe(m);
        setFailed(false);
      })
      .catch(() => setFailed(true));
  }, []);

  useEffect(() => {
    check();
    // A API respondeu 401 no meio do uso (sessão expirou ou acesso removido): volta para o login.
    const onUnauthorized = () => setMe((m) => (m ? { ...m, authenticated: false, user: null } : m));
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
  }, [check]);

  if (failed) {
    return (
      <main className="login">
        <section className="login-card">
          <h1>
            LAIAS <span>Radar</span>
          </h1>
          <p className="login-error" role="alert">
            Não consegui falar com a API. Ela está rodando na porta 8000?
          </p>
          <button className="btn ghost" type="button" onClick={check}>
            Tentar de novo
          </button>
        </section>
      </main>
    );
  }
  if (me === null) return <div className="boot mono" aria-busy="true">conectando…</div>;
  if (!me.authenticated || !me.user) {
    if (!me.public_read) return <LoginScreen me={me} error={loginError} />;
    return <App me={{ ...me, user: null }} loginError={loginError} />;
  }
  return <App me={me} loginError={null} />;
}

function App({ me, loginError }: { me: Me; loginError: string | null }) {
  const member = !!me.user;
  const [health, setHealth] = useState<Health | null | "erro">(null);
  const [data, setData] = useState<ItemsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [week, setWeek] = useState("");
  const [theme, setTheme] = useState("");
  const [kind, setKind] = useState("");
  const [q, setQ] = useState("");
  const [open, setOpen] = useState<Item | null>(null);
  const [drafts, setDrafts] = useState<Draft[]>([]);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [h, d] = await Promise.all([api.health(), api.items({ week, theme, q, kind })]);
      setHealth(h);
      setData(d);
      setError(null);
    } catch (e) {
      setHealth("erro");
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, [week, theme, q, kind]);

  const loadDrafts = useCallback(() => {
    if (!member) return;
    api.drafts().then(setDrafts).catch(() => setDrafts([]));
  }, [member]);

  useEffect(() => {
    const t = window.setTimeout(load, q ? 250 : 0);
    return () => window.clearTimeout(t);
  }, [load, q]);
  useEffect(loadDrafts, [loadDrafts]);

  const [scans, setScans] = useState(0);
  const afterScan = useCallback(async () => {
    await load();
    setScans((n) => n + 1);
  }, [load]);
  const { scan, last, run: collect, running: collecting, panelOpen, closePanel } = useScan(afterScan);
  const ai = useAiStatus(scans, load);
  const visitorNote = member ? null : (
    <p className="visitor-note">
      Você está vendo como visitante. Os resumos são automáticos, feitos por IA, e <b>não foram revisados pela liga</b>:
      confira sempre na fonte original.
    </p>
  );
  const aiLine = (
    <>
      <AiLine status={ai.status} justFinished={ai.justFinished} />
      {visitorNote}
    </>
  );

  const itemMap = useMemo(() => new Map((data?.items ?? []).map((i) => [i.id, i])), [data]);
  const closeDrawer = useCallback(() => setOpen(null), []);

  return (
    <>
      <a className="skip" href="#radar">
        Pular para o radar
      </a>
      <Nav health={health} me={me} />
      <main>
        <Hero
          data={data}
          onCollect={member ? collect : null}
          collecting={collecting}
          scanStatus={
            <>
              {loginError && (
                <p className="login-error" role="alert">
                  {loginError}
                </p>
              )}
              {member && <ScanLine scan={scan} last={last} />}
              {aiLine}
            </>
          }
        />
        <Radar
          data={data}
          error={error}
          loading={loading}
          week={week}
          setWeek={setWeek}
          theme={theme}
          setTheme={setTheme}
          kind={kind}
          setKind={setKind}
          q={q}
          setQ={setQ}
          onOpen={setOpen}
          onCollect={member ? collect : null}
          collecting={collecting}
          aiLine={aiLine}
        />
        {member && <DraftsBoard drafts={drafts} items={itemMap} onOpen={setOpen} />}
        <SourcesSection refresh={scans} isAdmin={!!me.user?.is_admin} />
        <Roadmap />
      </main>
      <footer className="foot">
        <div className="wrap">
          <span>LAIAS Radar · Liga Acadêmica de IA Aplicada à Saúde — FCM-MG</span>
          <span className="mono">v0.4 · leitura aberta, IA e varredura semanal</span>
        </div>
      </footer>
      {open && <ItemDrawer item={open} onClose={closeDrawer} onDraftsChanged={loadDrafts} canDraft={member} />}
      {panelOpen && <ScanResultPanel scan={scan} onClose={closePanel} />}
    </>
  );
}
