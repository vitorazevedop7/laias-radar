// Cliente da API do LAIAS Radar. O contrato espelha backend/app (FastAPI).

export type DraftKind = "blog" | "legenda" | "carrossel";
export type DraftStatus = "rascunho" | "revisado" | "aprovado";

export interface Item {
  id: number;
  source: string;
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
}

export interface ItemsResponse {
  week: string;
  weeks: string[];
  items: Item[];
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
  items: (params: { week?: string; theme?: string; q?: string } = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => v && qs.set(k, v));
    const s = qs.toString();
    return request<ItemsResponse>(`/items${s ? `?${s}` : ""}`);
  },
  themes: (week?: string) => request<{ theme: string; count: number }[]>(`/themes${week ? `?week=${encodeURIComponent(week)}` : ""}`),
  collect: (days = 7, max_results = 40) =>
    request<CollectionRun>("/collect", { method: "POST", body: JSON.stringify({ source: "pubmed", days, max_results }) }),
  runs: () => request<CollectionRun[]>("/runs?limit=5"),
  drafts: (item_id?: number) => request<Draft[]>(`/drafts${item_id ? `?item_id=${item_id}` : ""}`),
  createDraft: (item_id: number, kind: DraftKind) =>
    request<Draft>(`/items/${item_id}/drafts`, { method: "POST", body: JSON.stringify({ kind }) }),
  updateDraft: (id: number, patch: Partial<Pick<Draft, "content" | "title" | "slides" | "status">>) =>
    request<Draft>(`/drafts/${id}`, { method: "PATCH", body: JSON.stringify(patch) }),
  deleteDraft: (id: number) => request<void>(`/drafts/${id}`, { method: "DELETE" }),
};
