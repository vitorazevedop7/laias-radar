// Cliente da API do LAIAS Radar. O contrato espelha backend/app (FastAPI).

export type DraftKind = "blog" | "legenda" | "carrossel";
export type DraftStatus = "rascunho" | "revisado" | "aprovado";

export type ItemKind = "artigo" | "preprint" | "noticia" | "video";

export interface Item {
  id: number;
  source: string; // id da fonte em backend/app/sources.yaml
  source_name: string; // nome legível, ex.: "NEJM AI"
  kind: ItemKind;
  lang: string; // "pt" | "en"
  image_url: string | null;
  mentions: number; // quantas fontes trouxeram a mesma história
  source_id: string;
  url: string;
  title: string;
  summary_pt: string;
  key_points: string[];
  theme: string;
  relevance: number;
  relevance_reason: string;
  authors: string[];
  journal: string | null;
  published_at: string | null;
  collected_at: string;
  week: string;
  summary_method: "heuristico" | "llm";
  ai_relevant: boolean | null; // false = a IA marcou como fora do tema
  ai_score: number | null; // nota da IA (só nos itens do topo que ela reavaliou)
  ai_reason: string;
  score: number; // nota final dos destaques: a da IA quando avaliou; senão, a das regras
}

export interface ItemsResponse {
  week: string;
  weeks: string[];
  items: Item[]; // só os destaques (top N, com limite por fonte)
  total_collected: number; // tudo o que foi varrido nessa semana
  sources_count: number; // fontes que trouxeram algo nessa semana
}

export interface Source {
  id: string;
  name: string;
  type: string; // rss | youtube | google_news | arxiv | medrxiv | europepmc | pubmed
  kind: ItemKind;
  lang: string;
  weight: number; // 0-30
  ai_health: boolean; // true = tudo da fonte é IA em saúde (não filtra)
  enabled: boolean;
  url: string;
  channel_id: string;
  last_count: number | null;
  last_status: "ok" | "erro" | null;
  last_error: string | null;
}

export type NewSourceType = "rss" | "youtube" | "google_news";

export interface SourceProbeIn {
  type: NewSourceType;
  address: string; // URL do feed, link/@ do canal ou termos de busca
  lang: "pt" | "en";
  ai_health: boolean;
}

export interface SourceProbe {
  title: string;
  url: string;
  channel_id: string;
  total: number;
  on_topic: number;
  recent: number;
  newest: string | null;
  samples: { title: string; published_at: string | null; on_topic: boolean }[];
}

export type SourcePatch = Partial<Pick<Source, "name" | "kind" | "weight" | "ai_health" | "enabled">> & { lang?: "pt" | "en" };

export interface AuthUser {
  email: string;
  name: string;
  picture: string | null;
  is_admin: boolean;
}

export interface Me {
  authenticated: boolean;
  auth_disabled: boolean;
  login_available: boolean;
  public_read: boolean; // visitantes podem ler sem login
  user: AuthUser | null;
}

/** Disparado quando a API responde 401 (sessão expirou ou acesso removido). */
export const UNAUTHORIZED_EVENT = "laias:unauthorized";

export interface CollectSummary {
  found: number;
  new: number;
  sources_ok: number;
  sources_error: number;
  runs: CollectionRun[];
}

export interface Draft {
  id: number;
  item_id: number;
  kind: DraftKind;
  title: string;
  content: string;
  slides: string[] | null;
  hashtags: string[];
  status: DraftStatus;
  created_at: string;
  updated_at: string;
}

export interface CollectionRun {
  id: number;
  source: string;
  started_at: string;
  finished_at: string | null;
  found: number;
  new: number;
  status: "ok" | "erro";
  error: string | null;
}

/** Etapa de IA da semana (rota /ai/status): para o aviso na tela enquanto ela trabalha. */
export interface AiStatus {
  enabled: boolean;
  running: boolean;
  phase: "" | "na fila" | "revisando" | "resumindo";
  started_at: string | null;
  finished_at: string | null;
  last_ok: boolean | null;
  week: string;
  highlights: number;
  reviewed: number;
  eligible: number;
  summarized: number;
}

export interface Health {
  status: string;
  db: string;
  ai_provider: string;
  items: number;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (res.status === 401 && !path.startsWith("/auth/")) {
    window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
  }
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (body?.detail) detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* corpo vazio */
    }
    throw new Error(detail);
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

export const api = {
  health: () => request<Health>("/health"),
  aiStatus: () => request<AiStatus>("/ai/status"),
  items: (params: { week?: string; theme?: string; q?: string; kind?: string } = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => v && qs.set(k, v));
    const s = qs.toString();
    return request<ItemsResponse>(`/items${s ? `?${s}` : ""}`);
  },
  themes: (week?: string) => request<{ theme: string; count: number }[]>(`/themes${week ? `?week=${encodeURIComponent(week)}` : ""}`),
  collect: (days = 7) => request<CollectSummary>("/scan", { method: "POST", body: JSON.stringify({ source: "all", days }) }),
  sources: () => request<Source[]>("/sources"),
  testSource: (body: SourceProbeIn) => request<SourceProbe>("/sources/test", { method: "POST", body: JSON.stringify(body) }),
  createSource: (body: SourceProbeIn & { name: string; kind: ItemKind; weight: number }) =>
    request<Source>("/sources", { method: "POST", body: JSON.stringify(body) }),
  updateSource: (id: string, patch: SourcePatch) =>
    request<Source>(`/sources/${encodeURIComponent(id)}`, { method: "PATCH", body: JSON.stringify(patch) }),
  deleteSource: (id: string) => request<void>(`/sources/${encodeURIComponent(id)}`, { method: "DELETE" }),
  me: () => request<Me>("/auth/me"),
  logout: () => request<void>("/auth/logout", { method: "POST" }),
  runs: () => request<CollectionRun[]>("/runs?limit=5"),
  drafts: (item_id?: number) => request<Draft[]>(`/drafts${item_id ? `?item_id=${item_id}` : ""}`),
  createDraft: (item_id: number, kind: DraftKind) =>
    request<Draft>(`/items/${item_id}/drafts`, { method: "POST", body: JSON.stringify({ kind }) }),
  updateDraft: (id: number, patch: Partial<Pick<Draft, "content" | "title" | "slides" | "status">>) =>
    request<Draft>(`/drafts/${id}`, { method: "PATCH", body: JSON.stringify(patch) }),
  deleteDraft: (id: number) => request<void>(`/drafts/${id}`, { method: "DELETE" }),
};
