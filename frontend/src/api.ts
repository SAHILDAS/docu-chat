export type Evidence = { filename: string; page: number | null; text: string };
export type Passage = {
  id: string;
  source_id?: string;
  rank?: number;
  score?: number;
  evidence: Evidence | null;
};
export type Execution = {
  question: string;
  search_query: string;
  embedding_model: string;
  model: string;
  provider: string;
  retrieval: string;
  total_ms: number;
  embedding_ms: number | null;
  retrieval_ms: number;
  context_ms: number;
  generation_ms: number | null;
  input_tokens: number | null;
  output_tokens: number | null;
  input_estimate: number | null;
  input_budget: number;
  estimated_cost: number;
  missing_citation: boolean;
  candidates: Passage[];
  selected: Passage[];
  excluded: { chunk_id: string; reason: string }[];
  citations: { source_id: string; status: string }[];
};
export const citationPattern = /(\[S\d+\])/g;

export async function api<T>(
  path: string,
  method = "GET",
  payload?: object,
): Promise<T> {
  const data = payload instanceof FormData;
  const response = await fetch("/api/v1" + path, {
    method,
    headers:
      payload && !data ? { "Content-Type": "application/json" } : undefined,
    body: data ? payload : payload ? JSON.stringify(payload) : undefined,
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(
      typeof error.detail === "string"
        ? error.detail
        : `Request failed (${response.status}).`,
    );
  }
  return response.status === 204 ? (undefined as T) : response.json();
}
