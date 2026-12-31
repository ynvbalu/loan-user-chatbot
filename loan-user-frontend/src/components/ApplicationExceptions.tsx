import { useEffect, useRef, useState } from 'react';
import { Alert, Box, Button, Checkbox, FormControlLabel, LinearProgress, Stack, Typography } from '@mui/material';
import AssignmentOutlinedIcon from '@mui/icons-material/AssignmentOutlined';
import { readExceptions, type ExceptionResult } from '../services/exceptions';
import type { PolicyResult } from '../services/policy';
import { HoldUpload, ReviewCalendar } from './ReviewCalendar';
import FlagReview, { SavedCriticalWarning } from './FlagReview';
import type { RequestEvidence } from '../services/referral';

type Props = {
  correction?: string;
  policy: PolicyResult; sessionId: string; url: string; busy: boolean;
  onBusy: (busy: boolean) => void; onCancelledTransfer: () => void;
  fileReference: string; onSaved: (version: number) => void; onInvalid: (restoreFocus: boolean) => void;
  onFlags: (version: number, urgent: boolean) => void;
  request: RequestEvidence;
};

function ReviewDraft({ draft }: { draft: NonNullable<ExceptionResult['draft']> }) {
  const { missing } = draft.recommendation;
  return <>
    <Typography variant="body2">{draft.product} · Application page {draft.product_page}</Typography>
    {missing.length ? <Alert severity="warning">
      <strong>Missing receipt evidence</strong>
      <div>Request the following items and their receipt dates from the file owner.</div>
      <Box component="ul" sx={{ m: 0, pl: 2.5 }}>
        {missing.map(name => <li key={name}>{name}</li>)}
      </Box>
      Timing stays blocked until all required items are documented.
    </Alert> : <ReviewCalendar draft={draft} />}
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
  onCancelledTransfer, onSaved, onFlags, onInvalid, fileReference, request, correction }: Props) {
  const [consent, setConsent] = useState(false);
  const [registerError, setRegisterError] = useState(false);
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

  async function run(file?: File) {
    const recovering = phase === 'recover' || phase === 'saved';
    if (busy || active.current || phase === 'unavailable') return;
    if (file ? !result?.draft?.day_zero : !recovering && (!consent || result)) return;
    const controller = new AbortController();
    active.current = controller;
    const timer = window.setTimeout(() => controller.abort(), 65000);
    restoreFocus.current = panel.current?.contains(document.activeElement) ?? false;
    setPhase('running');
    setRegisterError(false);
    onBusy(true);
    try {
      const readUrl = url + '/exceptions?revision=' + policy.revision;
      const path = file ? url + '/exceptions/holds?revision=' + policy.revision + '&version=' + policy.hold_version :
        readUrl;
      const options = {
        cache: 'no-store', signal: controller.signal, redirect: 'error',
        headers: { 'X-Review-Session': sessionId, 'X-Review-Request': policy.extraction_id,
          'X-Validation-Request': policy.validation_id },
      } as const;
      let response = await fetch(path, {
        ...options,
        method: file ? 'PUT' : recovering ? 'GET' : 'POST', body: file,
        headers: { ...options.headers,
          ...(file ? { 'Content-Type': 'application/pdf', 'X-Training-Only': 'true' } :
            !recovering && { 'X-Share-Exception-Evidence': 'mistral' }) },
      });
      if (active.current !== controller) return;
      const rejected = !!file && [400, 413, 415, 422].includes(response.status);
      if (rejected) {
        // Invalid PDFs can fail before the server rechecks policy or the saved draft.
        // Read back the current review without resending the file or authorizing a model call.
        response = await fetch(readUrl, options);
        if (active.current !== controller) return;
      }
      if ([409, 410, 412, 422, 503, 504].includes(response.status)) {
        onInvalid(restoreFocus.current);
        return;
      }
      const checked = response.ok && readExceptions(await response.json(), policy, recovering || rejected,
        fileReference, !!file && !rejected);
      if (!checked) throw new Error();
      if (active.current === controller) {
        setRegisterError(rejected);
        setResult(checked);
        setPhase('idle');
        onSaved(checked.draft?.register?.version ?? 0);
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
    {policy.flag_urgent && phase !== 'idle' && <SavedCriticalWarning version={policy.flag_version} />}
    {phase === 'running' ? <LinearProgress aria-label="Reviewing exceptions" /> :
      phase === 'recover' || phase === 'saved' ? <>
        {phase === 'saved' ? <Typography variant="body2">A review is saved for this revision. No new model call.</Typography> :
          <Alert severity="warning">Could not confirm the draft. Check for a saved review without another model call.</Alert>}
        <Button disabled={busy} onClick={() => run()}>Recover exception review</Button>
      </> : phase === 'unavailable' ? <Alert severity="warning">
        No saved exception review. Check the file manually or validate a new PDF.
      </Alert> : result ? <>
        {registerError && <Alert severity="warning">
          Register rejected. Check the file reference, page numbers and entries. Showing the latest verified calendar.
        </Alert>}
        <Typography variant="caption">Revision {result.revision} · {result.replayed ? 'Recovered locally' :
          result.model_calls ? '1 Mistral call' : 'No model call'}</Typography>
        {result.transfer_cancelled && <Alert severity="info">Pending transfer cancelled.</Alert>}
        {result.draft ? <ReviewDraft draft={result.draft} /> :
          <Alert severity="warning">Manual review needed. Check the receipts and policy sources before proceeding.</Alert>}
        {result.draft?.day_zero && fileReference && (!correction || correction === 'holds') && <HoldUpload fileReference={fileReference}
          replacing={!!result.draft.register} busy={busy} onApply={run} />}
        {result.draft && fileReference && (!correction || correction === 'flags') && <FlagReview policy={policy} sessionId={sessionId} url={url}
          fileReference={fileReference} request={request} busy={busy} onBusy={onBusy} onCancelledTransfer={onCancelledTransfer}
          onSaved={onFlags} onInvalid={onInvalid} />}
      </> : <>
        <Typography variant="body2">Check for missing receipts and prepare the next step for a reviewer.</Typography>
        <FormControlLabel control={<Checkbox size="small" checked={consent} disabled={busy}
          onChange={e => setConsent(e.target.checked)} />} label={<Typography variant="body2">
          Share required and reported document names and training rules with Mistral
        </Typography>} />
        <Typography variant="caption" color="text.secondary">
          Up to one paid call. Dates and amounts stay local. Starting clears a pending transfer.
        </Typography>
        <Button variant="contained" disableElevation disabled={busy || !consent} onClick={() => run()}>
          Review exceptions
        </Button>
      </>}
  </Stack>;
}
