import type { Checklist, PolicyResult } from './policy';

type Draft = {
  product: string; product_page: number; items: Checklist['items'];
  recommendation: { action: string; missing: string[]; supporting_rule: string };
  sources: Pick<Checklist['clauses'][number], 'document_id' | 'version' | 'section' | 'page'>[];
  day_zero: string | null; counted_days: string[];
};

export type ExceptionResult = Omit<PolicyResult, 'issue' | 'checklist' | 'verified_against_sources' | 'exception_status'> & {
  draft: Draft | null;
};

function sameNames(values: unknown, expected: string[]) {
  return Array.isArray(values) && values.length === expected.length &&
    expected.every((name, i) => values[i] === name);
}

// Rebuild the no-hold baseline using calendar dates, independent of local time zones.
function matchesCalendar(report: Checklist, days: string[]) {
  if (!Array.isArray(days) || days.length !== (report.business_days ?? 0)) return false;
  if (!report.complete_date) return days.length === 0;
  const cursor = new Date(report.complete_date + 'T00:00:00Z');
  return days.every(day => {
    do { cursor.setUTCDate(cursor.getUTCDate() + 1); }
    while (cursor.getUTCDay() === 0 || cursor.getUTCDay() === 6);
    return day === cursor.toISOString().slice(0, 10);
  });
}

export function readExceptions(value: unknown, policy: PolicyResult, recovering: boolean) {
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
    if (check.count === null && end.step === 'manual_review' && end.reason === 'unverified') return data;
    return;
  }
  if (!draft || (!data.replayed && data.model_calls !== 1) || check.count !== report.items.length ||
      draft.product !== report.product || draft.product_page !== report.product_page ||
      draft.day_zero !== report.complete_date || !matchesCalendar(report, draft.counted_days) ||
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
