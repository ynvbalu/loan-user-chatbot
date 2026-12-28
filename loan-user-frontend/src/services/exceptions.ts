import type { Checklist, PolicyResult } from './policy';

export type Hold = {
  reference: string; day: string; status: 'Approved' | 'Pending' | 'Declined';
  duration: 'Full day' | 'Half day'; reason: string; page: number;
};

export type Draft = {
  product: string; product_page: number; items: Checklist['items'];
  recommendation: { action: string; missing: string[]; supporting_rule: string };
  sources: Pick<Checklist['clauses'][number], 'document_id' | 'version' | 'section' | 'page'>[];
  day_zero: string | null; counted_days: string[];
  baseline: string | null; excluded_days: string[];
  register: { version: number; file_reference: string; entries: Hold[] } | null;
};

export type ExceptionResult = Omit<PolicyResult,
  'issue' | 'checklist' | 'verified_against_sources' | 'exception_status' | 'hold_version' | 'flag_version' | 'flag_urgent'> & {
  draft: Draft | null;
};

function sameNames(values: unknown, expected: string[]) {
  return Array.isArray(values) && values.length === expected.length &&
    expected.every((name, i) => values[i] === name);
}

// Rebuild both calendars independently, using UTC dates to avoid local time shifts.
function matchesCalendar(report: Checklist, draft: Draft, fileReference: string, version: number) {
  const { register, counted_days: days, excluded_days: excluded } = draft;
  if (!Array.isArray(days) || !Array.isArray(excluded) || days.length !== (report.business_days ?? 0)) return false;
  if (!report.complete_date) return !days.length && !excluded.length && draft.baseline === null && register === null;
  const holds = new Set<string>();
  if (register !== null) {
    if (!fileReference || register?.file_reference !== fileReference || !Number.isSafeInteger(register.version) ||
        register.version < 1 || !Array.isArray(register.entries) || register.entries.length > 100) return false;
    const known = new Map<string, string>();
    let page = 0;
    for (const row of register.entries) {
      if (!row || typeof row.reference !== 'string' || !/^[A-Za-z0-9][A-Za-z0-9_-]{0,31}$/.test(row.reference) ||
          typeof row.reason !== 'string' || !/^[A-Za-z][A-Za-z0-9 ,.'-]{0,59}$/.test(row.reason) ||
          !Number.isInteger(row.page) || row.page < 1 || row.page > 20 || row.page < page || row.page > page + 1 ||
          !['Approved', 'Pending', 'Declined'].includes(row.status) || !['Full day', 'Half day'].includes(row.duration) ||
          typeof row.day !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(row.day) || row.day.startsWith('0000') ||
          !Number.isFinite(Date.parse(row.day)) || new Date(row.day).toISOString().slice(0, 10) !== row.day) return false;
      page = row.page;
      const key = row.reference.toLowerCase();
      const details = [row.day, row.duration, row.status, row.reason].join('|');
      if (known.has(key) && known.get(key) !== details) return false;
      known.set(key, details);
      if (row.status === 'Approved' && row.duration === 'Full day') holds.add(row.day);
    }
  }
  if ((register?.version ?? 0) < version) return false;
  const cursor = new Date(report.complete_date + 'T00:00:00Z');
  const counted: string[] = [], skipped: string[] = [];
  let baseline = '';
  while (counted.length < days.length) {
    cursor.setUTCDate(cursor.getUTCDate() + 1);
    if (cursor.getUTCDay() === 0 || cursor.getUTCDay() === 6) continue;
    const day = cursor.toISOString().slice(0, 10);
    (holds.has(day) ? skipped : counted).push(day);
    if (counted.length + skipped.length === days.length) baseline = day;
  }
  return draft.baseline === baseline && sameNames(days, counted) && sameNames(excluded, skipped);
}

export function readExceptions(value: unknown, policy: PolicyResult, recovering: boolean,
  fileReference = '', applying = false) {
  const report = policy.checklist;
  const data = value as ExceptionResult;
  if (!report || !policy.verified_against_sources || !data ||
      data.extraction_id !== policy.extraction_id || data.validation_id !== policy.validation_id ||
      data.revision !== policy.revision || data.validation?.revision !== policy.revision ||
      !Array.isArray(data.validation.checks) || data.validation.checks.length !== 1 ||
      !Array.isArray(data.decisions) || data.decisions.length !== 2 ||
      data.decisions[0]?.step !== 'exceptions' || data.decisions[0]?.reason !== 'policy_verified' ||
      typeof data.replayed !== 'boolean' || typeof data.transfer_cancelled !== 'boolean' ||
      ![0, 1].includes(data.model_calls) || (recovering && !data.replayed) ||
      (data.replayed && (data.model_calls || data.transfer_cancelled))) return;
  const [check] = data.validation.checks;
  const end = data.decisions[1];
  const draft = data.draft;
  if (!end || check?.worker !== 'exceptions' || check.input_valid !== true ||
      check.output_valid !== !!draft) return;
  if (draft === null) {
    if (!applying && !policy.hold_version && !policy.flag_version && check.count === null &&
        end.step === 'manual_review' && end.reason === 'unverified') return data;
    return;
  }
  if (!draft || (!data.replayed && data.model_calls !== (applying ? 0 : 1)) ||
      (!applying && !data.replayed && draft.register !== null) ||
      (applying && draft.register?.version !== policy.hold_version + 1) ||
      check.count !== report.items.length ||
      draft.product !== report.product || draft.product_page !== report.product_page ||
      draft.day_zero !== report.complete_date || !matchesCalendar(report, draft, fileReference, policy.hold_version) ||
      !Array.isArray(draft.items) || draft.items.length !== report.items.length ||
      !Array.isArray(draft.sources) || draft.sources.length !== report.clauses.length) return;
  for (const [i, item] of report.items.entries()) {
    const actual = draft.items[i];
    if (actual?.name !== item.name || actual.page !== item.page || actual.received !== item.received) return;
  }
  for (const [i, clause] of report.clauses.entries()) {
    const ref = draft.sources[i];
    if (ref?.document_id !== clause.document_id || ref.version !== clause.version ||
        ref.section !== clause.section || ref.page !== clause.page) return;
  }
  const missing = report.items.filter(i => !i.received).map(i => i.name);
  const proposal = draft.recommendation;
  if (!sameNames(proposal?.missing, missing) ||
      proposal.action !== (missing.length ? 'request_receipts' : 'check_documents') ||
      proposal.supporting_rule !== (missing.length ? 'if_missing' : 'all_required') ||
      end.step !== (missing.length ? 'needs_evidence' : 'draft') ||
      end.reason !== (missing.length ? 'missing_items' : 'review_ready')) return;
  return data;
}
