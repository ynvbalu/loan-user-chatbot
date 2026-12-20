import { isFinancialSource, type FinancialEvidence, type FinancialSource } from './financial';
import type { PolicyCitation } from './chat';

export const strategyLabels = {
  semantic: 'Semantic Search',
  keyword: 'Keyword Search',
  hybrid: 'Hybrid Search',
  hybrid_reranked: 'Hybrid + Reranking',
} as const;

export type SearchStrategy = keyof typeof strategyLabels;
export function isStrategy(value: unknown): value is SearchStrategy {
  return typeof value === 'string' && Object.prototype.hasOwnProperty.call(strategyLabels, value);
}

export interface RankedPassage {
  rank: number;
  previous_rank: number | null;
  document_id: string;
  version: string;
  section: string;
  page: number | null;
  excerpt: string;
  sent: boolean;
  cited: boolean;
}

export interface Retrieval {
  strategy: SearchStrategy;
  scope: 'policy' | FinancialSource;
  as_of: string;
  revision: string;
  embedding_model: string | null;
  vector_store: 'Qdrant' | null;
  candidates: number;
  retrieval_ms: number;
  total_ms: number;
  passages: RankedPassage[];
}

function count(v: unknown): v is number {
  return typeof v === 'number' && Number.isSafeInteger(v) && v >= 0;
}

function time(v: unknown): v is number {
  return typeof v === 'number' && Number.isFinite(v) && v >= 0;
}

// Financial answers quote the complete passage. Mirror the server's bounded
// excerpt in Unicode code points, including when two extracts share a page.
function financialExcerpt(quote: string): string {
  const text = quote.replace(/\s+/gu, ' ').trim();
  const chars = Array.from(text);
  return chars.length <= 220 ? text : chars.slice(0, 219).join('') + '…';
}

// Parse both network and saved replies. Never spread untrusted fields into tab storage.
export function readRetrieval(
  value: unknown, citations?: PolicyCitation[], financial?: FinancialEvidence, policyAsOf?: unknown,
): Retrieval | undefined {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return;
  const { strategy, scope, as_of, revision, embedding_model, vector_store, candidates,
    retrieval_ms, total_ms, passages } = value as Record<string, unknown>;
  if (!isStrategy(strategy) || (scope !== 'policy' && !isFinancialSource(scope)) ||
      (scope !== 'policy' && strategy !== 'semantic') ||
      (financial && (financial.source !== scope || financial.citations[0].edition !== as_of)) ||
      (citations && (scope !== 'policy' || policyAsOf !== as_of)) ||
      typeof as_of !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(as_of) ||
      typeof revision !== 'string' || !/^[a-f0-9]{64}$/.test(revision) ||
      !count(candidates) || !time(retrieval_ms) || !time(total_ms) || retrieval_ms > total_ms ||
      !Array.isArray(passages) || passages.length > 5 || passages.length > candidates ||
      (financial && financial.retrieved !== passages.length)) return;
  if (strategy === 'keyword') {
    if (embedding_model !== null || vector_store !== null) return;
  } else if (typeof embedding_model !== 'string' || !/^[a-zA-Z0-9._-]{1,80}$/.test(embedding_model) ||
             vector_store !== 'Qdrant') return;
  const rows: RankedPassage[] = [];
  const seen = new Set<number>();
  const policyRefs = citations?.slice() ?? [];
  const financialRefs = financial?.citations.slice() ?? [];
  for (const row of passages) {
    if (!row || typeof row !== 'object') return;
    const { rank, previous_rank, document_id, version, section, page, excerpt, sent, cited } = row;
    if (rank !== rows.length + 1 || typeof document_id !== 'string' || typeof section !== 'string' ||
        typeof version !== 'string' || typeof excerpt !== 'string' || !excerpt.trim() ||
        excerpt.length > 440 || Array.from(excerpt).length > 220 ||
        typeof sent !== 'boolean' || typeof cited !== 'boolean' ||
        (page !== null && (!count(page) || page < 1))) return;
    if (scope === 'policy') {
      if (!/^[A-Z][A-Z0-9-]{0,57}-\d{1,5}$/.test(document_id) || !/^\d+\.\d+$/.test(version) ||
          !/^[1-9]\d*$/.test(section)) return;
      if (cited) {
        const index = policyRefs.findIndex(c => c.document_id === document_id && c.version === version &&
          c.section === section && c.page === page);
        if (index < 0) return;
        policyRefs.splice(index, 1);
      }
    } else {
      if (!sent || version !== as_of || !/^[a-zA-Z0-9.-]{1,80}$/.test(section)) return;
      if (scope === 'historical_manual') {
        if (document_id !== 'VA-26-3' || !page) return;
      } else if (!/^CFPB-1024\.(30|31|40)$/.test(document_id) || page !== null ||
                 section.includes('-Interp-') !== (scope === 'official_interpretation') ||
                 (scope === 'official_interpretation' && !section.startsWith(document_id.slice(-2) + '-'))) return;
      if (cited) {
        const index = financialRefs.findIndex(c => c.document_id === document_id &&
          c.anchor === section && c.page === page && financialExcerpt(c.quote) === excerpt);
        if (index < 0) return;
        financialRefs.splice(index, 1);
      }
    }
    if (strategy === 'hybrid_reranked') {
      if (!count(previous_rank) || !previous_rank || previous_rank > candidates || seen.has(previous_rank)) return;
      seen.add(previous_rank);
    } else if (previous_rank !== null) return;
    rows.push({ rank, previous_rank, document_id, version, section, page, excerpt, sent, cited });
  }
  // Separate policy claims can legitimately cite the same passage.
  if (policyRefs.some(c => !rows.some(r => r.cited && r.document_id === c.document_id &&
      r.version === c.version && r.section === c.section && r.page === c.page))) return;
  if (financialRefs.length) return;
  return { strategy, scope, as_of, revision, embedding_model, vector_store, candidates,
    retrieval_ms, total_ms, passages: rows };
}
