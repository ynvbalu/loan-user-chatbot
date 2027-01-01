import { useEffect, useId, useRef, useState } from 'react';
import { Alert, Box, Button, Dialog, DialogActions, DialogContent, DialogTitle, Stack, Typography } from '@mui/material';
import AssignmentOutlinedIcon from '@mui/icons-material/AssignmentOutlined';
import { readBrief, type ReviewBrief } from '../services/brief';
import { briefBinding, matchesSavedDecision, readPause, type Decision } from '../services/decisions';
import { DecisionStatus, ReviewerDecision } from './ReviewerDecision';
import type { Answers } from '../services/clarifications';
import type { ExtractedField } from '../services/extraction';
import { issues as policyIssues, type PolicyResult } from '../services/policy';
import { issues as flagIssues } from '../services/flags';
import { readReferral, requestEvidence, unavailable, type RequestEvidence } from '../services/referral';

type Props = {
  policy: PolicyResult; sessionId: string; url: string; intake: Answers; fields: ExtractedField[];
  busy: boolean; onBusy: (value: boolean) => void; onInvalid: () => void;
  decision?: Decision; onDecision: (decision: Decision) => void; onCancelledTransfer: () => void;
};

const actions = {
  urgent: 'Contact a human reviewer immediately about the critical exception. No notification was sent.',
  manual_review: 'Ask a person to check the file and the applicable rules before continuing.',
  request_receipts: 'Ask the file owner for the missing documents and their receipt dates.',
  check_flags: 'Obtain a corrected, signed flag report and recheck the risk rules.',
  check_flag_policy: 'Ask the policy owner to verify RISK-008 before assigning a tier or suggesting a reviewer.',
  check_authority: 'Confirm the review limits with the policy owner before choosing a reviewer.',
  check_documents: 'Verify the original documents and any holds before relying on the review date.',
};

function Row({ label, value }: { label: string; value: string }) {
  return <Box sx={{ display: 'flex', gap: 1, justifyContent: 'space-between', flexWrap: 'wrap',
    borderBottom: 1, borderColor: 'divider', py: 0.55 }}>
    <Typography variant="body2" color="text.secondary">{label}</Typography>
    <Typography variant="body2" sx={{ fontWeight: 600 }}>{value}</Typography>
  </Box>;
}

function Summary({ brief, request }: { brief: ReviewBrief; request: RequestEvidence }) {
  const { facts, policy, review, flags, action } = brief;
  const draft = review?.draft;
  const report = policy.checklist;
  const current = flags?.assessments[flags.version - 1];
  const flagReport = current?.report ?? brief.unassessed_report;
  const missing = draft?.recommendation.missing ?? [];
  const days = draft?.counted_days ?? [];
  const excluded = draft?.excluded_days ?? [];
  const referral = flags && readReferral(flags, request);
  const severity = action === 'urgent' ? 'error' : action === 'check_documents' ? 'info' : 'warning';
  const sources = [...report?.clauses ?? [], ...flags?.clauses ?? [],
    ...(referral && typeof referral !== 'string' ? referral.clauses : [])];

  return <Stack spacing={1.25} sx={{ overflowWrap: 'anywhere' }}>
    <Box sx={{ bgcolor: '#12394a', color: '#fff', borderRadius: 2, p: 2 }}>
      <Typography variant="body2">{facts.product.value} · {facts.currency.value} {facts.amount.value}</Typography>
      <Typography component="h3" variant="h6" sx={{ fontWeight: 700, my: 0.25 }}>
        {days.length ? 'First review · ' + days[days.length - 1] : 'Review date withheld'}
      </Typography>
      <Typography variant="body2" sx={{ color: '#c7ebe5' }}>
        {!draft ? 'Manual review needed' : missing.length ? 'Receipt evidence incomplete' :
          excluded.length ? 'Moved from ' + draft.baseline + ' · ' + excluded.length + ' business day' +
            (excluded.length === 1 ? '' : 's') + ' on hold' :
            draft.register ? 'No full business days excluded' : 'Provisional · No hold register supplied'}
      </Typography>
    </Box>
    {brief.decision && <DecisionStatus decision={brief.decision} />}
    {brief.awaiting_reviewer && <Alert severity="info" role="status">
      Waiting for your decision. Reopen the decision form to continue this review.
    </Alert>}
    {(!brief.decision || policy.flag_urgent) && <Alert severity={severity}>
      <strong>{policy.flag_urgent ? 'Immediate human attention' : 'Next step'}</strong>
      <div>{actions[action]}</div>
      {policy.issue && <div>{policyIssues[policy.issue]}</div>}
      {missing.length > 0 && <div>Missing · {missing.join(', ')}</div>}
    </Alert>}
    {report && <Box>
      <Row label="Review desk" value={report.owner} />
      <Row label="Receipts cited" value={(report.items.filter(item => item.received).length) +
        ' of ' + report.items.length} />
      {draft?.day_zero && <Row label="Day zero" value={draft.day_zero + ' · ' + report.business_days + ' business days'} />}
      {excluded.length > 0 && <Row label="Excluded once" value={excluded.join(', ')} />}
      {draft && <>
        <Row label="Risk tier" value={current?.tier ? current.tier + ' · ' + current.open_ids.length +
          ' distinct open flag' + (current.open_ids.length === 1 ? '' : 's') : 'Unassigned'} />
        <Row label="Suggested reviewer" value={referral && typeof referral !== 'string' ? referral.role : 'Withheld'} />
      </>}
    </Box>}
    {draft && <Box>
      {!policy.flag_version ? <Typography variant="body2">No flag report. Add one if a referral is needed.</Typography> :
        !current ? <Alert severity="warning">Cannot verify the flag rules. Only the reported entries are shown.</Alert> :
        <>
          {current.problems.map(issue => <Typography variant="body2" key={issue}>{flagIssues[issue]}</Typography>)}
          {typeof referral === 'string' && current.tier && <Typography variant="body2">{unavailable[referral]}</Typography>}
          {referral && typeof referral !== 'string' && <Typography variant="body2">
            Amount requires {referral.amount_role}. The {referral.tier} tier requires at least {referral.tier_role}.
          </Typography>}
        </>}
    </Box>}
    <Box component="details" sx={{ '& summary': { cursor: 'pointer', color: 'primary.main',
      typography: 'body2', fontWeight: 600 }, '& h4': { mt: 1.5, fontWeight: 700 } }}>
      <summary>Sources and calculations</summary>
      <Typography component="h4" variant="subtitle2">Application</Typography>
      {([['reference', 'File'], ['product', 'Product'], ['received', 'Received'], ['amount', 'Requested'],
        ['currency', 'Currency'], ['term', 'Term'], ['rate', 'Rate']] as const).map(([key, label]) =>
        <Row key={key} label={label} value={facts[key].value + ' · Page ' + facts[key].page} />)}
      {report && <>
        <Typography component="h4" variant="subtitle2">Reported receipts</Typography>
        {report.items.map(item => <Row key={item.name} label={item.name}
          value={item.received ? item.received + ' · Page ' + item.page : 'Receipt needed'} />)}
      </>}
      {days.length > 0 && <>
        <Typography component="h4" variant="subtitle2">Counted weekdays</Typography>
        <Typography variant="body2">{days.join(' · ')}</Typography>
      </>}
      {draft?.register && <>
        <Typography component="h4" variant="subtitle2">Hold register v{draft.register.version}</Typography>
        {!draft.register.entries.length && <Typography variant="body2">No holds reported · Page 1</Typography>}
        {draft.register.entries.map((row, i) => <Row key={i} label={row.reference + ' · ' + row.day}
          value={[row.reason, row.status, row.duration, 'Page ' + row.page].join(' · ')} />)}
      </>}
      {flagReport && <>
        <Typography component="h4" variant="subtitle2">Flag report v{policy.flag_version} · {flagReport.assessed}</Typography>
        {flagReport.rows.map((row, i) => <Row key={i} label={row.key}
          value={[row.value, row.closed, 'Page ' + row.page].filter(Boolean).join(' · ')} />)}
      </>}
      {sources.length > 0 && <Typography component="h4" variant="subtitle2">Training policies</Typography>}
      {sources.map(c => <Box key={c.document_id + c.section} sx={{ py: 0.6 }}>
        <details>
          <summary>{c.document_id} v{c.version} · §{c.section} · Page {c.page} · {c.heading}</summary>
          <Typography variant="body2" sx={{ whiteSpace: 'pre-line', mt: 0.5 }}>{c.quote}</Typography>
        </details>
      </Box>)}
    </Box>
    <Typography variant="caption" color="text.secondary">
      Training review only. No credit decision, assignment or notification.
      {!brief.decision && !brief.awaiting_reviewer && ' Starting a reviewer decision clears a pending transfer.'}
    </Typography>
  </Stack>;
}

export default function ReviewBriefButton({ policy, sessionId, url, intake, fields, busy, onBusy, onInvalid,
  decision, onDecision, onCancelledTransfer }: Props) {
  const title = useId();
  const titleRef = useRef<HTMLHeadingElement>(null);
  const [brief, setBrief] = useState<ReviewBrief>();
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);
  const [choosing, setChoosing] = useState(false);
  const [saving, setSaving] = useState(false);
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => { active.current?.abort(); active.current = null; }, []);

  async function open(pause?: ReviewBrief) {
    if (busy || active.current) return;
    const controller = new AbortController();
    active.current = controller;
    setChoosing(false);
    const timer = window.setTimeout(() => controller.abort(), 30000);
    if (pause) setSaving(true);
    else setLoading(true);
    setFailed(false);
    onBusy(true);
    try {
      const path = pause ? '/pause' : '?revision=' + policy.revision + '&hold_version=' + policy.hold_version +
        '&flag_version=' + policy.flag_version;
      const headers = new Headers({ 'X-Review-Session': sessionId, 'X-Review-Request': policy.extraction_id,
        'X-Validation-Request': policy.validation_id });
      if (pause) headers.set('Content-Type', 'application/json');
      const response = await fetch(url + '/brief' + path, {
        signal: controller.signal, cache: 'no-store', redirect: 'error', headers,
        method: pause ? 'POST' : 'GET', body: pause ? JSON.stringify(briefBinding(pause)) : undefined,
      });
      if (active.current !== controller) return;
      if ([409, 410, 412, 422, 503, 504].includes(response.status)) return onInvalid();
      if (!response.ok) throw new Error();
      const data = await response.json();
      if (active.current !== controller) return;
      if (pause) {
        const receipt = readPause(data, pause);
        if (!receipt) throw new Error();
        setBrief({ ...pause, awaiting_reviewer: true });
        setChoosing(true);
        if (receipt.transfer_cancelled) onCancelledTransfer();
        return;
      }
      const checked = readBrief(data, policy, intake, fields);
      if (!checked || (decision && !matchesSavedDecision(decision, checked.decision))) throw new Error();
      if (active.current === controller) {
        if (checked.decision) onDecision(checked.decision);
        setBrief(checked);
      }
    } catch {
      if (active.current === controller) {
        setBrief(undefined);
        setFailed(true);
      }
    } finally {
      window.clearTimeout(timer);
      if (active.current === controller) {
        active.current = null;
        setLoading(false);
        setSaving(false);
        onBusy(false);
      }
    }
  }

  return <>
    {decision && <DecisionStatus decision={decision} />}
    {failed && <Alert severity="warning">Could not verify the brief. Recheck the evidence and try again.</Alert>}
    <Button disabled={busy} variant="contained" disableElevation startIcon={<AssignmentOutlinedIcon />} onClick={() => open()}>
      {loading ? 'Checking sources…' : 'View review brief'}
    </Button>
    {brief && <Dialog open onClose={() => { if (!saving) setBrief(undefined); }} aria-labelledby={title} fullWidth maxWidth="sm"
      sx={{ '& .MuiDialog-paper': { m: 1.5, width: 'calc(100% - 24px)', maxHeight: 'calc(100% - 32px)' } }}>
      <DialogTitle id={title} ref={titleRef} tabIndex={-1} sx={{ py: 1.5, overflowWrap: 'anywhere' }}>
        Review brief · {brief.facts.reference.value}
        <Typography variant="caption" component="span" sx={{ display: 'block' }} color="text.secondary">
          Intake v{brief.policy.revision} · Holds v{brief.policy.hold_version} · Flags v{brief.policy.flag_version}
          {' · '}Checked locally · No model call
        </Typography>
      </DialogTitle>
      <DialogContent key={choosing ? 'decision' : 'summary'} dividers>
        {choosing ? <ReviewerDecision brief={brief} url={url} sessionId={sessionId} saving={saving}
          onBusy={value => { setSaving(value); onBusy(value); }}
          onBack={() => {
            setChoosing(false);
            titleRef.current?.focus();
          }}
          onSaved={saved => {
            setBrief({ ...brief, decision: saved, awaiting_reviewer: false });
            setChoosing(false);
            titleRef.current?.focus();
            onDecision(saved);
            if (saved.transfer_cancelled) onCancelledTransfer();
          }} onInvalid={onInvalid} /> : <Summary brief={brief} request={requestEvidence(fields, intake)} />}
      </DialogContent>
      <DialogActions sx={{ flexWrap: 'wrap' }}>
        <Button disabled={saving} onClick={() => setBrief(undefined)}>Close brief</Button>
        {!choosing && !brief.decision && <Button variant="contained" disableElevation disabled={busy || saving}
          onClick={() => open(brief)}>{saving ? 'Checking review…' : 'Review decision'}</Button>}
      </DialogActions>
    </Dialog>}
  </>;
}
