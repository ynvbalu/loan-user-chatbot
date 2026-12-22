import type { ExtractedField } from './extraction';

export type Answer = { key: string; value: string; evidence_index: number | null; page: number | null };
export type Change = { key: string } & (
  { action: 'select'; evidence_index: number } | { action: 'enter'; value: string } | { action: 'reopen' }
);
type Answers = {
  extraction_id: string; validation_id: string; revision: number;
  answers: Answer[]; remaining: string[]; transfer_cancelled: boolean; model_calls: number;
};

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
  if (open.size) return;
  return data;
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
