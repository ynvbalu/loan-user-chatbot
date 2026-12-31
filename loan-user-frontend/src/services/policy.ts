import type { Answers } from './clarifications';
import { documents, type ExtractedField } from './extraction';
import policySources from './policySources.json';

export const MAX_FLAG_REPORTS = 10;

// Reviewed public text, generated independently of the current API response.
const quotes: Record<string, Record<string, string>> = policySources;

export const issues = {
  no_checklist: 'No checklist covers the application date. Check the date and ask a reviewer for the applicable edition.',
  no_timing: 'No timing policy covers the last required receipt. Ask a reviewer to verify the edition.',
  unsupported_product: 'No exact product match in the training checklist. Check the product with a reviewer.',
  unavailable_rules: 'No single verified edition covers this file. Check the application date and training policies.',
  overlapping_editions: 'Policy dates overlap. Ask the policy owner to confirm which edition applies and correct the date ranges before review.',
  conflicting_rules: 'The policy contains competing rows or sections. Ask the policy owner to confirm a single rule for this product before review.',
  uncertain_receipt: 'A receipt name or date needs review. Check the original entries and the training cutoff.',
  unverified: 'The policy selection could not be verified. Review the policy tables manually.',
};

export type Clause = { document_id: string; version: string; page: number; section: string; quote: string; heading: string };
type Item = { name: string; received: string | null; page: number | null };
export type Edition = {
  document_id: string; version: string; status: 'active' | 'archived';
  effective_from: string; effective_until: string | null; review_due: string | null;
};
declare const __POLICY_LIBRARY__: {
  as_of: string;
  editions: (Edition & { sections: Record<string, string>; section_pages: Record<string, number> })[];
};
const library = __POLICY_LIBRARY__;
export type Checklist = {
  application_date: string; application_page: number; checklist_edition: Edition;
  complete_date: string | null; timing_edition: Edition | null;
  product: string; product_page: number; owner: string; items: Item[];
  business_days: number | null; as_of: string; clauses: Clause[];
  rules: Record<string, string>;
  earlier_targets: { edition: Edition; clause: Clause; business_days: number }[];
};
export type PolicyResult = {
  verified_against_sources: boolean;
  exception_status: 'saved' | 'unavailable' | null;
  hold_version: number;
  flag_version: number;
  flag_urgent: boolean;
  extraction_id: string; validation_id: string; revision: number;
  replayed: boolean; transfer_cancelled: boolean; model_calls: number;
  checklist: Checklist | null; issue: keyof typeof issues | null;
  decisions: { step: string; reason: string }[];
  validation: { revision: number; checks: { worker: string; input_valid: boolean; output_valid: boolean; count: number | null }[] };
};

export function isDay(value: unknown): value is string {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value) || value.startsWith('0000-')) return false;
  const date = new Date(value + 'T00:00:00Z');
  return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value;
}

export function verifiedEdition(edition: Edition | null, id: string, day: string) {
  if (!edition || edition.document_id !== id || !isDay(day) || day > library.as_of) return;
  const matches = library.editions.filter(ref => ref.document_id === id &&
    ref.effective_from <= day && (!ref.effective_until || day < ref.effective_until));
  if (matches.length !== 1) return;
  const ref = matches[0];
  const archived = ref.effective_until !== null && ref.effective_until <= library.as_of;
  if (ref.status !== (archived ? 'archived' : 'active') ||
      (ref.review_due === null ? !archived : ref.review_due <= (archived ? day : library.as_of))) return;
  if (edition.version === ref.version && edition.status === ref.status &&
      edition.effective_from === ref.effective_from && edition.effective_until === ref.effective_until &&
      edition.review_due === ref.review_due) return ref;
}

function productRow(quote: string, header: string, product: string) {
  const parts = quote.split('\n' + header + '\n');
  if (parts.length !== 2) return null;
  // Match product names across PDF spacing variations, but keep the original
  // row for exact rule checks. Only a missing product can be skipped in history.
  const prefix = product.toLowerCase() + ' ';
  const rows = parts[1].split('\n').filter(line =>
    line.trim().replace(/\s+/g, ' ').toLowerCase().startsWith(prefix));
  if (rows.length > 1) return null;
  return rows[0];
}

// Rebuild the comparison from the reviewed browser sources. The API cannot omit
// a different historical target or add a row belonging to a different product.
function matchesHistory(report: Checklist) {
  const earlier = report.earlier_targets;
  const selected = report.timing_edition;
  if (!Array.isArray(earlier)) return false;
  if (!selected) return earlier.length === 0;
  const sources = library.editions.filter(e => e.document_id === 'SLA-009' && e.status === 'archived' &&
    e.effective_from < selected.effective_from).sort((a, b) => b.effective_from.localeCompare(a.effective_from));
  let index = 0;
  for (const ref of sources) {
    if (!ref.effective_until || ref.effective_until > selected.effective_from ||
        !verifiedEdition(ref, 'SLA-009', ref.effective_from)) return false;
    const quote = quotes['SLA-009@' + ref.version]?.['1'];
    if (!quote) return false;
    const row = productRow(quote, 'Product Target Clock starts', report.product);
    if (row === null) return false;
    if (row === undefined || row === report.rules.target_row) continue;
    const other = earlier[index++];
    const clause = other?.clause;
    if (!clause || verifiedEdition(other.edition, 'SLA-009', ref.effective_from) !== ref ||
        clause.document_id !== 'SLA-009' || clause.version !== ref.version || clause.section !== '1' ||
        clause.page !== ref.section_pages['1'] || clause.heading !== ref.sections['1'] || clause.quote !== quote ||
        !Number.isInteger(other.business_days) || other.business_days < 1 || other.business_days > 365 ||
        other.business_days === report.business_days ||
        row !== report.product + ' ' + other.business_days + ' business days Complete file received') return false;
  }
  return index === earlier.length;
}

function matchesRules(report: Checklist) {
  const [documents, missing, timing, holds] = report.clauses;
  const [first, second, ...extra] = report.items.map(item => item.name);
  const common = 'Every file needs an ' + first + ' and an ' + second + '.';
  const row = productRow(documents.quote, 'Product Additional documents Review owner', report.product);
  const expected = [report.product, extra.join(' and '), report.owner].join(' ');
  if (!documents.quote.toLowerCase().startsWith(common.toLowerCase()) ||
      !row || row.toLowerCase() !== expected.toLowerCase() || !row.endsWith(' ' + report.owner)) return false;
  const rules = report.rules;
  if (!rules || typeof rules !== 'object' || rules.document_row !== row) return false;
  // Match a whole sentence in its verified section. A substring can omit a qualification.
  function supported(key: string, source: Clause, sentence: string) {
    const sentences = source.quote.replace(/\s+/g, ' ').split(/(?<=\.) /);
    return rules[key] === sentence && sentences.filter(s => s === sentence).length === 1;
  }
  if (!supported('all_required', documents, 'All listed items are required.') ||
      !supported('if_missing', missing,
        'Mark the file incomplete and request only the missing items from the sample file owner.')) return false;
  if (report.business_days === null) return Object.keys(rules).length === 3;
  const target = productRow(timing.quote, 'Product Target Clock starts', report.product);
  return Object.keys(rules).length === 10 && rules.target_row === target &&
    target === report.product + ' ' + report.business_days + ' business days Complete file received' &&
    supported('day_zero', timing, 'The intake day is day zero.') &&
    supported('count_forward', timing, 'Each following business day counts as one day.') &&
    supported('weekdays', holds, 'Count Monday through Friday.') &&
    supported('holiday_calendar', holds, 'This exercise has no holiday calendar.') &&
    supported('pause', holds, 'A documented hold pauses the clock for each full business day on hold.') &&
    supported('resume', holds, 'Retain days already counted when work resumes.');
}

export function readPolicy(value: unknown, intake: Answers, fields: ExtractedField[], recovering: boolean,
  verifying = false) {
  const data = value as PolicyResult;
  if (!data || data.extraction_id !== intake.extraction_id || data.validation_id !== intake.validation_id ||
      data.revision !== intake.revision || data.validation?.revision !== intake.revision ||
      !Array.isArray(data.decisions) || data.decisions.length !== 2 || data.decisions[0]?.step !== 'policy' ||
      data.decisions[0].reason !== 'intake_validated' || !Array.isArray(data.validation.checks) ||
      data.validation.checks.length !== 1 || typeof data.replayed !== 'boolean' ||
      typeof data.transfer_cancelled !== 'boolean' || ![0, 1].includes(data.model_calls) ||
      data.verified_against_sources !== verifying || (verifying && !data.checklist) ||
      !Number.isSafeInteger(data.hold_version) || data.hold_version < 0 ||
      !Number.isSafeInteger(data.flag_version) || data.flag_version < 0 || data.flag_version > MAX_FLAG_REPORTS ||
      typeof data.flag_urgent !== 'boolean' || (data.flag_urgent && !data.flag_version) ||
      ((data.hold_version > 0 || data.flag_version > 0) && data.exception_status !== 'saved') ||
      (data.exception_status !== null && (!verifying ||
        (data.exception_status !== 'saved' && data.exception_status !== 'unavailable'))) ||
      ((recovering || verifying) && !data.replayed) ||
      (data.replayed && (data.model_calls || data.transfer_cancelled))) return;
  const [check] = data.validation.checks;
  const stop = data.decisions[1];
  const report = data.checklist;
  if (check?.worker !== 'policy' || check.output_valid !== !!report || !stop) return;
  if (report === null) {
    if ((data.issue === 'overlapping_editions' || data.issue === 'conflicting_rules') &&
        (data.model_calls || check.input_valid !== false || check.count !== null)) return;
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
      report.as_of !== library.as_of || !application || report.application_date !== application.value ||
      report.application_page !== application.page ||
      !Array.isArray(report.items) || report.items.length < 3 ||
      report.items.length > documents.length || new Set(report.items.map(i => i?.name)).size !== report.items.length) return;
  for (const item of report.items) {
    if (!item || !documents.includes(item.name)) return;
    const proof = source('item:' + item.name);
    if (item.page !== (proof?.page ?? null) || item.received !== (proof?.value ?? null) ||
        (item.received !== null && (!isDay(item.received) || item.received > report.as_of))) return;
  }
  const checklist = verifiedEdition(report.checklist_edition, 'DOC-012', application.value);
  if (!checklist) return;
  const complete = report.items.every(item => item.received);
  const timing = report.complete_date ? verifiedEdition(report.timing_edition, 'SLA-009', report.complete_date) : undefined;
  if (complete) {
    const last = report.items.map(item => item.received ?? '').sort().pop();
    if (!last || last < application.value || last !== report.complete_date || !timing) return;
  } else if (report.complete_date !== null || report.timing_edition !== null) return;
  if (stop.step !== (complete ? 'cite' : 'needs_evidence') ||
      stop.reason !== (complete ? 'checklist_ready' : 'incomplete_checklist') ||
      (complete ? !Number.isInteger(report.business_days) || (report.business_days ?? 0) < 1 : report.business_days !== null) ||
      !Array.isArray(report.clauses) || report.clauses.length !== (complete ? 4 : 2) ||
      check.count !== report.clauses.length) return;
  for (const [i, c] of report.clauses.entries()) {
    const edition = i < 2 ? checklist : timing;
    if (!c || !edition || c.document_id !== edition.document_id || c.version !== edition.version ||
        c.section !== String(i % 2 + 1) || c.page !== edition.section_pages[c.section] ||
        c.heading !== edition.sections[c.section] ||
        typeof c.quote !== 'string' || c.quote !== quotes[c.document_id + '@' + c.version]?.[c.section]) return;
  }
  if (matchesRules(report) && matchesHistory(report)) return data;
}
