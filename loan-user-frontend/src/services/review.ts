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

const stepNames = {
  retrieve: 'Retrieve', assess: 'Assess', cite: 'Cite evidence',
  insufficient: 'Insufficient evidence', manual_review: 'Manual review needed',
};
type PublicStep = keyof typeof stepNames;

const explanations = {
  source_selected: 'Search only the edition you selected.',
  passages_found: 'Check the retrieved passages against your question.',
  verified: 'Show the extracts that passed the evidence and source checks.',
  unsupported: 'The passages did not support the full question. No citation was issued.',
  no_passages: 'The search returned no passages, so the model check was skipped.',
  unverified: 'The evidence selection could not be verified.',
  call_limit: 'The review reached its call limit.',
  step_limit: 'The review reached its step limit.',
  no_progress: 'The last step returned no new result.',
  invalid_transition: 'The next step was not allowed for this review.',
};

function readPath(steps: unknown, supervisor: unknown) {
  if (!Array.isArray(steps) || !steps.length || steps.length > 3 ||
      !steps.every(step => typeof step === 'string' && Object.prototype.hasOwnProperty.call(stepNames, step))) return;
  const path = steps as PublicStep[];
  const end = path[path.length - 1];
  const assessed = path.length === 3;
  if ((path.length > 1 && path[0] !== 'retrieve') || (assessed && path[1] !== 'assess') ||
      !['cite', 'insufficient', 'manual_review'].includes(end) ||
      (end === 'cite' && !assessed) || (path.length === 1 && end !== 'manual_review')) return;
  const labels = path.map(step => stepNames[step]);
  // Older servers only reported the two three-step paths. Never infer their reasons.
  if (supervisor === undefined && assessed && end !== 'manual_review') return { labels, end };
  if (!Array.isArray(supervisor) || supervisor.length !== path.length) return;
  const reasons = [];
  for (const [index, step] of path.entries()) {
    const decision = supervisor[index];
    const reason = decision?.reason;
    const allowed = {
      retrieve: ['source_selected'], assess: ['passages_found'], cite: ['verified'],
      insufficient: [assessed ? 'unsupported' : 'no_passages'],
      manual_review: ['step_limit', 'invalid_transition', ...(assessed ? ['unverified'] : ['call_limit']),
        ...(index > 0 ? ['no_progress'] : [])],
    };
    if (decision?.step !== step || !allowed[step].includes(reason)) return;
    reasons.push(explanations[reason as keyof typeof explanations]);
  }
  return { labels, end, reasons };
}

export function readEvidence(value: unknown, source: FinancialSource, id: string) {
  if (!value || typeof value !== 'object') return;
  const body = value as Record<string, unknown>;
  const { steps, metadata } = body;
  if (body.request_id !== id || body.financial_source !== source ||
      body.tool_used !== 'search_financial_documents' ||
      typeof body.transfer_cancelled !== 'boolean' || typeof body.replayed !== 'boolean' ||
      !metadata || typeof metadata !== 'object') return;
  const path = readPath(steps, body.supervisor);
  if (!path) return;
  const { model_calls: calls, latency_ms: ms } = metadata as Record<string, unknown>;
  if (typeof calls !== 'number' || !Number.isSafeInteger(calls) || calls < 0 || calls > 1 ||
      ((body.replayed || path.labels.length < 3) && calls !== 0) ||
      typeof ms !== 'number' || !Number.isFinite(ms) || ms < 0) return;
  const reply = chatReply(body, source);
  if (body.status === 'SUCCESS') {
    if (path.end !== 'cite' || !reply.financial) return;
  } else {
    if (body.status !== 'MESSAGE' || path.end === 'cite' || body.data != null) return;
    reply.text = path.end === 'manual_review'
      ? 'Check the selected source manually. No case was submitted.'
      : 'Which section or event should I check? Narrow the question or choose another source.';
  }
  return { reply, path, calls, ms, replayed: body.replayed, cancelled: body.transfer_cancelled };
}
