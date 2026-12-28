import type { Answers } from './clarifications';
import type { ExtractedField } from './extraction';
import type { FlagResult } from './flags';
import { verifiedEdition, type Clause, type Edition } from './policy';
import sources from './policySources.json';

const roles = ['Loan officer', 'Senior loan officer', 'Credit manager', 'Credit committee'] as const;
type Role = typeof roles[number];
type Tier = 'Standard' | 'Elevated' | 'High';
type Referral = {
  amount: string; amount_page: number; currency: 'USD'; currency_page: number; tier: Tier;
  amount_role: Role; tier_role: Role; role: Role; basis: 'amount' | 'tier' | 'both';
  edition: Edition; clauses: Clause[];
};

export function requestEvidence(fields: ExtractedField[], intake: Answers) {
  function selected(key: string) {
    const field = fields.find(f => f.key === key);
    const answer = intake.answers.find(a => a.key === key);
    const index = answer ? answer.evidence_index : 0;
    if (!field || index === null || field.invalid_pages.length || !intake.intake.cited.includes(key)) return;
    return field.evidence[index];
  }
  const amount = selected('amount');
  const currency = selected('currency');
  if (!amount || !currency || intake.answers.some(a => a.key === 'amount')) return { amount, currency };

  // Currency facts from a qualified amount share its exact quote and page.
  // Match those receipts without guessing the unit from surrounding text.
  const amounts = fields.find(f => f.key === 'amount')!.evidence;
  const units = fields.find(f => f.key === 'currency')!.evidence;
  const paired = (p: typeof amount, unit: typeof currency) => p.page === unit.page && p.quote === unit.quote;
  const chosen = amounts.find(p => paired(p, currency)) ??
    amounts.find(p => units.some(u => u.value === currency.value && paired(p, u)));
  return { amount: chosen ?? amount, currency };
}
export type RequestEvidence = ReturnType<typeof requestEvidence>;

export const unavailable = {
  tier_required: 'Confirm the critical status and open flag count before choosing a role.',
  amount_required: 'Verify the full positive request amount and currency against the application.',
  usd_required: 'The training matrix covers USD only. Ask a reviewer to check the currency.',
  matrix_unverified: 'Check the applicable AUTH-007 matrix with the policy owner.',
  unverified: 'Recheck the application and the cited review limits with a person.',
};

// Validate the suggestion separately. A bad matrix must not erase a critical alert.
export function readReferral(result: FlagResult, request: RequestEvidence): Referral | keyof typeof unavailable {
  const { amount, currency } = request;
  const current = result.assessments[result.version - 1];
  const tier = current.tier;
  if (!tier) return 'tier_required';
  if (!amount || !currency || !/^(?:0|[1-9][0-9]{0,2}(?:,[0-9]{3}){0,4})\.[0-9]{2}$/.test(amount.value) ||
      amount.value === '0.00') return 'amount_required';
  if (currency.value !== 'USD') return 'usd_required';
  if (result.referral === 'matrix_unverified' || result.referral === 'usd_required' ||
      result.referral === 'amount_required') return result.referral;
  const r = result.referral as Referral;
  if (!r || r.tier !== tier || r.amount !== amount.value || r.amount_page !== amount.page ||
      r.currency !== currency.value || r.currency_page !== currency.page ||
      !Array.isArray(r.clauses) || r.clauses.length !== 3) return 'unverified';
  const ref = verifiedEdition(r.edition, 'AUTH-007', current.report.assessed);
  if (!ref || ref.version !== '1.0') return 'matrix_unverified';
  const sections = ['1', '2', '3'] as const;
  if (!sections.every((s, i) => {
    const clause = r.clauses[i];
    return clause?.document_id === ref.document_id && clause.version === ref.version &&
      clause.section === s && clause.page === ref.section_pages[s] && clause.heading === ref.sections[s] &&
      clause.quote === sources['AUTH-007@1.0'][s];
  })) return 'matrix_unverified';

  // The approved v1.0 limits in cents. Compare exact integers even above Number.MAX_SAFE_INTEGER.
  const cents = BigInt(amount.value.replace(/[,.]/g, ''));
  const band = cents <= 10000000n ? 0 : cents <= 35000000n ? 1 : cents <= 75000000n ? 2 : 3;
  const floor = { Standard: 0, Elevated: 1, High: 3 }[tier];
  const basis = band === floor ? 'both' : band > floor ? 'amount' : 'tier';
  if (r.amount_role !== roles[band] || r.tier_role !== roles[floor] ||
      r.role !== roles[Math.max(band, floor)] || r.basis !== basis) return 'unverified';
  return r;
}
