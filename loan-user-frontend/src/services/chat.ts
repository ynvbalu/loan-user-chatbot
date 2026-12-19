import { financialLabels, readFinancial, type FinancialEvidence, type FinancialSource } from './financial';

export interface PolicyCitation {
  reference: number;
  document_id: string;
  version: string;
  section: string;
  heading: string;
  page: number | null;
  quote: string;
}

export interface ChatMessage {
  sender: 'user' | 'bot';
  text: string;
  citations?: PolicyCitation[];
  financial?: FinancialEvidence;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

export const strategyLabels = {
  semantic: 'Semantic Search',
  keyword: 'Keyword Search',
  hybrid: 'Hybrid Search',
  hybrid_reranked: 'Hybrid + Reranking',
} as const;

export type SearchStrategy = keyof typeof strategyLabels;

export interface SearchOptions {
  default: SearchStrategy;
  strategies: SearchStrategy[];
}

function isStrategy(value: unknown): value is SearchStrategy {
  return typeof value === 'string' && Object.prototype.hasOwnProperty.call(strategyLabels, value);
}

export function readSearchOptions(value: unknown): SearchOptions | undefined {
  if (!isRecord(value) || !isStrategy(value.default)) return;
  const { strategies } = value;
  if (!Array.isArray(strategies) || strategies.length < 2 ||
      strategies.length > Object.keys(strategyLabels).length || !strategies.every(isStrategy) ||
      new Set(strategies).size !== strategies.length || !strategies.includes(value.default)) return;
  return { default: value.default, strategies };
}

// Treat both the HTTP response and the tab's saved history as untrusted.
// Keep only display fields and never renumber a partial set of citations.
export function readCitations(value: unknown): PolicyCitation[] | undefined {
  if (!Array.isArray(value) || value.length < 1 || value.length > 5) return;
  const citations: PolicyCitation[] = [];
  for (const entry of value) {
    if (!isRecord(entry)) return;
    const { reference, document_id, version, section, heading, page, quote } = entry;
    if (reference !== citations.length + 1 ||
        typeof document_id !== 'string' || !/^[A-Z][A-Z0-9-]*-[0-9]+$/.test(document_id) ||
        typeof version !== 'string' || !/^\d+\.\d+$/.test(version) ||
        typeof section !== 'string' || !/^[1-9]\d*$/.test(section) ||
        typeof heading !== 'string' || !heading.trim() ||
        (page !== null && (typeof page !== 'number' || !Number.isSafeInteger(page) || page < 1)) ||
        typeof quote !== 'string' || !quote.trim() || quote.length > 900) return;
    citations.push({ reference, document_id, version, section, heading, page, quote });
  }
  return citations;
}

export function chatReply(payload: unknown, source?: FinancialSource): ChatMessage {
  if (!isRecord(payload) || typeof payload.message !== 'string' || !payload.message.trim()) {
    throw new Error('Missing chatbot message');
  }
  const text = payload.message.trim();
  if (payload.status === 'SUCCESS' && (source || payload.tool_used === 'search_financial_documents')) {
    const financial = readFinancial(payload.data);
    if (payload.tool_used !== 'search_financial_documents' || !financial || financial.source !== source) {
      return { sender: 'bot', text: 'Could not verify the financial citations.' };
    }
    const label = financialLabels[financial.source] + ' · ' + financial.citations[0].edition + ' edition';
    return { sender: 'bot', text: label, financial };
  }
  if (payload.tool_used !== 'search_loan_policies' || payload.status !== 'SUCCESS' || !isRecord(payload.data)) {
    return { sender: 'bot', text };
  }
  const citations = readCitations(payload.data.citations);
  if (!citations) return { sender: 'bot', text };

  // The API includes a source list for plain-text readers. Replace only the
  // exact matching block, preserving the answer and any current-record checks.
  const sources = citations.map(ref => {
    const page = ref.page === null ? '' : ', page ' + ref.page;
    return '[' + ref.reference + '] ' + ref.document_id + ' v' + ref.version +
      ', section ' + ref.section + ', ' + ref.heading + page;
  }).join('\n');
  const compact = (text + '\n').replace('\n' + sources + '\n', '\n').trim();
  return { sender: 'bot', text: compact, citations };
}
