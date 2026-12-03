import type { ItemKind } from "./api";

export const KIND_INFO: Record<ItemKind, { label: string; plural: string; open: string }> = {
  artigo: { label: "Artigo", plural: "Artigos", open: "ler o artigo" },
  preprint: { label: "Preprint", plural: "Preprints", open: "ler o preprint" },
  noticia: { label: "Notícia", plural: "Notícias", open: "ler a notícia" },
  video: { label: "Vídeo", plural: "Vídeos", open: "assistir no YouTube" },
};
export const KINDS = Object.keys(KIND_INFO) as ItemKind[];

export const SOURCE_TYPE_LABEL: Record<string, string> = {
  rss: "Site / RSS",
  youtube: "YouTube",
  google_news: "Google Notícias",
  arxiv: "arXiv",
  medrxiv: "medRxiv",
  europepmc: "Europe PMC",
  pubmed: "PubMed",
};

export function fmtDate(iso: string | null) {
  if (!iso) return "sem data";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString("pt-BR", { day: "2-digit", month: "short", year: "numeric" });
}
