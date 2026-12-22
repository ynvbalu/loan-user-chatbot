import { useEffect, useRef, useState, type ReactNode } from 'react';
import { Alert, Box, Button, Checkbox, Chip, CircularProgress, FormControlLabel, Stack, Typography } from '@mui/material';
import UploadFileOutlinedIcon from '@mui/icons-material/UploadFileOutlined';
import TaskAltOutlinedIcon from '@mui/icons-material/TaskAltOutlined';
import { localApplicationEndpoint, readApplication, readLimits, type Limits } from '../services/application';
import { chatApiUrl } from '../services/metrics';
import ApplicationExtraction from './ApplicationExtraction';

const endpoint = localApplicationEndpoint(chatApiUrl, window.location.origin);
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
    if (!ready || !endpoint) {
      setLimits(undefined);
      setApplication(false);
      return;
    }
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 5000);
    fetch(endpoint, { signal: controller.signal, cache: 'no-store', redirect: 'error' })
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
  const [recoverId, setRecoverId] = useState<string>();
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
    setRecoverId(undefined);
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
    if (!endpoint || !file || !confirmed || active.current || result) return;
    const controller = new AbortController();
    const id = recoverId ?? crypto.randomUUID();
    const timer = window.setTimeout(() => controller.abort(), 25000);
    active.current = controller;
    onBusy(true);
    setError('');
    try {
      const options = { signal: controller.signal, redirect: 'error', cache: 'no-store' } as const;
      const headers = { 'X-Review-Session': sessionId, 'X-Review-Request': id };
      const response = recoverId
        ? await fetch(endpoint + '/receipt', { ...options, headers })
        : await fetch(endpoint, {
          ...options, method: 'POST', body: file,
          headers: { ...headers, 'Content-Type': 'application/pdf', 'X-Training-Only': 'true' },
        });
      if (active.current !== controller) return;
      if (recoverId && response.status === 410) {
        setRecoverId(undefined);
        setConfirmed(false);
        setError('No saved result. Confirm the file again to start a new check.');
        return;
      }
      if (!response.ok) throw new Error();
      const verified = readApplication(await response.json(), id, file.size, limits, !!recoverId);
      if (!verified) throw new Error();
      if (active.current === controller) {
        setResult(verified);
        if (verified.cancelled) onCancelledTransfer();
      }
    } catch {
      if (active.current === controller) {
        setRecoverId(id);
        setError('Could not verify the result. Recover it without uploading again or changing a pending transfer.');
      }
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
      <Typography variant="body2">Use fictional training data only. Validation stays on this computer and makes no AI calls.</Typography>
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
      {file && !result && !recoverId && <>
        <FormControlLabel control={<Checkbox checked={confirmed} disabled={busy}
          onChange={event => setConfirmed(event.target.checked)} />}
          label={<Typography variant="body2">I confirm this file contains only fictional training data.</Typography>} />
        <Typography variant="caption" color="text.secondary">Starting a check clears any pending transfer. The server discards the PDF after checking it.</Typography>
      </>}
      {file && !result && <Button variant="contained" disableElevation disabled={busy || !confirmed} onClick={validate}
          startIcon={busy ? <CircularProgress size={16} /> : <TaskAltOutlinedIcon />}>
          {busy ? 'Checking PDF…' : recoverId ? 'Recover result' : 'Upload and validate'}
      </Button>}
      <Box ref={feedback} sx={{ overflowWrap: 'anywhere' }}>
        {error && <Alert severity="warning">{error}</Alert>}
        {result?.cancelled && <Alert severity="info" sx={{ mb: 1 }}>Pending transfer cancelled. No loans moved.</Alert>}
        {result && (result.outcome === 'valid'
          ? <Alert role="status" severity="success"><strong>PDF passed validation</strong><br />
              {result.pages === 1 ? '1 page contains usable text.' : `All ${result.pages} pages contain usable text.`}
            </Alert>
          : <Alert severity="warning"><strong>Choose a replacement</strong><br />{failures[result.outcome]}</Alert>)}
      </Box>
      {endpoint && file && result?.outcome === 'valid' && result.pages !== null &&
        <ApplicationExtraction key={result.requestId} endpoint={endpoint} sessionId={sessionId}
          validationId={result.requestId} file={file} pages={result.pages} busy={busy} onBusy={onBusy}
          onCancelledTransfer={onCancelledTransfer} />}
    </Stack>
  </Box>;
}
