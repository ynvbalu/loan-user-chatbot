import type { ReviewBrief } from './brief';
import { MAX_FLAG_REPORTS, type PolicyResult } from './policy';

export const reasons = {
  verified: 'I checked the evidence and the review date',
  application: 'Application or receipt evidence',
  holds: 'Hold register',
  flags: 'Flag report',
  critical: 'Critical exception',
  policy: 'Policy needs review',
  manual: 'Independent review needed',
};
export type Reason = keyof typeof reasons;
export type Action = 'accept' | 'correct' | 'escalate';
type Binding = Pick<PolicyResult, 'revision' | 'hold_version' | 'flag_version'> & { brief_id: string };
type PauseBinding = Binding & { pause_id: string };
type PauseReceipt = PauseBinding & {
  extraction_id: string; validation_id: string; status: 'awaiting_reviewer';
  replayed: boolean; transfer_cancelled: boolean; model_calls: 0;
};
export type Choice = PauseBinding & {
  decision_id: string; action: Action; reason: Reason; confirmed: true;
};
export type Decision = {
  extraction_id: string; validation_id: string; choice: Choice; recorded_at: string;
  replayed: boolean; transfer_cancelled: boolean; model_calls: 0;
};

export function allowedReasons(brief: ReviewBrief, action: Action): Reason[] {
  const draft = brief.review?.draft;
  if (action === 'accept') return brief.action === 'check_documents' ? ['verified'] : [];
  if (action === 'correct') {
    if (!brief.can_request_correction) return [];
    const list: Reason[] = ['application'];
    if (draft?.day_zero) list.push('holds');
    if (draft && brief.policy.flag_version < MAX_FLAG_REPORTS) list.push('flags');
    return list;
  }
  if (action === 'escalate') return brief.policy.flag_urgent ? ['critical', 'policy', 'manual'] : ['policy', 'manual'];
  return [];
}

export function briefBinding(brief: ReviewBrief): Binding {
  const { revision, hold_version, flag_version } = brief.policy;
  return { brief_id: brief.brief_id, revision, hold_version, flag_version };
}

export function appliesTo(receipt: Decision | PauseReceipt, policy: PolicyResult) {
  const binding = 'choice' in receipt ? receipt.choice : receipt;
  return receipt.extraction_id === policy.extraction_id && receipt.validation_id === policy.validation_id &&
    binding.revision === policy.revision && binding.hold_version === policy.hold_version &&
    binding.flag_version === policy.flag_version;
}

function validId(value: unknown) {
  return typeof value === 'string' && /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(value);
}

export function readPause(raw: unknown, brief: ReviewBrief) {
  const record = raw as PauseReceipt;
  if (record?.status !== 'awaiting_reviewer' || 'choice' in record || 'decision' in record ||
      !validId(record.pause_id) || !appliesTo(record, brief.policy) ||
      record.brief_id !== brief.brief_id || record.model_calls !== 0 || typeof record.replayed !== 'boolean' ||
      typeof record.transfer_cancelled !== 'boolean' || (record.replayed && record.transfer_cancelled)) return;
  return record;
}

// A replay changes the transport flags, never the outcome or when it was recorded.
export function matchesSavedDecision(saved: Decision, reopened: Decision | null) {
  return reopened?.choice.decision_id === saved.choice.decision_id &&
    reopened.choice.pause_id === saved.choice.pause_id &&
    reopened.choice.brief_id === saved.choice.brief_id && reopened.choice.action === saved.choice.action &&
    reopened.choice.reason === saved.choice.reason && reopened.recorded_at === saved.recorded_at;
}

export function readDecision(raw: unknown, brief: ReviewBrief, expected?: Choice) {
  const record = raw as Decision;
  const c = record?.choice;
  if (!c || !appliesTo(record, brief.policy) || c.brief_id !== brief.brief_id || c.confirmed !== true ||
      !validId(c.pause_id) || !validId(c.decision_id) ||
      !allowedReasons(brief, c.action).includes(c.reason) ||
      typeof record.recorded_at !== 'string' || !Number.isFinite(Date.parse(record.recorded_at)) ||
      record.model_calls !== 0 || typeof record.replayed !== 'boolean' || typeof record.transfer_cancelled !== 'boolean' ||
      (record.replayed && record.transfer_cancelled) || (!expected && !record.replayed)) return;
  if (expected && (c.pause_id !== expected.pause_id || c.decision_id !== expected.decision_id || c.action !== expected.action ||
      c.reason !== expected.reason || c.brief_id !== expected.brief_id)) return;
  return record;
}
