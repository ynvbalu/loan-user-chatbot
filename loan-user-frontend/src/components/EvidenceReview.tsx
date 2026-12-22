import { useEffect, useRef, useState } from 'react';
import { Alert, Box, Button, Chip, CircularProgress, Stack, TextField, Typography } from '@mui/material';
import PlayArrowRoundedIcon from '@mui/icons-material/PlayArrowRounded';
import { useDispatch } from 'react-redux';
import type { AppDispatch } from '../store';
import { chatApiUrl, metricsApi } from '../services/metrics';
import { financialAgency, financialLabel, isFinancialSource, type FinancialSource } from '../services/financial';
import { readEvidence } from '../services/review';
import FinancialSources from './FinancialSources';
import RetrievalDetails from './RetrievalDetails';

interface Props {
  choices: FinancialSource[];
  ready: boolean;
  sessionId: string;
  onBusy: (value: boolean) => void;
  onCancelledTransfer: () => void;
}

type Validation = NonNullable<NonNullable<ReturnType<typeof readEvidence>>['validation']>;

function ValidationChecks({ validation }: { validation: Validation }) {
  const { checks, revision } = validation;
  if (!checks.length) return null;
  const stopped = checks.some(check => !check.output_valid);
  return (
    <Box component="details" sx={{ mt: 0.75 }}>
      <Typography component="summary" variant="body2" sx={{ cursor: 'pointer', display: 'list-item',
        color: stopped ? 'warning.dark' : 'primary.dark', fontWeight: 600 }}>
        Validation checks · {stopped ? 'Review stopped' : 'Passed'}
      </Typography>
      <Stack spacing={0.75} sx={{ mt: 0.75 }}>
        <Typography variant="caption" color="text.secondary">
          Review revision {revision} · Checks apply to the data exchanged at each step.
        </Typography>
        {checks.map(({ worker, count, input_valid, output_valid }) => (
          <Box key={worker} sx={{ bgcolor: 'background.paper', px: 1, py: 0.75, borderRadius: 1 }}>
            <Typography variant="body2" sx={{ fontWeight: 600 }}>
              {worker === 'retrieve' ? 'Document retrieval' : 'Evidence assessment'}
            </Typography>
            <Typography variant="body2" color={output_valid ? 'success.dark' : 'warning.dark'}>
              {!input_valid ? 'Input rejected · Step skipped' : !output_valid ? 'Input valid · Output rejected'
                : worker === 'retrieve' ? `Input valid · ${count} passage${count === 1 ? '' : 's'} passed source checks`
                : count ? `Input valid · ${count} passage${count === 1 ? '' : 's'} selected from the verified results`
                : 'Input valid · No supporting passage selected'}
            </Typography>
          </Box>
        ))}
      </Stack>
    </Box>
  );
}

export default function EvidenceReview({ choices, ready, sessionId, onBusy, onCancelledTransfer }: Props) {
  const [source, setSource] = useState(choices[0]);
  const [question, setQuestion] = useState('');
  const [result, setResult] = useState<ReturnType<typeof readEvidence>>();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [retry, setRetry] = useState<{ id: string; created: number }>();
  const controller = useRef<AbortController | null>(null);
  const output = useRef<HTMLDivElement>(null);
  const dispatch = useDispatch<AppDispatch>();
  const supported = choices.includes(source);

  useEffect(() => () => {
    controller.current?.abort();
    controller.current = null;
  }, []);
  useEffect(() => {
    if (result || error) output.current?.scrollIntoView({ block: 'start' });
  }, [result, error]);

  function clearResult() {
    setResult(undefined);
    setRetry(undefined);
    setError('');
  }

  async function start() {
    if (controller.current || !ready || !supported || !question.trim()) return;
    const request = retry ?? { id: crypto.randomUUID(), created: Date.now() };
    if (Date.now() - request.created >= 3600000) {
      clearResult();
      setError('Retry expired. Start a new review if needed.');
      return;
    }
    const active = new AbortController();
    controller.current = active;
    const timer = window.setTimeout(() => active.abort(), 75000);
    clearResult();
    onBusy(true);
    setBusy(true);
    try {
      const response = await fetch(chatApiUrl + '/review/evidence', {
        method: 'POST', signal: active.signal, headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId, request_id: request.id, financial_source: source,
          text: question.trim(), ...(retry && { replay_only: true }) }),
      });
      if (controller.current !== active) return;
      if (!response.ok) {
        if (response.status === 410 && retry) {
          setError('No saved result remains. A new live review will make a paid search.');
          return;
        }
        if (!retry && (response.status >= 500 || response.status === 408)) {
          setRetry(request);
          setError('Review interrupted. Retry checks for a saved result without running another search.');
          return;
        }
        setError(response.status === 422 ? 'Check the source and shorten your question.'
          : 'Review unavailable. No automatic retry was made. Starting again may incur charges.');
        return;
      }
      const review = readEvidence(await response.json(), source, request.id);
      if (!review || (retry && !review.replayed)) throw new Error('Unverified review');
      if (controller.current !== active) return;
      setResult(review);
      if (review.cancelled) onCancelledTransfer();
    } catch {
      if (controller.current === active) {
        setRetry(request);
        setError('No verified result received. Retry checks for a saved result without running another search.');
      }
    } finally {
      window.clearTimeout(timer);
      dispatch(metricsApi.util.invalidateTags(['Metrics']));
      if (controller.current === active) {
        controller.current = null;
        setBusy(false);
        onBusy(false);
      }
    }
  }

  return (
    <Box component="section" aria-label="Public document review" sx={{ flex: 1, minHeight: 0, overflowY: 'auto' }}>
      <Stack spacing={1.5} sx={{ p: { xs: 1.5, sm: 2.5 } }}>
        <Stack direction="row" sx={{ alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
          <Typography component="h2" variant="h6" sx={{ fontWeight: 600 }}>Public document review</Typography>
          <Chip size="small" color="primary" variant="outlined" label="LangGraph · Mistral" />
        </Stack>
        <Typography variant="body2" color="text.secondary">
          Ask about the selected edition. Use public information only. Each new review makes paid calls.
        </Typography>
        <TextField select size="small" label="Review source" id="review-source" value={source}
          disabled={busy || !ready} helperText={financialAgency(source)}
          slotProps={{ select: { native: true }, inputLabel: { shrink: true } }}
          onChange={event => {
            const next = event.target.value;
            if (isFinancialSource(next) && choices.includes(next)) {
              setSource(next);
              setQuestion('');
              clearResult();
            }
          }}>
          {!supported && <option disabled value={source}>{financialLabel(source, true)}</option>}
          {choices.map(key => <option key={key} value={key}>{financialLabel(key, true)}</option>)}
        </TextField>
        {ready && !supported && <Alert severity="warning">This review source is unavailable. Reopen chat to check again.</Alert>}
        {source === 'historical_manual' && <Typography color="warning.dark" variant="body2">
          Archived manual for historical reference only.
        </Typography>}
        <TextField multiline minRows={2} maxRows={4} size="small" label="Public question"
          disabled={busy} value={question} onChange={event => { setQuestion(event.target.value); clearResult(); }} />
        <Stack direction="row" sx={{ alignItems: 'center', flexWrap: 'wrap', gap: 1 }}>
          <Typography variant="caption" color="text.secondary" sx={{ flex: '1 1 160px' }}>
            Starting clears any pending transfer. No loans move.
          </Typography>
          <Button variant="contained" disableElevation disabled={busy || !ready || !supported || !question.trim()} onClick={start}
            startIcon={busy ? <CircularProgress size={16} /> : <PlayArrowRoundedIcon />}>
            {busy ? 'Reviewing…' : retry ? 'Retry review' : result ? 'Run again' : 'Start live review'}
          </Button>
        </Stack>
        <Box ref={output} role="status" aria-live="polite" sx={{ scrollMarginTop: 12 }}>
          {error && <Alert severity="warning">{error}</Alert>}
          {result && <Stack spacing={1}>
            {result.cancelled && <Alert severity="info">Pending transfer cancelled. No loans moved.</Alert>}
            <Box sx={{ bgcolor: '#f1f6fc', p: 1.25, borderRadius: 2 }}>
              <Typography variant="subtitle2" sx={{ fontWeight: 600 }}>
                {result.path.labels.join(' → ')}
              </Typography>
              <Typography variant="caption" color="text.secondary">
                {result.replayed ? 'Replayed result' : 'New review'} · {result.calls} Mistral model {result.calls === 1 ? 'call' : 'calls'} · {(result.ms / 1000).toFixed(2)} s
              </Typography>
              {result.path.reasons && <Box component="details" sx={{ mt: 0.75 }}>
                <Typography component="summary" variant="body2"
                  sx={{ cursor: 'pointer', display: 'list-item', color: 'primary.dark', fontWeight: 600 }}>
                  Supervisor decisions
                </Typography>
                <Stack component="ol" spacing={0.5} sx={{ my: 0.75, pl: 2.5 }}>
                  {result.path.reasons.map((reason, index) => (
                    <Typography component="li" variant="body2" key={result.path.labels[index]}>
                      <strong>{result.path.labels[index]}</strong> · {reason}
                    </Typography>
                  ))}
                </Stack>
              </Box>}
              {result.validation && <ValidationChecks validation={result.validation} />}
            </Box>
            <Typography variant="body2">{result.reply.text}</Typography>
            {result.reply.financial && <FinancialSources evidence={result.reply.financial} />}
            {result.reply.retrieval && <RetrievalDetails details={result.reply.retrieval} />}
          </Stack>}
        </Box>
      </Stack>
    </Box>
  );
}
