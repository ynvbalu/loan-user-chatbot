import type { Answers } from './clarifications';
import { readDecision, type Decision } from './decisions';
import type { ExtractedField } from './extraction';
import { readPolicy, type PolicyResult } from './policy';
import { readExceptions, type ExceptionResult } from './exceptions';
import { readFlags, validUnassessedReport, type FlagReport, type FlagResult } from './flags';
import { readReferral, requestEvidence } from './referral';

const keys = ['reference', 'product', 'received', 'amount', 'currency', 'rate', 'term'] as const;
type Facts = Record<typeof keys[number], { value: string; page: number }>;
type Action = 'urgent' | 'manual_review' | 'request_receipts' | 'check_flags' | 'check_flag_policy' |
  'check_authority' | 'check_documents';

export type ReviewBrief = {
  brief_id: string; decision: Decision | null; can_request_correction: boolean; awaiting_reviewer: boolean;
  facts: Facts; policy: PolicyResult; review: ExceptionResult | null; flags: FlagResult | null;
  unassessed_report: FlagReport | null; action: Action; model_calls: 0;
};

// A draft is a new read. Verify the bindings and derive the next action from the
// independently checked evidence before showing any part of the response.
export function readBrief(raw: unknown, current: PolicyResult, intake: Answers, fields: ExtractedField[]) {
  const data = raw as ReviewBrief;
  if (!data || data.model_calls !== 0 || intake.intake.status !== 'ready_for_policy') return;
  if (typeof data.brief_id !== 'string' || !/^[a-f0-9]{64}$/.test(data.brief_id) ||
      typeof data.can_request_correction !== 'boolean') return;
  const policy = readPolicy(data.policy, intake, fields, true, !current.issue);
  if (!policy || policy.issue !== current.issue || policy.hold_version !== current.hold_version ||
      policy.flag_version !== current.flag_version || policy.flag_urgent !== current.flag_urgent ||
      policy.exception_status !== current.exception_status) return;
  if (typeof data.awaiting_reviewer !== 'boolean' ||
      (data.decision !== null && (data.awaiting_reviewer || !readDecision(data.decision, data)))) return;
  const request = requestEvidence(fields, intake);
  for (const key of keys) {
    const selected = intake.answers.find(a => a.key === key);
    const index = selected ? selected.evidence_index : 0;
    const expected = key === 'amount' || key === 'currency' ? request[key] :
      fields.find(f => f.key === key)?.evidence[index ?? -1];
    const fact = data.facts?.[key];
    if (!expected || !fact || fact.value !== expected.value || fact.page !== expected.page) return;
  }
  const file = data.facts.reference.value;
  const flags = data.flags;
  if (policy.flag_version && flags === null) {
    if (!validUnassessedReport(data.unassessed_report, policy, file)) return;
  } else if (data.unassessed_report !== null) return;
  if (policy.issue) {
    if (data.review === null && data.flags === null && data.action === 'manual_review') return data;
    return;
  }
  const review = readExceptions(data.review, policy, true, file);
  if (!review || (review.draft?.register?.version ?? 0) !== policy.hold_version) return;
  if (flags !== null && (!readFlags(flags, policy, file, true) || flags.version !== policy.flag_version)) return;
  let action: Action = 'check_documents';
  if (policy.flag_urgent) action = 'urgent';
  else if (!review.draft) action = 'manual_review';
  else if (review.draft.recommendation.missing.length) action = 'request_receipts';
  else if (data.unassessed_report) action = 'check_flag_policy';
  else if (flags && !flags.assessments[flags.version - 1].tier) action = 'check_flags';
  else if (flags && typeof readReferral(flags, request) === 'string') action = 'check_authority';
  if (data.action === action) return data;
}
