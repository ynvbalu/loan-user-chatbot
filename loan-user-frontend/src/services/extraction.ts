// The UI renders only verified application fields. No provider text or external links.
const titles = {
  product: 'Product', amount: 'Requested amount', currency: 'Currency', rate: 'Annual rate',
  term: 'Loan term', received: 'Application received', reference: 'File reference',
  cash_flow: 'Net operating cash flow', document_date: 'Document received',
  purpose: 'Loan purpose', asset_cost: 'Purchase price',
};
const core = ['product', 'amount', 'currency', 'rate', 'term', 'received', 'reference'];
export const documents = ['Application form', 'Business profile', 'Income summary', 'Cash-flow summary',
  'Property summary', 'Valuation', 'Expense summary'];

type Proof = { page: number; value: string; quote: string };
export type ExtractedField = {
  key: string; title: string; status: 'conflict' | 'verify' | 'supported' | 'missing';
  evidence: Proof[]; invalid_pages: number[];
};
type Receipt = {
  request_id: string; validation_id: string; byte_count: number; pages: number;
  fields: ExtractedField[]; decisions: { step: string; reason: string }[];
  validation: { revision: number; checks: { worker: string; input_valid: boolean; output_valid: boolean }[] };
  model_calls: number; replayed: boolean; transfer_cancelled: boolean;
};

export function readExtraction(input: unknown, id: string, validation: string, size: number, pages: number,
  recovery: boolean) {
  if (!input || typeof input !== 'object') return;
  const data = input as Receipt;
  if (data.request_id !== id || data.validation_id !== validation || data.byte_count !== size ||
      data.pages !== pages || data.replayed !== recovery || typeof data.transfer_cancelled !== 'boolean' ||
      ![0, 1].includes(data.model_calls) || (recovery && data.model_calls !== 0) ||
      !Array.isArray(data.fields) || !Array.isArray(data.decisions) || data.decisions.length !== 2 ||
      data.decisions[0]?.step !== 'extract' || data.decisions[0].reason !== 'application_validated' ||
      data.validation?.revision !== 1 || !Array.isArray(data.validation.checks) ||
      data.validation.checks.length !== 1) return;
  const check = data.validation.checks[0];
  if (check?.worker !== 'extract' || typeof check.input_valid !== 'boolean' ||
      check.output_valid !== (data.fields.length > 0)) return;
  const stop = data.decisions[1];
  if (!stop) return;
  const fields: ExtractedField[] = [];
  const seen = new Set<string>();
  const validPage = (n: number) => Number.isInteger(n) && n >= 1 && n <= pages;
  const text = (s: string, max: number) => typeof s === 'string' && s.trim() && s.length <= max;
  for (const field of data.fields) {
    if (!field || typeof field.key !== 'string' || seen.has(field.key)) return;
    const key = field.key;
    const title = Object.prototype.hasOwnProperty.call(titles, key) ? titles[key as keyof typeof titles]
      : key.startsWith('item:') && documents.includes(key.slice(5)) ? key.slice(5) : undefined;
    if (!title || !Array.isArray(field.evidence) || field.evidence.length > 48 ||
        !Array.isArray(field.invalid_pages) || !field.invalid_pages.every(validPage) ||
        field.evidence.some(p => !p || !validPage(p.page) || !text(p.value, 96) || !text(p.quote, 200))) return;
    const count = new Set(field.evidence.map(p => p.value)).size;
    const status = count > 1 ? 'conflict' : field.invalid_pages.length ? 'verify' : count ? 'supported' : 'missing';
    if (field.status !== status) return;
    seen.add(key);
    fields.push({ ...field, title });
  }
  if (fields.length) {
    if (!check.input_valid || core.some(key => !seen.has(key)) || (!recovery && data.model_calls !== 1)) return;
    const complete = fields.every(f => f.status === 'supported');
    if (stop.step !== (complete ? 'show_fields' : 'needs_evidence') ||
        stop.reason !== (complete ? 'fields_ready' : 'fields_incomplete')) return;
  } else if (stop.step !== 'manual_review' || stop.reason !== 'unverified') return;
  return { id, fields, calls: data.model_calls, cancelled: data.transfer_cancelled,
    replayed: data.replayed, attempted: check.input_valid };
}
