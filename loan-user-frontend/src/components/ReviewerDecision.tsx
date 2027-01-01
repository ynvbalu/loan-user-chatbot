import { useEffect, useRef, useState } from 'react';
import { Alert, Box, Button, FormControlLabel, Radio, RadioGroup, Stack, Typography } from '@mui/material';
import type { ReviewBrief } from '../services/brief';
import { allowedReasons, briefBinding, readDecision, reasons, type Action, type Choice, type Decision, type Reason } from '../services/decisions';

const actions = {
  accept: ['Accept brief', 'Confirm acceptance', 'Brief accepted'],
  correct: ['Request correction', 'Confirm correction', 'Correction requested'],
  escalate: ['Escalate', 'Confirm escalation', 'Escalation recorded'],
};
const followUp = {
  application: 'Check the cited fields or upload a corrected application and review it again.',
  holds: 'Close the brief and supply the corrected hold register. Reopen the updated brief.',
  flags: 'Close the brief and supply the corrected flag report. Reopen the updated brief.',
};

export function DecisionStatus({ decision }: { decision: Decision }) {
  const { action, reason } = decision.choice;
  const message = action === 'accept' ? 'Review closed. The loan is unchanged.' :
    action === 'escalate' ? 'Review closed for manual follow-up. Contact a reviewer yourself. No notification was sent.' :
      followUp[reason as keyof typeof followUp];
  return <Alert role="status" severity={action === 'accept' ? 'success' : 'warning'}>
    <strong>{actions[action][2]}</strong> · {reasons[reason]}
    <div>{message}</div>
    <Typography variant="caption">Review resumed · This session only · {new Date(decision.recorded_at).toLocaleString()}</Typography>
  </Alert>;
}

type Props = {
  brief: ReviewBrief; url: string; sessionId: string; saving: boolean;
  onBusy: (value: boolean) => void; onBack: () => void;
  onSaved: (decision: Decision) => void; onInvalid: () => void;
};

export function ReviewerDecision({ brief, sessionId, url, saving, onBusy, onBack, onSaved, onInvalid }: Props) {
  const [action, setAction] = useState<Action>();
  const [reason, setReason] = useState<Reason>();
  const [retry, setRetry] = useState<Choice>();
  const active = useRef<AbortController | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const policy = brief.policy;
  const canAccept = brief.action === 'check_documents';
  useEffect(() => {
    heading.current?.focus();
    return () => { active.current?.abort(); active.current = null; };
  }, []);

  async function confirm() {
    if (!brief.awaiting_reviewer || active.current || saving || !action || !reason || !allowedReasons(brief, action).includes(reason)) return;
    const choice: Choice = retry ?? {
      ...briefBinding(brief), decision_id: crypto.randomUUID(), action, reason, confirmed: true,
    };
    const controller = new AbortController();
    active.current = controller;
    const timer = window.setTimeout(() => controller.abort(), 30000);
    onBusy(true);
    try {
      const response = await fetch(url + '/brief/decision', {
        method: 'POST', signal: controller.signal, cache: 'no-store', redirect: 'error',
        headers: { 'Content-Type': 'application/json', 'X-Review-Session': sessionId,
          'X-Review-Request': policy.extraction_id, 'X-Validation-Request': policy.validation_id },
        body: JSON.stringify(choice),
      });
      if (active.current !== controller) return;
      if ([409, 410, 412, 422, 503, 504].includes(response.status)) return onInvalid();
      const result = response.ok && readDecision(await response.json(), brief, choice);
      if (!result) throw new Error();
      if (active.current === controller) onSaved(result);
    } catch {
      if (active.current === controller) setRetry(choice);
    } finally {
      window.clearTimeout(timer);
      if (active.current === controller) {
        active.current = null;
        onBusy(false);
      }
    }
  }

  return <Stack spacing={1.5}>
    <Typography ref={heading} tabIndex={-1} component="h3" variant="h6">Reviewer decision</Typography>
    {brief.awaiting_reviewer && !retry && !saving && <Alert severity="info" role="status">
      <strong>LangGraph paused</strong> · Waiting for your decision.
      {' '}You can close the brief and return in this session. Only a confirmed choice continues the review.
    </Alert>}
    <Box sx={{ p: 1.5, bgcolor: 'action.hover', borderRadius: 1.5 }}>
      <Typography variant="body2" sx={{ fontWeight: 600 }}>
        {brief.facts.product.value} · {brief.facts.currency.value} {brief.facts.amount.value}
      </Typography>
      <Typography variant="body2">{brief.review?.draft?.counted_days.length ?
        'First review · ' + brief.review.draft.counted_days.slice(-1)[0] : 'Review date withheld'}</Typography>
    </Box>
    {!canAccept && <Alert severity={policy.flag_urgent ? 'error' : 'warning'}>
      {policy.flag_urgent ? 'Immediate human attention required.' : 'The evidence still needs review.'}
      {' '}Acceptance is unavailable. {brief.can_request_correction ? 'Request a correction or escalate.' : 'Escalate for manual review.'}
    </Alert>}
    {!brief.can_request_correction && <Alert severity="info">
      This review has one decision left. Further corrections require a new review.
    </Alert>}
    <RadioGroup aria-label="Reviewer decision" value={action ?? ''} onChange={(_, value) => {
      setAction(value as Action);
      setReason(value === 'accept' ? 'verified' : undefined);
    }}>
      {(Object.keys(actions) as Action[]).map(key => <FormControlLabel key={key} value={key}
        control={<Radio size="small" />} label={actions[key][0]}
        disabled={saving || !!retry || !allowedReasons(brief, key).length} />)}
    </RadioGroup>
    {action && action !== 'accept' && <Box component="label" sx={{ typography: 'body2', fontWeight: 600 }}>
      {action === 'correct' ? 'What needs correction?' : 'Reason for escalation'}
      <Box component="select" aria-label="Decision reason" disabled={saving || !!retry} value={reason ?? ''}
        onChange={event => setReason(event.target.value as Reason)}
        sx={{ display: 'block', backgroundColor: 'background.paper', color: 'text.primary', mt: 0.75,
          border: 1, borderColor: 'divider', p: 1, borderRadius: 1, width: '100%', font: 'inherit' }}>
        <option value="">Choose a reason</option>
        {allowedReasons(brief, action).map(key => <option key={key} value={key}>{reasons[key]}</option>)}
      </Box>
    </Box>}
    <Typography variant="body2">
      {action === 'accept' ? 'Confirm you checked the evidence and date. Acceptance closes this review only.' :
        action === 'correct' ? 'The brief stays open until you supply corrected evidence.' :
        action === 'escalate' ? 'Record a local handoff and close this review. You must contact a reviewer yourself.' :
        'Choose how to handle this version of the brief.'}
    </Typography>
    <Typography variant="caption" color="text.secondary">
      This session only · No loan approval or notification. Saving clears a pending transfer.
    </Typography>
    {retry && <Alert severity="warning">Could not confirm the result. Retry this same decision or reopen the brief to check it.</Alert>}
    <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap' }}>
      {!retry && <Button onClick={onBack} disabled={saving}>Back to brief</Button>}
      <Button variant="contained" disableElevation disabled={saving || !reason} onClick={confirm}>
        {saving ? 'Saving…' : retry ? 'Retry same decision' : action ? actions[action][1] : 'Confirm decision'}
      </Button>
    </Stack>
  </Stack>;
}
