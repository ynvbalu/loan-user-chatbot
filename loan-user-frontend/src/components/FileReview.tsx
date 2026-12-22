import { useEffect, useRef, useState } from 'react';
import { Alert, Box, Button, Chip, CircularProgress, Typography } from '@mui/material';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import InsertDriveFileOutlinedIcon from '@mui/icons-material/InsertDriveFileOutlined';
import FindInPageOutlinedIcon from '@mui/icons-material/FindInPageOutlined';
import ReplayIcon from '@mui/icons-material/Replay';
import CloudOffOutlinedIcon from '@mui/icons-material/CloudOffOutlined';
import ArrowForwardIcon from '@mui/icons-material/ArrowForward';
import { chatApiUrl } from '../services/metrics';
import { readReview, samples, type ReviewStep, type Sample } from '../services/review';

const icons = {
  complete: InsertDriveFileOutlinedIcon, missing: FindInPageOutlinedIcon,
  retry: ReplayIcon, outage: CloudOffOutlinedIcon,
};

const titles = {
  intake: 'Document intake', policy: 'Policy lookup', draft: 'Draft prepared',
  needs_evidence: 'Missing evidence', manual_review: 'Manual review needed',
};

interface Props {
  choices: Sample[];
  ready: boolean;
  sessionId: string;
  onBusy: (value: boolean) => void;
  onCancelledTransfer: () => void;
}

export default function FileReview({ choices, ready, sessionId, onBusy, onCancelledTransfer }: Props) {
  const [scenario, setScenario] = useState<Sample>(choices.includes('missing') ? 'missing' : choices[0]);
  const [steps, setSteps] = useState<ReviewStep[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState<string>();
  const [cancelled, setCancelled] = useState(false);
  const supported = choices.includes(scenario);
  const active = useRef<AbortController | null>(null);
  const result = useRef<HTMLDivElement>(null);

  useEffect(() => () => {
    active.current?.abort();
    active.current = null;
  }, []);

  useEffect(() => {
    if (steps.length || error) result.current?.scrollIntoView({ block: 'nearest' });
  }, [steps, error]);

  async function start() {
    if (active.current || !ready || !supported) return;
    const id = retry ?? crypto.randomUUID();
    const controller = new AbortController();
    active.current = controller;
    const timer = window.setTimeout(() => controller.abort(), 15000);
    onBusy(true);
    setBusy(true);
    setError('');
    setSteps([]);
    try {
      const response = await fetch(chatApiUrl + '/review/start', {
        method: 'POST', signal: controller.signal, headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId, request_id: id, scenario }),
      });
      if (active.current !== controller) return;
      if (!response.ok) {
        setRetry(undefined);
        setError(response.status === 404 ? 'File review is unavailable. Reopen chat to refresh.'
          : 'Review could not start. Check the sample and start a new review.');
        return;
      }
      const review = readReview(await response.json(), scenario, id);
      if (!review) throw new Error('Invalid review');
      if (active.current !== controller) return;
      setRetry(undefined);
      setSteps(review.steps);
      if (review.transferCancelled) {
        setCancelled(true);
        onCancelledTransfer();
      }
    } catch {
      if (active.current === controller) {
        setRetry(id);
        setError('No verified result received. Retry this review to check the same request.');
      }
    } finally {
      window.clearTimeout(timer);
      if (active.current === controller) {
        active.current = null;
        setBusy(false);
        onBusy(false);
      }
    }
  }

  return (
    <Box component="section" aria-label="File review" sx={{ display: 'flex', flexDirection: 'column', minHeight: 0, flex: 1 }}>
      <Box sx={{ overflowY: 'auto', flex: 1, px: { xs: 1.5, sm: 2.5 }, py: { xs: 1, sm: 2 } }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
          <Typography variant="h6" component="h2" sx={{ fontWeight: 600, fontSize: { xs: 16, sm: 20 } }}>Business loan review</Typography>
          <Chip size="small" color="primary" variant="outlined" label="Scripted demo" />
        </Box>
        <Typography variant="body2" color="text.secondary" sx={{ mt: 0.5, mb: 2 }}>
          Choose a sample file. No uploads, paid calls or changes to loans.
        </Typography>
        {ready && !supported && <Alert severity="warning">This sample is unavailable. Reopen chat to check again.</Alert>}
        <Box role="group" aria-label="Sample file" sx={{ display: 'grid', gap: 1,
          gridTemplateColumns: 'repeat(2, minmax(0, 1fr))' }}>
          {choices.map(key => {
            const Icon = icons[key];
            const selected = key === scenario;
            return (
              <Button key={key} aria-pressed={selected} disabled={busy} variant="outlined"
                onClick={() => {
                  if (!selected) {
                    setScenario(key);
                    setSteps([]);
                    setError('');
                    setRetry(undefined);
                  }
                }}
                sx={{ textAlign: 'left', justifyContent: 'flex-start', gap: { xs: 0.25, sm: 1 },
                  minHeight: 44, p: { xs: 0.75, sm: 1.4 }, borderRadius: 2,
                  color: selected ? 'primary.dark' : 'text.primary', borderColor: selected ? 'primary.main' : 'divider',
                  bgcolor: selected ? 'action.selected' : 'background.paper' }}>
                <Icon fontSize="small" sx={{ display: { xs: 'none', sm: 'block' } }} />
                <Box component="span" sx={{ flex: 1 }}>
                  <Typography component="span" variant="body2" sx={{ fontWeight: 600, fontSize: { xs: 13, sm: 14 } }}>{samples[key].name}</Typography>
                  <Typography sx={{ display: { xs: 'none', sm: 'block' } }} component="span" variant="caption" color="text.secondary">
                    {samples[key].description}
                  </Typography>
                </Box>
                {selected && <CheckCircleIcon sx={{ fontSize: { xs: 16, sm: 20 } }} color="primary" />}
              </Button>
            );
          })}
        </Box>
        {!steps.length && !error && !busy && (
          <Box sx={{ mt: 2.5, p: 2, bgcolor: '#f5f8fc', borderRadius: 2 }}>
            <Typography variant="subtitle2">How the review works</Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
              The graph checks the application form, income summary, business profile and cash-flow summary.
              If an item is missing, it stops and asks for it.
            </Typography>
            <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
              A complete file goes to the sample policy lookup. If both attempts time out, the graph requests manual review.
            </Typography>
          </Box>
        )}
        <Box ref={result} role="status" aria-live="polite" aria-atomic="true" sx={{ mt: 1.5 }}>
          {error && <Alert severity="warning">{error}</Alert>}
          {steps.length > 0 && <>
            <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>Review steps · {samples[scenario].name}</Typography>
            <Box component="ol" sx={{ listStyle: 'none', p: 0, m: 0, mt: 1 }}>
              {steps.map(({ node, detail, check }, index) => {
                const last = index === steps.length - 1;
                const tone = node === 'draft' ? 'success' : last ? 'warning' : 'primary';
                return (
                  <Box component="li" key={index} sx={{ display: 'flex', gap: 1, alignItems: 'flex-start', p: { xs: 0.75, sm: 1.25 },
                    borderRadius: 2, bgcolor: last ? (node === 'draft' ? '#edf7ed' : '#fff4e5') : undefined }}>
                    <Box component="span" sx={{ display: 'grid', placeItems: 'center', width: 24, height: 24,
                      flexShrink: 0, borderRadius: '50%', bgcolor: tone + '.dark', color: 'white', fontSize: 13 }}>
                      {index + 1}
                    </Box>
                    <Box>
                      <Typography variant="body2" sx={{ fontWeight: 600 }}>{index === 2 && node === 'policy' ? 'Policy retry' : titles[node]}</Typography>
                      <Typography variant="body2" sx={{ overflowWrap: 'anywhere' }}>{detail}</Typography>
                      {check && <Typography variant="caption" color={check.output_valid ? 'success.dark' : 'warning.dark'}>
                        {check.output_valid ? 'Input and output checked' :
                          check.input_valid ? 'Output rejected' : 'Input rejected'}
                      </Typography>}
                    </Box>
                  </Box>
                );
              })}
            </Box>
          </>}
        </Box>
      </Box>
      <Box sx={{ px: { xs: 1.5, sm: 2.5 }, py: { xs: 1, sm: 1.75 }, borderTop: 1, borderColor: 'divider',
        display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
        <Typography variant="caption" color="text.secondary" sx={{ flex: '1 1 180px' }}>
          {cancelled ? 'Pending transfer cancelled. No loans moved.' : 'Starting a review clears any pending transfer confirmation.'}
        </Typography>
        <Button variant="contained" disableElevation disabled={busy || !ready || !supported} onClick={start} sx={{ width: { xs: '100%', sm: 'auto' } }}
          endIcon={busy ? <CircularProgress size={16} /> : <ArrowForwardIcon />}>
          {busy ? 'Reviewing…' : retry ? 'Retry review' : steps.length ? 'Run again' : 'Start review'}
        </Button>
      </Box>
    </Box>
  );
}
