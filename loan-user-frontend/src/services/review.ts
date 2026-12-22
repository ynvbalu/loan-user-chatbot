import { chatReply } from './chat';
import type { FinancialSource } from './financial';

export const samples = {
  complete: { name: 'Complete file', description: 'All four items present' },
  missing: { name: 'Missing item', description: 'No cash-flow summary' },
  retry: { name: 'One timeout', description: 'Retry the policy lookup' },
  outage: { name: 'Policy outage', description: 'Both lookups time out' },
};

export type Sample = keyof typeof samples;
export type ReviewStep = {
  node: 'intake' | 'policy' | 'needs_evidence' | 'draft' | 'manual_review';
  detail: string;
};

export function readSamples(value: unknown): Sample[] {
  if (!Array.isArray(value) || new Set(value).size !== value.length ||
      !value.every(key => typeof key === 'string' && Object.prototype.hasOwnProperty.call(samples, key))) return [];
  return value;
}

// A mismatched response must never look like a successful review of this sample.
export function readReview(value: unknown, scenario: Sample, id: string) {
  if (!value || typeof value !== 'object') return;
  const result = value as Record<string, unknown>;
  const steps = result.steps;
  if (result.scenario !== scenario || result.request_id !== id ||
      typeof result.transfer_cancelled !== 'boolean' || !Array.isArray(steps) ||
      steps.length < 2 || steps.length > 4 ||
      !steps.every(step => typeof step?.node === 'string' && !step.node.includes('/') && typeof step.detail === 'string' &&
        step.detail.trim() && step.detail.length <= 240)) return;
  const path = steps.map(step => step.node).join('/');
  const expected = {
    complete: 'intake/policy/draft', missing: 'intake/needs_evidence',
    retry: 'intake/policy/policy/draft', outage: 'intake/policy/policy/manual_review',
  };
  if (path !== expected[scenario] && !/^intake(\/policy){0,2}\/manual_review$/.test(path)) return;
  return { steps: steps as ReviewStep[], transferCancelled: result.transfer_cancelled };
}

export function readEvidence(value: unknown, source: FinancialSource, id: string) {
  if (!value || typeof value !== 'object') return;
  const body = value as Record<string, unknown>;
  const { steps, metadata } = body;
  if (body.request_id !== id || body.financial_source !== source ||
      body.tool_used !== 'search_financial_documents' ||
      typeof body.transfer_cancelled !== 'boolean' || typeof body.replayed !== 'boolean' ||
      !Array.isArray(steps) || steps.length !== 3 || steps[0] !== 'retrieve' || steps[1] !== 'assess' ||
      !metadata || typeof metadata !== 'object') return;
  const { model_calls: calls, latency_ms: ms } = metadata as Record<string, unknown>;
  if (typeof calls !== 'number' || !Number.isSafeInteger(calls) || calls < 0 ||
      typeof ms !== 'number' || !Number.isFinite(ms) || ms < 0) return;
  const reply = chatReply(body, source);
  if (body.status === 'SUCCESS') {
    if (steps[2] !== 'cite' || !reply.financial) return;
  } else if (body.status !== 'MESSAGE' || steps[2] !== 'insufficient' || body.data != null) return;
  return { reply, calls, ms, replayed: body.replayed, cancelled: body.transfer_cancelled };
}
