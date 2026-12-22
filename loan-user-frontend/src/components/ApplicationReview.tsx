import { useEffect, useRef, useState, type ReactNode } from 'react';
import { Alert, Box, Button, Checkbox, Chip, CircularProgress, FormControlLabel, Stack, Typography } from '@mui/material';
import UploadFileOutlinedIcon from '@mui/icons-material/UploadFileOutlined';
import TaskAltOutlinedIcon from '@mui/icons-material/TaskAltOutlined';
import { readApplication, readLimits, type Limits } from '../services/application';
import { chatApiUrl } from '../services/metrics';

const endpoint = chatApiUrl + '/review/application';
type Props = {
  sessionId: string;
  onBusy: (busy: boolean) => void;
  onCancelledTransfer: () => void;
};

// Keep the previous review mounted so inspecting a PDF never discards a paid answer.
export default function ReviewPanel({ children, live, ready, busy, ...props }: Props & {
  children: ReactNode; live: boolean; ready: boolean; busy: boolean;
}) {
  const [limits, setLimits] = useState<Limits>();
  const [application, setApplication] = useState(false);
  useEffect(() => {
    if (!ready) {
      setLimits(undefined);
      setApplication(false);
      return;
    }
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 5000);
    fetch(endpoint, { signal: controller.signal, cache: 'no-store' })
      .then(r => r.ok ? r.json() : undefined)
      .then(value => { if (!controller.signal.aborted) setLimits(readLimits(value)); })
      .catch(() => { /* Older servers offer only the original review. */ })
      .finally(() => window.clearTimeout(timer));
    return () => { controller.abort(); window.clearTimeout(timer); };
  }, [ready]);

  return <>
    {limits && <Stack direction="row" role="group" aria-label="Review mode"
      sx={{ px: 1.5, py: 1, gap: 0.75, borderBottom: 1, borderColor: 'divider', flexWrap: 'wrap' }}>
      <Button size="small" aria-pressed={!application} variant={!application ? 'contained' : 'text'}
        disableElevation disabled={busy} onClick={() => setApplication(false)}>
        {live ? 'Public sources' : 'Examples'}
      </Button>
      <Button size="small" aria-pressed={application} variant={application ? 'contained' : 'text'}
        disableElevation disabled={busy} onClick={() => setApplication(true)}>Application PDF</Button>
    </Stack>}
    <Box sx={{ display: application ? 'none' : 'flex', flexDirection: 'column', flex: 1, minHeight: 0 }}>
      {children}
    </Box>
    {limits && application && <ApplicationReview {...props} limits={limits} busy={busy} />}
  </>;
}

function ApplicationReview({ sessionId, limits, busy, onBusy, onCancelledTransfer }: Props & {
  limits: Limits; busy: boolean;
}) {
  const [file, setFile] = useState<File>();
  const [confirmed, setConfirmed] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<ReturnType<typeof readApplication>>();
  const picker = useRef<HTMLInputElement>(null);
  const active = useRef<AbortController | null>(null);
  const feedback = useRef<HTMLDivElement>(null);
  const maxSize = limits.max_bytes / (1024 * 1024);
  useEffect(() => () => {
    active.current?.abort();
    active.current = null;
    onBusy(false);
  }, [onBusy]);
  useEffect(() => {
    if (error || result) feedback.current?.scrollIntoView({ block: 'nearest' });
  }, [error, result]);

  function choose(next?: File) {
    setConfirmed(false);
    setError('');
    setResult(undefined);
    setFile(undefined);
    if (!next) return;
    if (!/\.pdf$/i.test(next.name) || (next.type && next.type !== 'application/pdf')) {
      setError('Choose a PDF file with a .pdf extension.');
    } else if (!next.size) setError('This file is empty. Choose another PDF.');
    else if (next.size > limits.max_bytes) setError(`Choose a PDF up to ${maxSize} MiB.`);
    else setFile(next);
  }

  async function validate() {
    if (!file || !confirmed || active.current || result) return;
    const controller = new AbortController();
    const id = crypto.randomUUID();
    const timer = window.setTimeout(() => controller.abort(), 25000);
    active.current = controller;
    onBusy(true);
    setError('');
    try {
      const response = await fetch(endpoint, {
        method: 'POST', signal: controller.signal, body: file, redirect: 'error',
        headers: { 'Content-Type': 'application/pdf', 'X-Review-Session': sessionId,
          'X-Review-Request': id, 'X-Training-Only': 'true' },
      });
      if (!response.ok) throw new Error();
      const verified = readApplication(await response.json(), id, file.size, limits);
      if (!verified) throw new Error();
      if (active.current === controller) {
        setResult(verified);
        if (verified.cancelled) onCancelledTransfer();
      }
    } catch {
      if (active.current === controller) setError('Could not verify the file. Check the local service and try again.');
    } finally {
      window.clearTimeout(timer);
      if (active.current === controller) { active.current = null; onBusy(false); }
    }
  }

  const failures = {
    invalid_pdf: 'This PDF is damaged or invalid. Export a new PDF and try again.',
    encrypted: 'Choose an unencrypted PDF. Do not share a password.',
    too_many_pages: `Choose a PDF with at most ${limits.max_pages} pages.`,
    no_text: `No usable text on page${result?.unreadable_pages.length === 1 ? '' : 's'} ${result?.unreadable_pages.join(', ')}. Replace scans or blank pages with a text-based PDF.`,
  };
  return <Box component="section" aria-label="Application document check" sx={{ flex: 1, minHeight: 0, overflowY: 'auto' }}>
    <Stack spacing={1.5} sx={{ p: { xs: 1.5, sm: 2.5 } }}>
      <Stack direction="row" sx={{ gap: 1, flexWrap: 'wrap', alignItems: 'center' }}>
        <Typography component="h2" variant="h6">Check an application</Typography>
        <Chip size="small" variant="outlined" color="primary" label="Local check" />
      </Stack>
      <Typography variant="body2">Use fictional training data only. The file stays on this computer. No AI calls or loan changes.</Typography>
      <Stack spacing={1} sx={{ p: 2, border: '1px dashed', borderColor: 'primary.main', borderRadius: 2,
        alignItems: 'center', textAlign: 'center', bgcolor: '#f5f9fe' }}>
        <UploadFileOutlinedIcon color="primary" fontSize="large" />
        <Typography variant="subtitle2" sx={{ overflowWrap: 'anywhere', maxWidth: '100%' }}>
          {file ? file.name : 'One text-based PDF'}
        </Typography>
        <Typography variant="caption" color="text.secondary">
          {file ? `${Math.ceil(file.size / 1024)} KiB · PDF` : `Up to ${maxSize} MiB · ${limits.max_pages} pages · No passwords`}
        </Typography>
        <input hidden type="file" accept=".pdf,application/pdf" ref={picker} onChange={e => {
          const selected = e.target.files?.[0];
          e.target.value = '';
          if (selected) choose(selected);
        }} />
        <Stack direction="row" spacing={1}>
          <Button size="small" variant="outlined" disabled={busy} onClick={() => picker.current?.click()}>
            {file ? 'Replace PDF' : 'Choose PDF'}
          </Button>
          {file && <Button size="small" disabled={busy} onClick={() => choose()}>Remove</Button>}
        </Stack>
      </Stack>
      {file && !result && <>
        <FormControlLabel control={<Checkbox checked={confirmed} disabled={busy}
          onChange={event => setConfirmed(event.target.checked)} />}
          label={<Typography variant="body2">I confirm this file contains only fictional training data.</Typography>} />
        <Typography variant="caption" color="text.secondary">Starting a check clears any pending transfer. The server discards the PDF after checking it.</Typography>
        <Button variant="contained" disableElevation disabled={busy || !confirmed} onClick={validate}
          startIcon={busy ? <CircularProgress size={16} /> : <TaskAltOutlinedIcon />}>
          {busy ? 'Checking PDF…' : 'Upload and validate'}
        </Button>
      </>}
      <Box ref={feedback} sx={{ overflowWrap: 'anywhere' }}>
        {error && <Alert severity="warning">{error}</Alert>}
        {result?.cancelled && <Alert severity="info" sx={{ mb: 1 }}>Pending transfer cancelled. No loans moved.</Alert>}
        {result && (result.outcome === 'valid'
          ? <Alert role="status" severity="success"><strong>PDF passed validation</strong><br />
              {result.pages === 1 ? '1 page contains usable text.' : `All ${result.pages} pages contain usable text.`} No fields extracted or case saved.
            </Alert>
          : <Alert severity="warning"><strong>Choose a replacement</strong><br />{failures[result.outcome]}</Alert>)}
      </Box>
    </Stack>
  </Box>;
}
