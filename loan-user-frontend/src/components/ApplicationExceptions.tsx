import { useEffect, useRef, useState } from 'react';
import { Alert, Box, Button, Checkbox, FormControlLabel, LinearProgress, Stack, Typography } from '@mui/material';
import AssignmentOutlinedIcon from '@mui/icons-material/AssignmentOutlined';
import { readExceptions, type ExceptionResult } from '../services/exceptions';
import type { PolicyResult } from '../services/policy';

type Props = {
  policy: PolicyResult; sessionId: string; url: string; busy: boolean;
  onBusy: (busy: boolean) => void; onCancelledTransfer: () => void;
  onSaved: () => void; onInvalid: (restoreFocus: boolean) => void;
};

function ReviewDraft({ draft }: { draft: NonNullable<ExceptionResult['draft']> }) {
  const { missing } = draft.recommendation;
  const dates = draft.counted_days;
  return <>
    <Typography variant="body2">{draft.product} · Application page {draft.product_page}</Typography>
    {missing.length ? <Alert severity="warning">
      <strong>Missing receipt evidence</strong>
      <div>Request the following items and their receipt dates from the file owner.</div>
      <Box component="ul" sx={{ m: 0, pl: 2.5 }}>
        {missing.map(name => <li key={name}>{name}</li>)}
      </Box>
      Timing stays blocked until all required items are documented.
    </Alert> : <Box sx={{ bgcolor: 'action.hover', p: 1.25, borderRadius: 1, borderLeft: 3, borderColor: 'info.main' }}>
      <Typography variant="subtitle2">First review · {dates[dates.length - 1]}</Typography>
      <Typography variant="body2">Provisional date assuming no holds. Day zero is {draft.day_zero}.</Typography>
      <Typography variant="body2" sx={{ mt: 0.5 }}>
        Counted weekdays · {dates.join(' · ')}
      </Typography>
      <Typography variant="body2" sx={{ mt: 1, fontWeight: 600 }}>
        Check the original documents and any full-day holds before relying on this date.
      </Typography>
    </Box>}
    <Box component="details" sx={{ '& summary': { cursor: 'pointer', color: 'primary.main', typography: 'body2' } }}>
      <summary>Evidence for this draft</summary>
      {draft.items.map(item => <Typography key={item.name} variant="body2" sx={{ mt: 0.5 }}>
        {item.name} · {item.received ? item.received + ' · Page ' + item.page : 'Receipt needed'}
      </Typography>)}
      {draft.sources.map(ref => <Typography key={ref.document_id + ref.section} component="div" variant="caption">
        {ref.document_id} v{ref.version} · §{ref.section} · Page {ref.page}
      </Typography>)}
    </Box>
    <Typography variant="caption" color="text.secondary">For a human reviewer. No loan decision or assignment.</Typography>
  </>;
}

export default function ApplicationExceptions({ policy, sessionId, url, busy, onBusy,
  onCancelledTransfer, onSaved, onInvalid }: Props) {
  const [consent, setConsent] = useState(false);
  const [result, setResult] = useState<ExceptionResult>();
  const [phase, setPhase] = useState<'idle' | 'running' | 'recover' | 'saved' | 'unavailable'>(
    policy.exception_status ?? 'idle');
  const active = useRef<AbortController | null>(null);
  const panel = useRef<HTMLDivElement>(null);
  const restoreFocus = useRef(false);
  useEffect(() => () => { active.current?.abort(); active.current = null; }, []);
  useEffect(() => {
    if (phase === 'running' || !restoreFocus.current) return;
    restoreFocus.current = false;
    if (document.activeElement === document.body) {
      panel.current?.focus({ preventScroll: true });
      panel.current?.scrollIntoView({ block: 'nearest' });
    }
  }, [phase]);

  async function run() {
    const recovering = phase === 'recover' || phase === 'saved';
    if (busy || active.current || (!recovering && !consent) || result || phase === 'unavailable') return;
    const controller = new AbortController();
    active.current = controller;
    const timer = window.setTimeout(() => controller.abort(), 65000);
    restoreFocus.current = panel.current?.contains(document.activeElement) ?? false;
    setPhase('running');
    onBusy(true);
    try {
      const response = await fetch(url + '/exceptions?revision=' + policy.revision, {
        method: recovering ? 'GET' : 'POST', cache: 'no-store', signal: controller.signal, redirect: 'error',
        headers: { 'X-Review-Session': sessionId, 'X-Review-Request': policy.extraction_id,
          'X-Validation-Request': policy.validation_id,
          ...(!recovering && { 'X-Share-Exception-Evidence': 'mistral' }) },
      });
      if (active.current !== controller) return;
      if ([409, 410, 412, 422, 503, 504].includes(response.status)) {
        onInvalid(restoreFocus.current);
        return;
      }
      const checked = response.ok && readExceptions(await response.json(), policy, recovering);
      if (!checked) throw new Error();
      if (active.current === controller) {
        setResult(checked);
        setPhase('idle');
        if (policy.exception_status !== 'saved') onSaved();
        if (checked.transfer_cancelled) onCancelledTransfer();
      }
    } catch {
      if (active.current === controller) setPhase('recover');
    } finally {
      window.clearTimeout(timer);
      if (active.current === controller) { active.current = null; onBusy(false); }
    }
  }

  return <Stack ref={panel} component="section" tabIndex={-1} aria-label="Exception and review specialist"
    spacing={1} sx={{ pt: 1.5, borderTop: 1, borderColor: 'divider', overflowWrap: 'anywhere' }}>
    <Stack direction="row" spacing={0.75} sx={{ alignItems: 'center' }}>
      <AssignmentOutlinedIcon fontSize="small" color="primary" />
      <Typography component="h4" variant="subtitle2">Exception and review specialist</Typography>
    </Stack>
    {phase === 'running' ? <LinearProgress aria-label="Reviewing exceptions" /> :
      phase === 'recover' || phase === 'saved' ? <>
        {phase === 'saved' ? <Typography variant="body2">A review is saved for this revision. No new model call.</Typography> :
          <Alert severity="warning">Could not confirm the draft. Check for a saved review without another model call.</Alert>}
        <Button disabled={busy} onClick={run}>Recover exception review</Button>
      </> : phase === 'unavailable' ? <Alert severity="warning">
        No saved exception review. Check the file manually or validate a new PDF.
      </Alert> : result ? <>
        <Typography variant="caption">Revision {result.revision} · {result.replayed ? 'Recovered locally' :
          result.model_calls ? '1 Mistral call' : 'No model call'}</Typography>
        {result.transfer_cancelled && <Alert severity="info">Pending transfer cancelled.</Alert>}
        {result.draft ? <ReviewDraft draft={result.draft} /> :
          <Alert severity="warning">Manual review needed. Check the receipts and policy sources before proceeding.</Alert>}
      </> : <>
        <Typography variant="body2">Check for missing receipts and prepare the next step for a reviewer.</Typography>
        <FormControlLabel control={<Checkbox size="small" checked={consent} disabled={busy}
          onChange={e => setConsent(e.target.checked)} />} label={<Typography variant="body2">
          Share required and reported document names and training rules with Mistral
        </Typography>} />
        <Typography variant="caption" color="text.secondary">
          Up to one paid call. Dates and amounts stay local. Starting clears a pending transfer.
        </Typography>
        <Button variant="contained" disableElevation disabled={busy || !consent} onClick={run}>
          Review exceptions
        </Button>
      </>}
  </Stack>;
}
