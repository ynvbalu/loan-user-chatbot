import type { Answers } from './clarifications';
import { documents, type ExtractedField } from './extraction';

export const issues = {
  no_checklist: 'No checklist covers the application date. Check the date and ask a reviewer for the applicable edition.',
  no_timing: 'No timing policy covers the last required receipt. Ask a reviewer to verify the edition.',
  unsupported_product: 'No exact product match in the training checklist. Check the product with a reviewer.',
  unavailable_rules: 'No single verified edition covers this file. Check the application date and training policies.',
  uncertain_receipt: 'A receipt name or date needs review. Check the original entries and the training cutoff.',
  unverified: 'The policy selection could not be verified. Review the policy tables manually.',
};

type Clause = { document_id: string; version: string; page: number; section: string; quote: string; heading: string };
type Item = { name: string; received: string | null; page: number | null };
export type Edition = {
  document_id: string; version: string; status: 'active' | 'archived';
  effective_from: string; effective_until: string | null; review_due: string | null;
};
export type Checklist = {
  application_date: string; application_page: number; checklist_edition: Edition;
  complete_date: string | null; timing_edition: Edition | null;
  product: string; product_page: number; owner: string; items: Item[];
  business_days: number | null; as_of: string; clauses: Clause[];
};
export type PolicyResult = {
  extraction_id: string; validation_id: string; revision: number;
  replayed: boolean; transfer_cancelled: boolean; model_calls: number;
  checklist: Checklist | null; issue: keyof typeof issues | null;
  decisions: { step: string; reason: string }[];
  validation: { revision: number; checks: { worker: string; input_valid: boolean; output_valid: boolean; count: number }[] };
};

function isDay(value: unknown): value is string {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const date = new Date(value + 'T00:00:00Z');
  return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value;
}

function covers(edition: Edition | null, id: string, day: string, cutoff: string) {
  if (!edition || edition.document_id !== id || typeof edition.version !== 'string' ||
      !/^\d+\.\d+$/.test(edition.version) || !isDay(day) || day > cutoff ||
      !isDay(edition.effective_from) || edition.effective_from > day) return false;
  const end = edition.effective_until;
  if (end !== null && (!isDay(end) || day >= end)) return false;
  const archived = end !== null && end <= cutoff;
  if (edition.status !== (archived ? 'archived' : 'active')) return false;
  return edition.review_due === null ? archived :
    isDay(edition.review_due) && edition.review_due > (archived ? day : cutoff);
}

function productRow(quote: string, header: string, product: string) {
  const parts = quote.split('\n' + header + '\n');
  if (parts.length !== 2) return;
  const rows = parts[1].split('\n').filter(line => line.toLowerCase().startsWith(product.toLowerCase() + ' '));
  if (rows.length === 1) return rows[0];
}

function matchesRules(report: Checklist) {
  const [documents, missing, timing, holds] = report.clauses;
  const [first, second, ...extra] = report.items.map(item => item.name);
  const common = 'Every file needs an ' + first + ' and an ' + second + '.';
  const row = productRow(documents.quote, 'Product Additional documents Review owner', report.product);
  const expected = [report.product, extra.join(' and '), report.owner].join(' ');
  if (!documents.quote.toLowerCase().startsWith(common.toLowerCase()) ||
      !row || row.toLowerCase() !== expected.toLowerCase() || !row.endsWith(' ' + report.owner) ||
      !missing.quote.replace(/\s+/g, ' ').includes('request only the missing items')) return false;
  if (report.business_days === null) return true;
  const target = productRow(timing.quote, 'Product Target Clock starts', report.product);
  return target === report.product + ' ' + report.business_days + ' business days Complete file received' &&
    holds.quote.replace(/\s+/g, ' ').includes('A documented hold pauses the clock for each full business day on hold.');
}

export function readPolicy(value: unknown, intake: Answers, fields: ExtractedField[], recovering: boolean) {
  const data = value as PolicyResult;
  if (!data || data.extraction_id !== intake.extraction_id || data.validation_id !== intake.validation_id ||
      data.revision !== intake.revision || data.validation?.revision !== intake.revision ||
      !Array.isArray(data.decisions) || data.decisions.length !== 2 || data.decisions[0]?.step !== 'policy' ||
      data.decisions[0].reason !== 'intake_validated' || !Array.isArray(data.validation.checks) ||
      data.validation.checks.length !== 1 || typeof data.replayed !== 'boolean' ||
      typeof data.transfer_cancelled !== 'boolean' || ![0, 1].includes(data.model_calls) ||
      (recovering && !data.replayed) || (data.replayed && (data.model_calls || data.transfer_cancelled))) return;
  const [check] = data.validation.checks;
  const stop = data.decisions[1];
  const report = data.checklist;
  if (check?.worker !== 'policy' || check.output_valid !== !!report || !stop) return;
  if (report === null) {
    if (typeof data.issue === 'string' && Object.prototype.hasOwnProperty.call(issues, data.issue) &&
        stop.step === 'manual_review' && stop.reason === 'unverified') return data;
    return;
  }
  function source(key: string) {
    const index = intake.answers.find(a => a.key === key)?.evidence_index ?? 0;
    return fields.find(f => f.key === key)?.evidence[index];
  }
  const product = source('product');
  const application = source('received');
  if (!report || data.issue !== null || check.input_valid !== true || (!data.replayed && !data.model_calls) ||
      !product || typeof report.product !== 'string' || report.product.toLowerCase() !== product.value.toLowerCase() ||
      report.product_page !== product.page || typeof report.owner !== 'string' || !/^[A-Za-z]+ desk$/.test(report.owner) ||
      !isDay(report.as_of) || !application || report.application_date !== application.value ||
      report.application_page !== application.page ||
      !covers(report.checklist_edition, 'DOC-012', application.value, report.as_of) ||
      !Array.isArray(report.items) || report.items.length < 3 ||
      report.items.length > documents.length || new Set(report.items.map(i => i?.name)).size !== report.items.length) return;
  for (const item of report.items) {
    if (!item || !documents.includes(item.name)) return;
    const proof = source('item:' + item.name);
    if (item.page !== (proof?.page ?? null) || item.received !== (proof?.value ?? null) ||
        (item.received !== null && (!isDay(item.received) || item.received > report.as_of))) return;
  }
  const complete = report.items.every(item => item.received);
  if (complete) {
    const last = report.items.map(item => item.received ?? '').sort().pop();
    if (!last || last < application.value || last !== report.complete_date ||
        !covers(report.timing_edition, 'SLA-009', last, report.as_of)) return;
  } else if (report.complete_date !== null || report.timing_edition !== null) return;
  if (stop.step !== (complete ? 'cite' : 'needs_evidence') ||
      stop.reason !== (complete ? 'checklist_ready' : 'incomplete_checklist') ||
      (complete ? !Number.isInteger(report.business_days) || (report.business_days ?? 0) < 1 : report.business_days !== null) ||
      !Array.isArray(report.clauses) || report.clauses.length !== (complete ? 4 : 2) ||
      check.count !== report.clauses.length) return;
  for (const [i, c] of report.clauses.entries()) {
    const edition = i < 2 ? report.checklist_edition : report.timing_edition;
    const compact = i >= 2 && edition?.version === '1.0';
    if (!c || !edition || c.document_id !== edition.document_id || c.version !== edition.version ||
        c.section !== String(i % 2 + 1) || c.page !== (compact ? 1 : i % 2 + 2) || typeof c.heading !== 'string' ||
        typeof c.quote !== 'string' || c.quote.length < 12 || c.quote.length > 900) return;
  }
  if (matchesRules(report)) return data;
}
