import type { ExtractedField } from './extraction';

export type Answer = { key: string; value: string; evidence_index: number | null; page: number | null };
export type Change = { key: string } & (
  { action: 'select'; evidence_index: number } | { action: 'enter'; value: string } | { action: 'reopen' }
);
export type Answers = {
  extraction_id: string; validation_id: string; revision: number;
  answers: Answer[]; remaining: string[]; transfer_cancelled: boolean; model_calls: number;
  intake: {
    status: 'needs_clarification' | 'needs_evidence' | 'ready_for_policy';
    cited: string[]; needs_evidence: string[];
  };
};

function matchesIntake(data: Answers, fields: ExtractedField[]) {
  // Derive the expected partition independently from the PDF and the checked answers.
  const cited: string[] = [];
  const gaps: string[] = [];
  for (const field of fields) {
    if (data.remaining.includes(field.key)) continue;
    const answer = data.answers.find(a => a.key === field.key);
    if (answer?.page === null || field.invalid_pages.length) gaps.push(field.key);
    else cited.push(field.key);
  }
  const status = data.remaining.length ? 'needs_clarification' : gaps.length ? 'needs_evidence' : 'ready_for_policy';
  const matches = (keys: string[], expected: string[]) => Array.isArray(keys) &&
    keys.length === expected.length && keys.every((k, i) => k === expected[i]);
  return fields.length > 0 && data.intake?.status === status && matches(data.intake.cited, cited) &&
    matches(data.intake.needs_evidence, gaps);
}

export function readAnswers(input: unknown, extraction: string, validation: string, fields: ExtractedField[]) {
  if (!input || typeof input !== 'object') return;
  const data = input as Answers;
  if (data.extraction_id !== extraction || data.validation_id !== validation || data.model_calls !== 0 ||
      typeof data.transfer_cancelled !== 'boolean' || !Number.isSafeInteger(data.revision) ||
      !Array.isArray(data.answers) || !Array.isArray(data.remaining) || data.revision <= data.answers.length) return;
  const open = new Map(fields.filter(f => f.status !== 'supported').map(f => [f.key, f]));
  for (const answer of data.answers) {
    const field = open.get(answer?.key);
    if (!field || typeof answer.value !== 'string' || !answer.value.trim() || answer.value.length > 96) return;
    if (field.status === 'conflict') {
      if (answer.evidence_index === null || !Number.isInteger(answer.evidence_index)) return;
      const proof = field.evidence[answer.evidence_index];
      if (!proof || proof.page !== answer.page || proof.value !== answer.value) return;
    } else if (answer.page !== null || answer.evidence_index !== null) return;
    open.delete(field.key);
  }
  for (const key of data.remaining) if (!open.delete(key)) return;
  if (open.size || !matchesIntake(data, fields)) return;
  return data;
}

function sameAnswer(a: Answer, b: Answer | undefined) {
  return b?.value === a.value && b.page === a.page && b.evidence_index === a.evidence_index;
}

export function matchesReload(before: Answers | undefined, stale: boolean, after: Answers) {
  if (after.transfer_cancelled) return false;
  if (!before || after.revision > before.revision) return true;
  return !stale && after.revision === before.revision && before.answers.length === after.answers.length &&
    before.answers.every(a => sameAnswer(a, after.answers.find(b => b.key === a.key)));
}

// A valid citation alone is insufficient. Saving one question must preserve every other answer.
export function matchesChange(before: Answers, change: Change, after: Answers) {
  const saved = after.answers.find(a => a.key === change.key);
  const prior = before.answers.find(a => a.key === change.key);
  if (change.action === 'reopen') {
    if (!prior || saved) return false;
  } else if (!saved || (change.action === 'select' && saved.evidence_index !== change.evidence_index)) {
    return false;
  }
  const others = before.answers.filter(a => a.key !== change.key);
  if (after.answers.length !== others.length + (saved ? 1 : 0) ||
      !others.every(a => sameAnswer(a, after.answers.find(b => b.key === a.key)))) return false;
  // Re-entering an equivalent value (e.g. 6.50% and 6.5%) is a no-op.
  if (saved && sameAnswer(saved, prior)) {
    return !after.transfer_cancelled && after.revision === before.revision;
  }
  return after.revision === before.revision + 1;
}

export function entryHint(key: string) {
  switch (key) {
    case 'product': return 'Use the loan type, for example Equipment loan.';
    case 'purpose': return 'Describe what the funds will be used for.';
    case 'amount': case 'asset_cost': case 'cash_flow': return 'Enter the number only, for example 48,000.00.';
    case 'currency': return 'Use USD, CAD, EUR, GBP or INR.';
    case 'rate': return 'Include the % sign, for example 6.5% fixed.';
    case 'term': return 'Include months or years, for example 36 months.';
    case 'reference': return 'Use 2–40 letters, digits, hyphens or underscores, including a digit.';
    default: return 'Enter a date such as 2026-12-09.';
  }
}
