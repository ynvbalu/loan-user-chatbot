import { useEffect, useRef, useState } from 'react';
import { Alert, Box, Button, Checkbox, FormControlLabel, LinearProgress, Stack, Typography } from '@mui/material';
import OutlinedFlagIcon from '@mui/icons-material/OutlinedFlag';
import { issues, readFlags, type FlagResult } from '../services/flags';
import { MAX_FLAG_REPORTS, type PolicyResult } from '../services/policy';
import type { RequestEvidence } from '../services/referral';
import ReferralRole from './ReferralRole';

const unconfirmed = 'Could not confirm this assessment. Check for a saved report.';

type Props = {
  policy: PolicyResult; sessionId: string; url: string; busy: boolean; fileReference: string;
  onBusy: (value: boolean) => void; onSaved: (version: number, urgent: boolean) => void;
  onCancelledTransfer: () => void; onInvalid: (restoreFocus: boolean) => void;
  request: RequestEvidence;
};

export function SavedCriticalWarning({ version }: { version: number }) {
  return <Alert severity="error"><strong>Immediate human attention</strong>
    <div>Report v{version} flagged a critical exception. Contact a reviewer now and confirm the latest record.</div>
  </Alert>;
}

function Findings({ result, request }: { result: FlagResult; request: RequestEvidence }) {
  const current = result.assessments[result.version - 1];
  const { report, tier, open_ids: open, closed_ids: closed, disputed_ids: disputed } = current;
  return <Stack spacing={0.75} sx={{ '& summary': { cursor: 'pointer', color: 'primary.main', typography: 'body2' } }}>
    <Typography variant="caption">Report v{result.version} · {report.assessed} · {result.replayed ?
      'Recovered locally' : 'Checked locally'} · No model call</Typography>
    {current.urgent && <Alert severity="error"><strong>Immediate human attention</strong>
      <div>Critical exception reported. Contact a reviewer now. No notification was sent.</div>
    </Alert>}
    <Box sx={{ bgcolor: 'action.hover', borderLeft: 3, borderRadius: 1.5, p: 1.25,
      borderColor: tier ? (tier === 'High' ? 'error.main' : 'info.main') : 'warning.main' }}>
      <Typography variant="subtitle2">{tier ? tier + ' · ' + open.length + ' distinct open flag' +
        (open.length === 1 ? '' : 's') : 'Tier unassigned'}</Typography>
      {tier && <Typography variant="body2">{current.urgent ?
        'Critical override takes priority over the count.' : 'Based on distinct open IDs. Repeated IDs count once.'}</Typography>}
      {open.length > 0 && <Typography variant="body2">Open · {open.join(', ')}</Typography>}
      {closed.length > 0 && <Typography variant="body2">Closed before assessment · {closed.join(', ')}</Typography>}
      {disputed.length > 0 && <Typography variant="body2">Disputed · {disputed.join(', ')}</Typography>}
      {current.problems.map(issue => <Typography variant="body2" key={issue}>{issues[issue]}</Typography>)}
      {!tier && <Typography variant="body2" sx={{ fontWeight: 600 }}>Request the latest signed training report.</Typography>}
    </Box>
    <ReferralRole result={result} request={request} />
    <details>
      <summary>Flag evidence · {report.rows.length} {report.rows.length === 1 ? 'entry' : 'entries'}</summary>
      {report.rows.map((row, i) => <Typography key={i} variant="body2" sx={{ py: 0.25 }}>
        {row.key} · {row.value}{row.closed && ' ' + row.closed} · Page {row.page}
      </Typography>)}
    </details>
    <details>
      <summary>RISK-008 v{result.edition.version} · Training rules</summary>
      {result.clauses.map(c => <Box key={c.section} sx={{ py: 0.5 }}>
        <Typography variant="subtitle2">§{c.section} · {c.heading} · Page {c.page}</Typography>
        <Typography variant="body2" sx={{ whiteSpace: 'pre-line' }}>{c.quote}</Typography>
      </Box>)}
    </details>
    {result.version > 1 && <details>
      <summary>Assessment history · {result.version - 1} superseded</summary>
      {result.assessments.slice(0, -1).map((a, i) => <Box key={i} sx={{ py: 0.5 }}>
        <Typography variant="body2">v{i + 1} · {a.report.assessed} · {a.tier ?? 'Tier unassigned'}
          {a.urgent && ' · Critical reported'}</Typography>
        <Typography variant="caption">{a.problems.map(issue => issues[issue]).join(' ') ||
          'Distinct open IDs · ' + (a.open_ids.join(', ') || 'None')}</Typography>
      </Box>)}
    </details>}
    {result.transfer_cancelled && <Alert severity="info">Pending transfer cancelled.</Alert>}
  </Stack>;
}

export default function FlagReview({ policy, sessionId, url, busy, onBusy, onSaved, onInvalid,
  onCancelledTransfer, fileReference, request }: Props) {
  const [result, setResult] = useState<FlagResult>();
  const [editing, setEditing] = useState(false);
  const [file, setFile] = useState<File>();
  const [confirmed, setConfirmed] = useState(false);
  const [error, setError] = useState('');
  const [running, setRunning] = useState(false);
  const active = useRef<AbortController | null>(null);
  const panel = useRef<HTMLDivElement>(null);
  const invalid = file && (!file.name.toLowerCase().endsWith('.pdf') || !file.size || file.size > 5 * 1024 * 1024);
  useEffect(() => () => { active.current?.abort(); active.current = null; }, []);

  function close() {
    setEditing(false);
    setFile(undefined);
    setConfirmed(false);
  }

  async function run(pdf?: File) {
    if (busy || active.current || (pdf && (!confirmed || invalid))) return;
    const controller = new AbortController();
    active.current = controller;
    const timer = window.setTimeout(() => controller.abort(), 30000);
    const restore = panel.current?.contains(document.activeElement) ?? false;
    setRunning(true);
    onBusy(true);
    try {
      const path = url + '/exceptions/flags?revision=' + policy.revision + (pdf ? '&version=' + policy.flag_version : '');
      const response = await fetch(path, {
        method: pdf ? 'PUT' : 'GET', body: pdf, cache: 'no-store', redirect: 'error', signal: controller.signal,
        headers: { 'X-Review-Session': sessionId, 'X-Review-Request': policy.extraction_id,
          'X-Validation-Request': policy.validation_id,
          ...(pdf && { 'Content-Type': 'application/pdf', 'X-Training-Only': 'true' }) },
      });
      if (active.current !== controller) return;
      if ([409, 410, 412, 503, 504].includes(response.status)) return onInvalid(restore);
      setResult(undefined);
      if (!pdf && response.status === 404 && !policy.flag_version) {
        return setError('No report was saved. Check the PDF and try again.');
      }
      if (response.status === 424) return setError('Cannot verify RISK-008. Ask the policy owner to check the rules.');
      if (pdf && [400, 413, 415, 422].includes(response.status)) {
        return setError('Report rejected. Check the file reference, dates, page order and entries.');
      }
      const data = response.ok && await response.json();
      if (active.current !== controller) return;
      // A concurrent hold edit invalidates the date. Rechecking just the flags
      // would keep comparing them with the same stale calendar.
      if (data && data.hold_version !== policy.hold_version) return onInvalid(restore);
      const checked = readFlags(data, policy, fileReference, !pdf);
      if (!checked) throw new Error();
      if (active.current !== controller) return;
      setError('');
      setResult(checked);
      onSaved(checked.version, checked.assessments[checked.version - 1].urgent);
      if (checked.transfer_cancelled) onCancelledTransfer();
    } catch {
      if (active.current === controller) {
        setResult(undefined);
        setError(unconfirmed);
      }
    } finally {
      window.clearTimeout(timer);
      if (active.current === controller) {
        active.current = null;
        close();
        setRunning(false);
        onBusy(false);
        if (restore && document.activeElement === document.body) panel.current?.focus({ preventScroll: true });
      }
    }
  }

  return <Stack ref={panel} component="section" aria-label="Exception flags" tabIndex={-1} spacing={0.75}
    aria-busy={running} sx={{ pt: 1.5, borderTop: 1, borderColor: 'divider', position: 'relative' }}>
    <Stack direction="row" spacing={0.75} sx={{ alignItems: 'center' }}>
      <OutlinedFlagIcon color="primary" fontSize="small" />
      <Typography variant="subtitle2" component="h5">Exception flags · {fileReference}</Typography>
    </Stack>
    {policy.flag_urgent && (!result || editing) && <SavedCriticalWarning version={policy.flag_version} />}
    {/* Keep the disabled form in place. A short request must not collapse the scroll area. */}
    {running && <LinearProgress aria-label="Checking flags" sx={{ position: 'absolute', inset: '0 0 auto' }} />}
    {editing ? <>
      <Typography variant="body2">Choose the entire dated report. It replaces every entry in the current assessment.</Typography>
      <Box component="input" aria-label="Flag report PDF" type="file" accept=".pdf,application/pdf" disabled={busy}
        sx={{ width: '100%', minWidth: 0, fontSize: '0.85rem', py: 0.75 }}
        onChange={event => { setFile(event.target.files?.[0]); setConfirmed(false); }} />
      {invalid && <Alert severity="warning">Choose a nonempty PDF up to 5 MB.</Alert>}
      <FormControlLabel control={<Checkbox size="small" checked={confirmed} disabled={busy || !file || invalid}
        onChange={event => setConfirmed(event.target.checked)} />}
        label={<Typography variant="body2">I confirm this is the latest signed fictional report for this file</Typography>} />
      <Typography variant="caption">Local check · No model call. Saving clears a pending transfer.</Typography>
      <Stack direction="row" spacing={1} useFlexGap sx={{ flexWrap: 'wrap' }}>
        <Button variant="contained" disableElevation disabled={busy || !file || invalid || !confirmed}
          onClick={() => run(file)}>Reconcile flags</Button>
        <Button disabled={busy} onClick={close}>Cancel</Button>
      </Stack>
    </> : <>
      {error && <Alert severity="warning">{error}</Alert>}
      {result ? <Findings result={result} request={request} /> :
        <Typography variant="body2">{policy.flag_version ? 'A flag review is saved. Recover it to check the latest tier.' :
          error ? 'Tier and role withheld until verification.' : 'No flag report · Tier unassigned. Role withheld. Request a dated, signed training report.'}</Typography>}
      {!result && (!!policy.flag_version || error === unconfirmed) &&
        <Button disabled={busy} onClick={() => run()}>Recover flag review</Button>}
      {policy.flag_version < MAX_FLAG_REPORTS ? <Button variant="outlined" disabled={busy} onClick={() => setEditing(true)}>
        {policy.flag_version ? 'Replace flag report' : 'Add flag report'}
      </Button> : <Typography variant="caption">Ten reports saved. Ask a reviewer to continue manually.</Typography>}
      <Typography variant="caption" color="text.secondary">Training guidance only. No approval, assignment or notification.</Typography>
    </>}
  </Stack>;
}
