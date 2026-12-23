import { useEffect, useRef, useState } from 'react';
import { Alert, Box, Button, Checkbox, FormControlLabel, LinearProgress, Stack, Typography } from '@mui/material';
import RuleOutlinedIcon from '@mui/icons-material/RuleOutlined';
import type { Answers } from '../services/clarifications';
import type { ExtractedField } from '../services/extraction';
import { issues, readPolicy, type Checklist, type Edition, type PolicyResult } from '../services/policy';

type Props = {
  data: Answers; fields: ExtractedField[]; url: string; sessionId: string;
  result?: PolicyResult; onResult: (result: PolicyResult) => void;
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

function Findings({ report }: { report: Checklist }) {
  const last = report.items.find(item => item.received === report.complete_date);
  const missing = report.items.filter(item => !item.received);
  return <>
    <Box role="status">
      <Typography variant="body2" sx={{ fontWeight: 700 }} color={missing.length ? 'warning.dark' : 'success.dark'}>
        {report.items.length - missing.length} of {report.items.length} receipts cited
      </Typography>
      <Typography variant="body2">{report.product} · Page {report.product_page} · {report.owner}</Typography>
    </Box>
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
    {report.items.map(item => <Stack direction="row" key={item.name} sx={{ justifyContent: 'space-between',
      flexWrap: 'wrap', gap: 0.25, pt: 0.5, borderTop: 1, borderColor: 'divider' }}>
      <Typography variant="body2">{item.name}</Typography>
      <Typography variant="body2" color={item.page ? 'text.secondary' : 'warning.dark'} sx={{ fontWeight: 600 }}>
        {item.page ? item.received + ' · Page ' + item.page : 'Missing receipt'}
      </Typography>
    </Stack>)}
    {missing.length ? <Alert severity="warning">
      Request {missing.map(i => i.name).join(', ')} with receipt dates. Replace the PDF and check again.
      Timing is on hold until the list is complete.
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

export default function ApplicationPolicy({ data, fields, url, sessionId, result, onResult, busy, onBusy,
  onCancelledTransfer, onRefresh }: Props) {
  const [consent, setConsent] = useState(false);
  const [phase, setPhase] = useState<'idle' | 'pending' | 'recover' | 'expired' | 'stale'>('idle');
  const active = useRef<AbortController | null>(null);
  const top = useRef<HTMLDivElement>(null);

  useEffect(() => () => { active.current?.abort(); active.current = null; }, []);
  useEffect(() => {
    if (result || phase !== 'idle') top.current?.scrollIntoView({ block: 'start' });
  }, [result, phase]);

  async function run() {
    const recovering = phase === 'recover';
    if (busy || active.current || result || (!recovering && !consent)) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 65000);
    active.current = controller;
    onBusy(true);
    setPhase('pending');
    const headers = { 'X-Review-Session': sessionId, 'X-Review-Request': data.extraction_id,
      'X-Validation-Request': data.validation_id };
    try {
      const response = await fetch(recovering ? url + '?revision=' + data.revision : url, {
        signal: controller.signal, cache: 'no-store', redirect: 'error',
        ...(recovering ? { headers } : { method: 'POST', body: JSON.stringify({ revision: data.revision }),
          headers: { ...headers, 'Content-Type': 'application/json', 'X-Share-Policy-Product': 'mistral' } }),
      });
      if (active.current !== controller) return;
      if (response.status === 410) { setPhase('expired'); return; }
      if ([409, 422].includes(response.status)) { setPhase('stale'); return; }
      const checked = response.ok && readPolicy(await response.json(), data, fields, recovering);
      if (!checked) throw new Error();
      if (active.current === controller) {
        onResult(checked);
        setPhase('idle');
        if (checked.transfer_cancelled) onCancelledTransfer();
      }
    } catch {
      if (active.current === controller) setPhase('recover');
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
    {result ? <>
      <Typography variant="caption" color="text.secondary">
        {result.replayed ? 'Recovered · No new call' : result.model_calls ? '1 Mistral call' : 'No model call'}
        {' · '}{result.issue ? 'Manual review' : result.checklist?.business_days ? 'Checklist complete' : 'Evidence needed'}
      </Typography>
      {result.transfer_cancelled && <Alert severity="info">Pending transfer cancelled.</Alert>}
      {result.issue && <Alert severity="warning">{issues[result.issue]}</Alert>}
      {result.checklist && <Findings report={result.checklist} />}
    </> : phase === 'pending' ? <LinearProgress aria-label="Checking policy" />
      : phase === 'expired' ? <Alert severity="warning">No saved policy result. Validate and extract the PDF again.</Alert>
      : phase === 'stale' ? <Button onClick={onRefresh} disabled={busy}>Reload latest intake</Button>
      : phase === 'recover' ? <>
        <Alert severity="warning">Could not verify the result. Recovery checks for a saved response only.</Alert>
        <Button onClick={run} disabled={busy}>Recover policy result</Button>
      </> : <>
        <Typography variant="body2">Match the product and application date to a checklist. A complete file also gets a dated timing rule.</Typography>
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
