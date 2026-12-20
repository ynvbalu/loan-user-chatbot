import { financialHeading, readFinancial, type FinancialEvidence, type FinancialSource } from './financial';
import { isStrategy, readRetrieval, strategyLabels, type Retrieval, type SearchStrategy } from './retrieval';
export { strategyLabels, type SearchStrategy } from './retrieval';

export interface PolicyTable {
  headers: string[];
  rows: string[][];
  value_column: number;
}

export interface PolicyCitation {
  reference: number;
  document_id: string;
  version: string;
  section: string;
  heading: string;
  page: number | null;
  quote: string;
  table?: PolicyTable;
}

export interface ChatMessage {
  sender: 'user' | 'bot';
  text: string;
  citations?: PolicyCitation[];
  policyAsOf?: string;
  financial?: FinancialEvidence;
  retrieval?: Retrieval;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

export interface SearchOptions {
  default: SearchStrategy;
  strategies: SearchStrategy[];
}

export function readSearchOptions(value: unknown): SearchOptions | undefined {
  if (!isRecord(value) || !isStrategy(value.default)) return;
  const { strategies } = value;
  if (!Array.isArray(strategies) || strategies.length < 2 ||
      strategies.length > Object.keys(strategyLabels).length || !strategies.every(isStrategy) ||
      new Set(strategies).size !== strategies.length || !strategies.includes(value.default)) return;
  return { default: value.default, strategies };
}

function matchesPdfRows(headers: string[], rows: string[][], quote: string): boolean {
  const lines = quote.split(/\r?\n/);
  if (lines[0] !== headers.join(' ')) return false;
  let index = 1;
  for (const row of rows) {
    // PDF extraction permits a line wrap only within the last cell of a row.
    const prefix = row.slice(0, -1).join(' ') + ' ';
    const first = lines[index++];
    if (!first?.startsWith(prefix) || first.length === prefix.length) return false;
    const last = row[row.length - 1];
    let cell = first.slice(prefix.length);
    while (index < lines.length && last.startsWith(cell + ' ')) cell += ' ' + lines[index++];
    if (cell !== last) return false;
  }
  return index === lines.length;
}

function readTable(value: unknown, quote: string, markdown: boolean): PolicyTable | undefined {
  if (!isRecord(value)) return;
  const { headers, rows, value_column: column } = value;
  const cells = (row: unknown): row is string[] =>
    Array.isArray(row) && row.every(cell => typeof cell === 'string' && cell.trim() && !/[\r\n]/.test(cell));
  if (!cells(headers) || headers.length < 2 || headers.length > 12 ||
      new Set(headers.map(h => h.toLowerCase())).size !== headers.length ||
      !Array.isArray(rows) || !rows.length || rows.length > 40 ||
      !rows.every(row => cells(row) && row.length === headers.length) ||
      typeof column !== 'number' || !Number.isInteger(column) || column < 0 || column >= headers.length ||
      !/\b(maximum|max|limit|ceiling|cap|capacity)\b/i.test(headers[column]) ||
      /\b(example|remaining|free)\b/i.test(headers[column]) ||
      !/^\d/.test(rows[rows.length - 1][column])) return;

  // Accept only a presentation of the existing source text, even after a tab restore.
  const grid = [headers, ...rows];
  if (markdown) {
    const lines = quote.split(/\r?\n/).map(line =>
      line.trim().replace(/^\||\|$/g, '').split(/(?<!\\)\|/).map(cell => cell.trim()));
    const [divider] = lines.splice(1, 1);
    if (!divider || divider.length !== headers.length || !divider.every(cell => /^:?-{3,}:?$/.test(cell)) ||
        JSON.stringify(lines) !== JSON.stringify(grid)) return;
  } else {
    // Flattening the quote loses cell boundaries. A shifted example count
    // could otherwise become the highlighted maximum after a tab restore.
    const keys = headers.filter(h => /^(coverage )?role$/i.test(h));
    if (keys.length !== 1 || !matchesPdfRows(headers, rows, quote)) return;
    const target = rows[rows.length - 1];
    const unmarked = (cell: string) => cell.replace(/(?:\*{1,2}|[†‡]|\[\^?\d{1,3}\])(?=\s|$)/g, '').trim();
    if (!/^(?:senior (?:loan )?officer|loan officer|operations lead)s?$/i.test(unmarked(target[headers.indexOf(keys[0])])) ||
        !/^\d+(?:\s+(?:active )?(?:loans?|files?|assignments?))?$/i.test(unmarked(target[column]))) return;
  }
  return { headers, rows, value_column: column };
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
    const table = readTable(entry.table, quote, page === null);
    citations.push({ reference, document_id, version, section, heading, page, quote, ...(table && { table }) });
  }
  return citations;
}

export function chatReply(payload: unknown, source?: FinancialSource, strategy?: SearchStrategy): ChatMessage {
  if (!isRecord(payload) || typeof payload.message !== 'string' || !payload.message.trim()) {
    throw new Error('Missing chatbot message');
  }
  const text = payload.message.trim();
  const withDetails = (reply: ChatMessage): ChatMessage => {
    if (payload.tool_used !== (source ? 'search_financial_documents' : 'search_loan_policies') ||
        (payload.status !== 'SUCCESS' && payload.status !== (source ? 'MESSAGE' : 'NEEDS_INPUT'))) return reply;
    const details = readRetrieval(payload.retrieval, reply.citations, reply.financial, reply.policyAsOf);
    if (!details || details.scope !== (source ?? 'policy') || details.strategy !== (strategy ?? 'semantic')) return reply;
    return { ...reply, retrieval: details };
  };
  if (payload.status === 'SUCCESS' && (source || payload.tool_used === 'search_financial_documents')) {
    const financial = readFinancial(payload.data);
    if (payload.tool_used !== 'search_financial_documents' || !financial || financial.source !== source) {
      return { sender: 'bot', text: 'Could not verify the financial citations.' };
    }
    return withDetails({ sender: 'bot', text: financialHeading(financial), financial });
  }
  if (payload.tool_used !== 'search_loan_policies' || payload.status !== 'SUCCESS' || !isRecord(payload.data)) {
    return payload.status === 'SUCCESS' ? { sender: 'bot', text } : withDetails({ sender: 'bot', text });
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
  const policyAsOf = typeof payload.data.as_of === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(payload.data.as_of)
    ? payload.data.as_of : undefined;
  return withDetails({ sender: 'bot', text: compact, citations, policyAsOf });
}
