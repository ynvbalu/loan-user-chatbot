import { useEffect, useId, useRef, useState } from 'react';
import { Alert, Box, Button, Checkbox, FormControlLabel, LinearProgress, Stack, Typography } from '@mui/material';
import RuleOutlinedIcon from '@mui/icons-material/RuleOutlined';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import FactCheckOutlinedIcon from '@mui/icons-material/FactCheckOutlined';
import type { Answers } from '../services/clarifications';
import type { ExtractedField } from '../services/extraction';
import { issues, readPolicy, type Checklist, type Edition, type PolicyResult } from '../services/policy';
import ApplicationExceptions from './ApplicationExceptions';
import ReviewBriefButton from './ReviewBrief';
import type { Decision } from '../services/decisions';
import { SavedCriticalWarning } from './FlagReview';
import { requestEvidence } from '../services/referral';

type Props = {
  decision?: Decision; onDecision: (decision: Decision) => void;
  data: Answers; fields: ExtractedField[]; url: string; sessionId: string;
  result?: PolicyResult; withheld?: boolean; onResult: (result: PolicyResult, withheld?: boolean) => void;
  busy: boolean; onBusy: (busy: boolean) => void; onCancelledTransfer: () => void; onRefresh: () => void;
};

function EditionMatch({ edition, label, day, page }: {
  edition: Edition; label: string; day: string; page: number;
}) {
  return <Box>
    <Typography variant="body2" sx={{ fontWeight: 600 }}>{label} · {day} · Page {page}</Typography>
    <Typography variant="body2" color="text.secondary">
      {edition.document_id} v{edition.version} · Effective from {edition.effective_from}
      {edition.effective_until && ' until ' + edition.effective_until + ' (exclusive)'}
      {edition.status === 'archived' && ' · Historical match'}
    </Typography>
  </Box>;
}

function RuleConditions({ report }: { report: Checklist }) {
  const [expanded, setExpanded] = useState(false);
  const contentId = useId();
  const { rules, clauses, items, complete_date: day } = report;
  const names = (start: number, end?: number) => items.slice(start, end).map(i => i.name).join(' · ');
  function source(index: number) {
    const c = clauses[index];
    return <Typography component="span" variant="caption" color="text.secondary">
      {c.document_id} §{c.section} · p. {c.page}
    </Typography>;
  }
  const heading = (label: string, index: number) => <Box sx={{ display: 'flex', flexWrap: 'wrap',
    justifyContent: 'space-between', columnGap: 1, alignItems: 'center' }}>
    <Typography variant="body2" sx={{ fontWeight: 700 }}>{label}</Typography>{source(index)}
  </Box>;
  return <Box component="section" aria-label="Selected rules and conditions"
    sx={{ border: 1, borderColor: 'divider', borderRadius: 1.5, overflowWrap: 'anywhere' }}>
    <Button fullWidth aria-expanded={expanded} aria-controls={contentId} onClick={() => setExpanded(!expanded)}
      endIcon={<ExpandMoreIcon sx={{ transform: expanded ? 'rotate(180deg)' : undefined }} />}
      sx={{ textTransform: 'none', textAlign: 'left', justifyContent: 'space-between', px: 1.25, py: 1 }}>
      {day ? 'Timing condition met' : 'Timing blocked'} · {expanded ? 'Hide rules' : 'View rules'}
    </Button>
    <Box hidden={!expanded} id={contentId}>
      <Stack spacing={1.5} sx={{ px: 1.25, pb: 1.25 }}>
        <Box>
          {heading('Required receipts', 0)}
          <Typography variant="body2">{rules.all_required}</Typography>
          <Typography variant="caption" color="text.secondary">Every file</Typography>
          <Typography variant="body2">{names(0, 2)}</Typography>
          <Typography variant="caption" color="text.secondary">{report.product} · {report.owner}</Typography>
          <Typography variant="body2">{names(2)}</Typography>
        </Box>
        {day ? <>
          <Box>
            {heading('Complete file received', 2)}
            <Typography variant="body2" color="primary.dark" sx={{ fontWeight: 600 }}>
              {report.business_days} business days · Day zero {day}
            </Typography>
            <Typography variant="body2">{rules.day_zero} {rules.count_forward}</Typography>
          </Box>
          <Box>
            {heading('Business days', 3)}
            <Typography variant="body2">{rules.weekdays} {rules.holiday_calendar}</Typography>
          </Box>
          <Box>
            {heading('If a hold is documented', 3)}
            <Typography variant="body2">{rules.pause} {rules.resume}</Typography>
            <Typography variant="caption" color="text.secondary">No hold assumed. No due date calculated.</Typography>
          </Box>
        </> : <Box>
          {heading('Missing evidence', 1)}
          <Typography variant="body2">{rules.if_missing}</Typography>
          <Typography variant="body2" color="warning.dark" sx={{ fontWeight: 600 }}>
            Still needed · {items.filter(i => !i.received).map(i => i.name).join(', ')}
          </Typography>
        </Box>}
      </Stack>
    </Box>
  </Box>;
}

function Verification({ report }: { report: Checklist }) {
  const timing = report.timing_edition;
  const missing = report.items.filter(i => !i.received).map(i => i.name);
  return <Stack component="section" aria-label="Policy verification" spacing={0.6}
    sx={{ borderLeft: 3, borderColor: 'success.main', bgcolor: 'action.hover', px: 1.25, py: 1 }}>
    <Typography variant="subtitle2" color="success.dark" role="status">
      Verified against sources · No new model call
    </Typography>
    <Typography variant="body2">{report.product} · Page {report.product_page} · {report.owner}</Typography>
    <Typography variant="body2">
      {report.clauses.length} clauses matched · {Object.keys(report.rules).length} rules checked
    </Typography>
    <Typography variant="caption">
      {report.checklist_edition.document_id} v{report.checklist_edition.version} · pp. {report.clauses[0].page}, {report.clauses[1].page}
      {timing && <> · {timing.document_id} v{timing.version} · pp. {report.clauses[2].page}, {report.clauses[3].page}</>}
    </Typography>
    <ReceiptList report={report} />
    <Typography variant="body2" sx={{ fontWeight: 700 }}>
      {timing ? <>Day zero {report.complete_date} · {report.business_days} business days</> :
        <>Timing blocked · Still needed · {missing.join(', ')}</>}
    </Typography>
    <Typography variant="caption">Checked the reported receipts and policy text. A reviewer must inspect the actual documents.</Typography>
  </Stack>;
}

function ReceiptList({ report }: { report: Checklist }) {
  return report.items.map(item => <Stack direction="row" key={item.name} sx={{ justifyContent: 'space-between',
    flexWrap: 'wrap', gap: 0.25, pt: 0.5, borderTop: 1, borderColor: 'divider' }}>
    <Typography variant="body2">{item.name}</Typography>
    <Typography variant="body2" color={item.page ? 'text.secondary' : 'warning.dark'} sx={{ fontWeight: 600 }}>
      {item.page ? item.received + ' · Page ' + item.page : 'Missing receipt'}
    </Typography>
  </Stack>);
}

function TargetComparison({ report }: { report: Checklist }) {
  if (!report.earlier_targets.length) return null;
  const current = report.clauses[2];
  return <Box component="section" aria-label="Policy comparison" sx={{ p: 1.25, borderRadius: 1.5,
    bgcolor: 'action.hover', borderLeft: 3, borderColor: 'info.main' }}>
    <Typography variant="subtitle2">Different targets · Resolved by date</Typography>
    <Typography variant="body2" sx={{ my: 0.5 }}>
      {report.product} · The last required receipt on {report.complete_date} sets the policy date.
    </Typography>
    <Typography variant="body2" color="primary.dark" sx={{ fontWeight: 700 }}>
      Applies · {report.business_days} business days
    </Typography>
    <Typography variant="caption" component="p">
      SLA-009 v{current.version} · Page {current.page} · From {report.timing_edition?.effective_from}
    </Typography>
    {report.earlier_targets.map(({ edition, clause, business_days }) => (
      <Box key={edition.version} sx={{ mt: 0.75, pt: 0.75, borderTop: 1, borderColor: 'divider' }}>
        <Typography variant="body2" sx={{ fontWeight: 600 }}>Excluded · {business_days} business days</Typography>
        <Typography variant="caption" component="p">
          SLA-009 v{edition.version} · Page {clause.page} · Not valid on or after {edition.effective_until}
        </Typography>
        <Box component="details" sx={{ mt: 0.5, '& summary': { cursor: 'pointer', color: 'primary.dark',
          typography: 'body2' } }}>
          <summary>Compare source rows · v{current.version} and v{edition.version}</summary>
          {[current, clause].map(source => <Box key={source.version} sx={{ mt: 0.75 }}>
            <Typography variant="caption" color="text.secondary">
              SLA-009 v{source.version} · §{source.section} · Page {source.page} · {source.heading}
            </Typography>
            <Typography variant="body2">
              {source.quote.split('\n').find(line => line.startsWith(report.product + ' '))}
            </Typography>
          </Box>)}
        </Box>
      </Box>
    ))}
  </Box>;
}

function Findings({ report, verified }: { report: Checklist; verified: boolean }) {
  const last = report.items.find(item => item.received === report.complete_date);
  const missing = report.items.filter(item => !item.received);
  return <>
    <TargetComparison report={report} />
    {verified && <Verification report={report} />}
    <Box role="status">
      <Typography variant="body2" sx={{ fontWeight: 700 }} color={missing.length ? 'warning.dark' : 'success.dark'}>
        {report.items.length - missing.length} of {report.items.length} receipts cited
      </Typography>
      {!verified && <Typography variant="body2">{report.product} · Page {report.product_page} · {report.owner}</Typography>}
    </Box>
    <RuleConditions report={report} />
    <Stack component="section" aria-label="Why these policies apply" spacing={0.8}
      sx={{ bgcolor: 'action.hover', p: 1.25, borderRadius: 1.5 }}>
      <Typography variant="subtitle2" color="primary.dark">Why these policies apply</Typography>
      <EditionMatch edition={report.checklist_edition} label="Application received"
        day={report.application_date} page={report.application_page} />
      {report.timing_edition && report.complete_date && last?.page ?
        <EditionMatch edition={report.timing_edition} label="Last required receipt"
          day={report.complete_date} page={last.page} /> :
        <Typography variant="body2">Timing policy pending · A required receipt is missing.</Typography>}
      <Typography variant="caption" color="text.secondary">
        {report.product} · The application date selects the checklist. The final required receipt selects the timing rule.
      </Typography>
    </Stack>
    {!verified && <ReceiptList report={report} />}
    {missing.length ? <Alert severity="warning">
      Request {missing.map(i => i.name).join(', ')} with receipt dates. Replace the PDF and check again.
      The review clock has not started.
    </Alert> : <Alert severity="success">
      Review target · {report.business_days} business days from receipt of the complete file.
      Documented full business days on hold pause the clock.
    </Alert>}
    <Box component="details" sx={{ '& summary': { cursor: 'pointer', typography: 'body2', py: 0.5, color: 'primary.main' } }}>
      <summary>Policy sources · {report.clauses.length} clauses</summary>
      <Typography variant="caption">Training library as of {report.as_of}</Typography>
      {report.clauses.map(c => <Box key={c.document_id + c.section} sx={{ mt: 1, p: 1, borderRadius: 1, bgcolor: 'action.hover' }}>
        <Typography variant="body2" sx={{ fontWeight: 700 }}>{c.document_id} v{c.version} · Page {c.page}</Typography>
        <Typography variant="caption">§{c.section} · {c.heading}</Typography>
        {c.quote.split('\n').map((line, index) => <Typography key={index} component="div" variant="body2"
          sx={line.startsWith(report.product + ' ') ? { fontWeight: 700, color: 'primary.dark', my: 0.5 } : {}}>
          {line}
        </Typography>)}
      </Box>)}
    </Box>
    <Typography variant="caption" color="text.secondary">
      Reported receipts only. Check the actual documents before relying on this list. No deadline or lending decision.
    </Typography>
  </>;
}

export default function ApplicationPolicy({ data, fields, url, sessionId, result, withheld, onResult, busy, onBusy,
  decision, onDecision,
  onCancelledTransfer, onRefresh }: Props) {
  const [consent, setConsent] = useState(false);
  const [phase, setPhase] = useState<'idle' | 'pending' | 'verifying' | 'recover' | 'expired' | 'stale'>('idle');
  const active = useRef<AbortController | null>(null);
  const top = useRef<HTMLDivElement>(null);
  const verificationAction = useRef<HTMLButtonElement>(null);
  const restoreFocus = useRef(false);
  const hasResult = !!result;
  const reference = data.answers.find(answer => answer.key === 'reference')?.value ??
    fields.find(field => field.key === 'reference')?.evidence[0]?.value;

  useEffect(() => () => { active.current?.abort(); active.current = null; }, []);
  useEffect(() => {
    // The progress indicator replaces the button. Respect navigation away during the check.
    if (restoreFocus.current && phase !== 'verifying') {
      restoreFocus.current = false;
      if (document.activeElement !== document.body) return;
      verificationAction.current?.focus({ preventScroll: true });
    }
    if (hasResult || phase !== 'idle') top.current?.scrollIntoView({ block: 'start' });
  }, [hasResult, phase, withheld]);

  async function run() {
    const recovering = phase === 'recover';
    const verifying = !!result?.checklist;
    if (busy || active.current || (!verifying && !recovering && !consent) || (result && !verifying)) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 65000);
    active.current = controller;
    onBusy(true);
    // Keep failed findings hidden even if the reviewer cancels an edit or refreshes intake.
    if (verifying) {
      restoreFocus.current = document.activeElement === verificationAction.current;
      onResult(result, true);
    }
    setPhase(verifying ? 'verifying' : 'pending');
    const headers = { 'X-Review-Session': sessionId, 'X-Review-Request': data.extraction_id,
      'X-Validation-Request': data.validation_id };
    try {
      const readOnly = recovering || verifying;
      const path = verifying ? url + '/verify' : url;
      const response = await fetch(readOnly ? path + '?revision=' + data.revision : url, {
        signal: controller.signal, cache: 'no-store', redirect: 'error',
        ...(readOnly ? { headers } : { method: 'POST', body: JSON.stringify({ revision: data.revision }),
          headers: { ...headers, 'Content-Type': 'application/json', 'X-Share-Policy-Product': 'mistral' } }),
      });
      if (active.current !== controller) return;
      if (response.status === 410) { setPhase('expired'); return; }
      if ([409, 422].includes(response.status)) { setPhase('stale'); return; }
      const checked = response.ok && readPolicy(await response.json(), data, fields, recovering, verifying);
      // A verification for this same intake must never roll back a corrected register.
      if (!checked || (result && (checked.hold_version < result.hold_version ||
          checked.flag_version < result.flag_version ||
          (checked.flag_version === result.flag_version && checked.flag_urgent !== result.flag_urgent)))) throw new Error();
      if (active.current === controller) {
        onResult(checked);
        setPhase('idle');
        if (checked.transfer_cancelled) onCancelledTransfer();
      }
    } catch {
      if (active.current === controller) setPhase(verifying ? 'idle' : 'recover');
    } finally {
      window.clearTimeout(timer);
      if (active.current === controller) { active.current = null; onBusy(false); }
    }
  }

  return <Stack ref={top} component="section" aria-label="Policy specialist" spacing={0.9}
    sx={{ p: 1.5, border: 1, borderColor: 'divider', borderRadius: 2, overflowWrap: 'anywhere' }}>
    <Stack direction="row" sx={{ alignItems: 'center', gap: 0.75 }}>
      <RuleOutlinedIcon fontSize="small" color="primary" />
      <Typography component="h3" variant="subtitle2" sx={{ fontWeight: 700 }}>Policy specialist</Typography>
      <Typography variant="caption" color="text.secondary" sx={{ ml: 'auto' }}>Revision {data.revision}</Typography>
    </Stack>
    {phase === 'verifying' ? <LinearProgress aria-label="Verifying policy sources" />
      : phase === 'expired' ? <Alert severity="warning">No saved policy result. Validate and extract the PDF again.</Alert>
      : phase === 'stale' ? <Button ref={verificationAction} onClick={onRefresh} disabled={busy}>Reload latest intake</Button>
      : withheld ? <>
        {result?.flag_urgent && <SavedCriticalWarning version={result.flag_version} />}
        <Alert severity="warning">Could not verify the saved evidence. Findings are hidden. Retry or review the sources manually.</Alert>
        <Button ref={verificationAction} onClick={run} disabled={busy}>Retry verification</Button>
      </> : result ? <>
      {!result.verified_against_sources && <Typography variant="caption" color="text.secondary">
        {result.replayed ? 'Recovered · No new call' : result.model_calls ? '1 Mistral call' : 'No model call'}
        {' · '}{result.issue ? 'Manual review' : result.checklist?.business_days ? 'Checklist complete' : 'Evidence needed'}
      </Typography>}
      {result.transfer_cancelled && <Alert severity="info">Pending transfer cancelled.</Alert>}
      {result.issue && <Alert severity="warning">
        {(result.issue === 'overlapping_editions' || result.issue === 'conflicting_rules') &&
          <Typography variant="subtitle2">Policy conflict · Findings withheld</Typography>}
        {issues[result.issue]}
      </Alert>}
      {result.checklist && <>
        <Stack direction="row" spacing={1} useFlexGap sx={{ alignItems: 'center', flexWrap: 'wrap' }}>
          <Button ref={verificationAction} variant="outlined" size="small" startIcon={<FactCheckOutlinedIcon />}
            onClick={run} disabled={busy}>
            {result.verified_against_sources ? 'Verify again' : 'Verify policy'}
          </Button>
          <Typography variant="caption" color="text.secondary">Local check · No model call</Typography>
        </Stack>
        <Findings report={result.checklist} verified={result.verified_against_sources} />
        {decision && result.flag_urgent && <SavedCriticalWarning version={result.flag_version} />}
        {result.verified_against_sources && (!decision || decision.choice.action === 'correct') &&
          <ApplicationExceptions policy={result} sessionId={sessionId} correction={decision?.choice.reason}
          url={url} busy={busy} onBusy={onBusy} onCancelledTransfer={onCancelledTransfer}
          fileReference={reference ?? ''}
          request={requestEvidence(fields, data)}
          onSaved={version => onResult({ ...result, exception_status: 'saved', hold_version: version })}
          onFlags={(version, urgent) => onResult({ ...result, flag_version: version, flag_urgent: urgent })}
          onInvalid={restore => {
            restoreFocus.current = restore;
            onResult(result, true);
          }} />}
      </>}
      {(result.issue || result.exception_status === 'saved') && <ReviewBriefButton
        key={[result.extraction_id, result.revision, result.hold_version, result.flag_version].join('/')}
        policy={result} sessionId={sessionId} url={url} intake={data} fields={fields} busy={busy} onBusy={onBusy}
        decision={decision} onDecision={onDecision} onCancelledTransfer={onCancelledTransfer}
        onInvalid={() => {
          if (result.issue) return setPhase('stale');
          restoreFocus.current = true;
          onResult(result, true);
        }} />}
    </> : phase === 'pending' ? <LinearProgress aria-label="Checking policy" />
      : phase === 'recover' ? <>
        <Alert severity="warning">Could not verify the result. Recovery checks for a saved response only.</Alert>
        <Button onClick={run} disabled={busy}>Recover policy result</Button>
      </> : <>
        <Typography variant="body2">Select the product rules and check their conditions. Timing requires evidence for every listed item.</Typography>
        <FormControlLabel control={<Checkbox size="small" checked={consent} disabled={busy}
          onChange={e => setConsent(e.target.checked)} />} label={<Typography variant="body2">
          Share the matched product and training rules with Mistral
        </Typography>} />
        <Typography variant="caption" color="text.secondary">
          Up to one paid call. Receipt dates stay local. Starting clears any pending transfer.
        </Typography>
        <Button onClick={run} variant="contained" disableElevation disabled={busy || !consent}>Run policy check</Button>
      </>}
  </Stack>;
}
