import { useEffect, useRef, useState } from 'react';
import { Alert, Box, Button, Checkbox, Chip, CircularProgress, FormControlLabel, Stack, Typography } from '@mui/material';
import FindInPageOutlinedIcon from '@mui/icons-material/FindInPageOutlined';
import { readExtraction, type ExtractedField } from '../services/extraction';
import ApplicationClarifications from './ApplicationClarifications';

type Props = {
  endpoint: string; sessionId: string; validationId: string; pages: number; file: File;
  busy: boolean; onBusy: (busy: boolean) => void; onCancelledTransfer: () => void;
};

function FieldRow({ field }: { field: ExtractedField }) {
  const { title, status, evidence, invalid_pages: invalid } = field;
  const values = [...new Set(evidence.map(proof => proof.value))];
  const pages = [...new Set([...evidence.map(proof => proof.page), ...invalid])].sort((a, b) => a - b);
  const issue = status !== 'supported';
  const note = { missing: 'Not found', conflict: 'Conflict', verify: 'Verify', supported: '' }[status];
  return <Box component="details" sx={{ borderTop: 1, borderColor: 'divider', overflowWrap: 'anywhere',
    '& summary': { cursor: 'pointer', py: 1, px: 1.25, color: 'text.secondary' },
    '& summary:hover': { bgcolor: 'action.hover' }, '&[open]': { bgcolor: 'action.hover' } }}>
    <Box component="summary">
      <Box component="span" sx={{ display: 'inline-flex', width: 'calc(100% - 22px)', verticalAlign: 'middle',
        alignItems: 'center', flexWrap: 'wrap', gap: 0.5 }}>
        <Typography component="span" variant="body2" sx={{ flex: '1 1 136px', color: 'text.primary' }}>{title}</Typography>
        {issue && <Typography component="span" variant="caption" sx={{ color: 'warning.dark', fontWeight: 700 }}>{note}</Typography>}
        {values.length > 0 && <Typography component="span" variant="body2" sx={{ fontWeight: 600, color: 'text.primary' }}>
          {values.join(' / ')}
        </Typography>}
        {!!pages.length && <Chip component="span" size="small" variant="outlined" color={issue ? 'warning' : 'primary'}
          label={(pages.length === 1 ? 'Page ' : 'Pages ') + pages.join(', ')} sx={{ height: 'auto', minHeight: 24,
            '& .MuiChip-label': { whiteSpace: 'normal' } }} />}
      </Box>
    </Box>
    <Stack spacing={0.6} sx={{ px: 2, pb: 1.25 }}>
      {evidence.map((proof, i) => <Typography variant="body2" key={i} sx={{ borderLeft: 2,
        borderColor: 'primary.light', pl: 1 }}><strong>Page {proof.page}</strong> · “{proof.quote}”</Typography>)}
      {invalid.map(page => <Typography variant="body2" key={page}>Check the value on page {page}.</Typography>)}
      {status === 'conflict' && <Typography variant="body2">The PDF contains different values. Your selection is recorded separately.</Typography>}
      {status === 'missing' && <Typography variant="body2">No verified evidence found. Check the original PDF.</Typography>}
    </Stack>
  </Box>;
}

export default function ApplicationExtraction({ endpoint, validationId, sessionId, file, pages, busy,
  onBusy, onCancelledTransfer }: Props) {
  const [available, setAvailable] = useState<boolean>();
  const [shareText, setShareText] = useState(false);
  const [result, setResult] = useState<ReturnType<typeof readExtraction>>();
  const [error, setError] = useState('');
  const [retry, setRetry] = useState<string>();
  const [stopped, setStopped] = useState(false);
  const active = useRef<AbortController | null>(null);
  const top = useRef<HTMLDivElement>(null);
  const url = endpoint + '/extract';

  useEffect(() => {
    const probe = new AbortController();
    const timer = window.setTimeout(() => probe.abort(), 5000);
    fetch(url, { signal: probe.signal, redirect: 'error', cache: 'no-store' })
      .then(response => response.ok ? response.json() : null)
      .then(value => setAvailable(value?.provider === 'mistral' && value.input === 'page_text'))
      .catch(() => setAvailable(false))
      .finally(() => window.clearTimeout(timer));
    return () => {
      window.clearTimeout(timer);
      probe.abort();
      active.current?.abort();
      active.current = null;
    };
  }, [url]);

  useEffect(() => {
    top.current?.scrollIntoView({ block: result ? 'start' : 'nearest' });
  }, [result, available, error]);

  async function extract() {
    if (active.current || !available || result || stopped || (!retry && !shareText)) return;
    const controller = new AbortController();
    active.current = controller;
    const id = retry ?? crypto.randomUUID();
    const headers = { 'X-Review-Session': sessionId, 'X-Review-Request': id, 'X-Validation-Request': validationId };
    const options = { signal: controller.signal, cache: 'no-store', redirect: 'error' } as const;
    const timer = window.setTimeout(() => controller.abort(), 65000);
    setError('');
    onBusy(true);
    try {
      const response = retry ? await fetch(url + '/receipt', { ...options, headers })
        : await fetch(url, { ...options, method: 'POST', body: file, headers: {
          ...headers, 'Content-Type': 'application/pdf', 'X-Training-Only': 'true', 'X-Share-Page-Text': 'mistral',
        } });
      if (active.current !== controller) return;
      if (response.status === 413) {
        setStopped(true);
        setError('Too much text for extraction. No model call was made. Choose a shorter training PDF and validate it again.');
        return;
      }
      if (response.status === 403) {
        setStopped(true);
        setError('Open the chatbot on localhost to review training files.');
        return;
      }
      if ([404, 409, 410, 422].includes(response.status)) {
        setStopped(true);
        setError('No matching result. Replace the PDF and validate again before starting another extraction.');
        return;
      }
      if (!response.ok) throw new Error();
      const checked = readExtraction(await response.json(), id, validationId, file.size, pages, !!retry);
      if (!checked) throw new Error();
      if (active.current === controller) {
        setResult(checked);
        if (checked.cancelled) onCancelledTransfer();
      }
    } catch {
      if (active.current === controller) {
        setRetry(id);
        setError('Could not verify extraction. Recover the saved result without another upload or model call.');
      }
    } finally {
      window.clearTimeout(timer);
      if (active.current === controller) { active.current = null; onBusy(false); }
    }
  }

  const supported = result?.fields.filter(f => f.status === 'supported').length ?? 0;
  const issues = (result?.fields.length ?? 0) - supported;
  return <Stack ref={top} component="section" aria-label="Application extraction" spacing={1} sx={{ mt: 1.5 }}>
    {available === false && <Typography variant="body2">Field extraction requires Mistral on the local review service.</Typography>}
    {available && <>
      <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>Application extraction</Typography>
      {!result && !stopped && <>
        {!retry && <>
          <Typography variant="body2" color="text.secondary">
            Mistral reads the text on every page to find fields in paragraphs and tables.
            Use fictional files only. Starting extraction clears any pending transfer and can make one paid call.
          </Typography>
          <FormControlLabel control={<Checkbox checked={shareText} disabled={busy}
            onChange={event => setShareText(event.target.checked)} />}
            label={<Typography variant="body2">Send all page text, including values, to Mistral.</Typography>} />
        </>}
        <Button variant="contained" disableElevation disabled={busy || (!retry && !shareText)} onClick={extract}
          startIcon={busy ? <CircularProgress size={16} /> : <FindInPageOutlinedIcon />}>
          {busy ? 'Checking fields…' : retry ? 'Recover extraction' : 'Extract fields with Mistral'}
        </Button>
      </>}
      {error && <Alert severity="warning">{error}</Alert>}
      {result && <>
        <Typography variant="caption" color="text.secondary">
          {result.replayed ? 'Recovered · No new call' : result.calls ? '1 Mistral call' : 'No model call'}
          {' · '}No lending decision or case saved
        </Typography>
        {result.cancelled && <Alert severity="info">The original extraction cancelled a pending transfer.</Alert>}
        {!result.fields.length ? <Alert severity="warning">
          {result.attempted ? 'Could not verify the specialist response. Check the document manually.'
            : 'Could not read the application text. Check the PDF manually.'}
        </Alert> : <>
          {issues > 0 && <ApplicationClarifications url={url + '/clarifications'} sessionId={sessionId}
            validationId={validationId} extractionId={result.id} fields={result.fields}
            busy={busy} onBusy={onBusy} onCancelledTransfer={onCancelledTransfer} />}
          <Typography variant="body2" sx={{ fontWeight: 600 }}>
            Original PDF · {supported} supported {supported === 1 ? 'field' : 'fields'}
          </Typography>
          <Typography variant="caption">Expand a field to check the original words. Verify that each quote supports the model’s interpretation.</Typography>
          <Box sx={{ border: 1, borderColor: 'divider', borderTop: 0, borderRadius: 1 }}>
            {result.fields.map(field => <FieldRow key={field.key} field={field} />)}
          </Box>
        </>}
        <Box component="details" sx={{ '& summary': { cursor: 'pointer', py: 1, typography: 'body2' } }}>
          <summary>Supervisor decisions</summary>
          <Typography variant="body2">Original review · Validated PDF → Extraction specialist → {result.fields.length
            ? issues ? 'Check missing or disputed values' : 'Show cited fields' : 'Manual review'}.</Typography>
          <Typography variant="caption">Mistral proposes fields. Python checks the cited text and values. The supervisor routes the result.</Typography>
        </Box>
      </>}
    </>}
  </Stack>;
}
