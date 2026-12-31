import { useEffect, useRef, useState } from 'react';
import { Alert, Box, Button, LinearProgress, Radio, Stack, TextField, Typography } from '@mui/material';
import { entryHint, matchesChange, matchesReload, readAnswers, type Answer, type Answers, type Change } from '../services/clarifications';
import type { ExtractedField } from '../services/extraction';
import type { PolicyResult } from '../services/policy';
import { appliesTo, type Decision } from '../services/decisions';
import ApplicationIntake from './ApplicationIntake';
import ApplicationPolicy from './ApplicationPolicy';

type Props = {
  url: string; sessionId: string; validationId: string; extractionId: string; fields: ExtractedField[];
  busy: boolean; onBusy: (busy: boolean) => void; onCancelledTransfer: () => void;
};

function Question({ field, previous, busy, invalid, onSave, onSkip }: {
  field: ExtractedField; previous?: Answer; busy: boolean; invalid?: 'invalid' | 'currency';
  onSave: (change: Change) => void; onSkip: () => void;
}) {
  const [text, setText] = useState(previous?.value ?? '');
  const [choice, setChoice] = useState(previous?.evidence_index ?? -1);
  const { key, title, evidence, status } = field;
  const conflict = status === 'conflict';
  const unchanged = conflict ? choice < 0 || choice === previous?.evidence_index
    : !text.trim() || text.trim() === previous?.value;

  return <Stack spacing={1}>
    <Typography component="h4" variant="subtitle2" sx={{ fontWeight: 700 }}>
      {conflict ? 'Which ' + title.toLowerCase() + ' is correct?' :
        key.startsWith('item:') ? 'When did you receive the ' + title.toLowerCase() + '?' :
          'What is the ' + title.toLowerCase() + '?'}
    </Typography>
    {conflict ? <Stack role="radiogroup" aria-label={title} spacing={0.75}>
      {evidence.map((proof, index) => <Box component="label" key={index} sx={{
        cursor: 'pointer', display: 'flex', alignItems: 'flex-start', borderRadius: 1.5, border: 1,
        bgcolor: choice === index ? 'action.selected' : 'background.paper',
        borderColor: choice === index ? 'primary.main' : 'divider', py: 0.75, pr: 1,
      }}>
        <Radio size="small" name="application-choice" checked={choice === index} disabled={busy}
          onChange={() => setChoice(index)} sx={{ p: 0.75 }} />
        <Box sx={{ minWidth: 0 }}>
          <Typography variant="body2" sx={{ fontWeight: 700 }}>{proof.value} · Page {proof.page}</Typography>
          <Typography variant="caption" color="text.secondary">“{proof.quote}”</Typography>
        </Box>
      </Box>)}
    </Stack> : <>
      <Typography variant="body2" color="text.secondary">
        {status === 'verify' ? 'Check the original on page ' + field.invalid_pages.join(', ') + ' before answering.'
          : 'The PDF did not establish this value. Leave it open if unknown.'}
      </Typography>
      <TextField size="small" label={title} value={text} disabled={busy} autoComplete="off"
        slotProps={{ htmlInput: { maxLength: 96 } }} onChange={e => setText(e.target.value)}
        error={!!invalid} helperText={entryHint(key)} fullWidth />
    </>}
    {invalid && <Typography role="alert" variant="body2" color="error">
      {invalid === 'currency' ? 'The currency and cited amount disagree. Check the PDF and correct or reopen the related answer.'
        : 'Check the value and try again.'}
    </Typography>}
    <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 0.5 }}>
      <Button variant="contained" size="small" disableElevation disabled={busy || unchanged}
        onClick={() => onSave(conflict ? { key, action: 'select', evidence_index: choice }
          : { key, action: 'enter', value: text.trim() })}>
        {previous ? 'Update answer' : 'Save answer'}
      </Button>
      <Button size="small" disabled={busy} onClick={onSkip}>{previous ? 'Cancel' : 'Leave open'}</Button>
      {previous && <Button size="small" disabled={busy}
        onClick={() => onSave({ key, action: 'reopen' })}>Reopen question</Button>}
    </Stack>
  </Stack>;
}

export default function ApplicationClarifications({
  url, sessionId, validationId, extractionId, fields, busy, onBusy, onCancelledTransfer,
}: Props) {
  const [data, setData] = useState<Answers>();
  const [policy, setPolicy] = useState<{ sessionId: string; result: PolicyResult; withheld?: boolean }>();
  const [recorded, setRecorded] = useState<Decision>();
  const [selected, setSelected] = useState<string>();
  const [error, setError] = useState<'invalid' | 'currency' | 'expired' | 'retry' | 'stale'>();
  const [attempt, setAttempt] = useState<{ previous?: Answers; stale: boolean }>({ stale: false });
  const active = useRef<AbortController | null>(null);
  const top = useRef<HTMLDivElement>(null);
  const headers = { 'X-Review-Session': sessionId, 'X-Review-Request': extractionId, 'X-Validation-Request': validationId };

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 12000);
    let mounted = true;
    fetch(url + '/clarifications', { signal: controller.signal, cache: 'no-store', redirect: 'error', headers: {
      'X-Review-Session': sessionId, 'X-Review-Request': extractionId, 'X-Validation-Request': validationId,
    } }).then(async response => {
      if (response.status === 410) { if (mounted) setError('expired'); return; }
      const checked = response.ok && readAnswers(await response.json(), extractionId, validationId, fields);
      if (!checked || !matchesReload(attempt.previous, attempt.stale, checked)) throw new Error();
      if (mounted) { setData(checked); setSelected(undefined); setError(undefined); }
    }).catch(() => { if (mounted) setError('retry'); }).finally(() => window.clearTimeout(timer));
    return () => {
      mounted = false;
      controller.abort();
      window.clearTimeout(timer);
      active.current?.abort();
      active.current = null;
    };
  }, [url, sessionId, extractionId, validationId, fields, attempt]);

  const key = selected ?? data?.remaining[0];
  const field = fields.find(f => f.key === key);
  const previous = data?.answers.find(a => a.key === key);

  useEffect(() => {
    if (data) top.current?.scrollIntoView({ block: 'nearest' });
  }, [data, key]);

  async function save(change: Change) {
    if (!data || busy || active.current) return;
    const controller = new AbortController();
    active.current = controller;
    const timer = window.setTimeout(() => controller.abort(), 12000);
    onBusy(true);
    setError(undefined);
    try {
      const response = await fetch(url + '/clarifications', { method: 'PUT', signal: controller.signal, cache: 'no-store',
        redirect: 'error', headers: { ...headers, 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...change, revision: data.revision }) });
      if (active.current !== controller) return;
      if (response.status === 410) { setError('expired'); return; }
      if (response.status === 409) { setError('stale'); return; }
      if (response.status === 422) {
        const issue = await response.json();
        if (active.current === controller) setError(issue?.detail === 'currency_mismatch' ? 'currency' : 'invalid');
        return;
      }
      const checked = response.ok && readAnswers(await response.json(), extractionId, validationId, fields);
      if (!checked || !matchesChange(data, change, checked)) throw new Error();
      if (active.current === controller) {
        setPolicy(undefined);
        setData(checked);
        setSelected(undefined);
        if (checked.transfer_cancelled) onCancelledTransfer();
      }
    } catch {
      if (active.current === controller) setError('retry');
    } finally {
      window.clearTimeout(timer);
      if (active.current === controller) { active.current = null; onBusy(false); }
    }
  }

  function choose(next: string) {
    setError(undefined);
    setSelected(next);
  }

  function reload() {
    // A rejected stale edit requires a newer receipt, even across failed reads.
    setAttempt(data ? { previous: data, stale: error === 'stale' } : { ...attempt });
    setData(undefined);
    setError(undefined);
  }

  if (error === 'expired') return <Alert severity="warning">This review expired. Replace and validate the PDF again.</Alert>;
  if (error === 'retry' || error === 'stale') return <Alert severity="warning">
    {error === 'stale' ? 'Answers have changed.' : 'Could not verify the latest answers.'}
    <Button size="small" disabled={busy} onClick={reload}>Reload answers</Button>
  </Alert>;
  if (!data) return <LinearProgress aria-label="Checking intake" />;

  const next = data.remaining[data.remaining.indexOf(key ?? '') + 1] ?? '';
  // Editing temporarily hides the panel. Only an unchanged intake can reuse its result.
  const saved = policy?.sessionId === sessionId ? policy.result : undefined;
  const current = saved?.extraction_id === extractionId && saved.validation_id === validationId &&
    saved.revision === data.revision ? saved : undefined;
  const decision = current && recorded && appliesTo(recorded, current) ? recorded : undefined;
  const intake = <Stack spacing={1}>
    <ApplicationIntake data={data} fields={fields} busy={busy} onRefresh={field ? undefined : reload} />
    {!field && data.intake.status === 'ready_for_policy' &&
      <ApplicationPolicy key={extractionId + data.revision} data={data} fields={fields}
        result={current} withheld={!!current && policy?.withheld}
        decision={decision} onDecision={setRecorded}
        onResult={(result, withheld) => setPolicy({ sessionId, result, withheld })}
        url={url + '/policy'} sessionId={sessionId} busy={busy}
        onBusy={onBusy} onCancelledTransfer={onCancelledTransfer} onRefresh={reload} />}
  </Stack>;
  if (!data.remaining.length && !data.answers.length) return intake;
  const questions = <Stack ref={field ? top : undefined} component="section" aria-label="Clarify application" spacing={1.25}
    sx={{ p: 1.5, border: 1, borderColor: 'divider', borderRadius: 2, overflowWrap: 'anywhere' }}>
    <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'baseline', flexWrap: 'wrap' }}>
      <Typography component="h3" variant="subtitle1" sx={{ fontWeight: 700 }}>Clarify application</Typography>
      <Typography variant="caption" color="primary" sx={{ fontWeight: 700 }} aria-live="polite">
        {data.remaining.length} open · {data.answers.length} answered
      </Typography>
    </Stack>
    <LinearProgress variant="determinate" aria-label="Questions answered"
      value={100 * data.answers.length / (data.answers.length + data.remaining.length)} />
    {data.transfer_cancelled && <Alert severity="info">Pending transfer cancelled.</Alert>}
    {field ? <Question key={field.key + data.revision} field={field} previous={previous} busy={busy}
      invalid={error} onSave={save} onSkip={() => choose(previous ? data.remaining[0] ?? '' : next)} />
      : data.remaining.length ? <Button size="small" disabled={busy}
        onClick={() => choose(data.remaining[0])}>Resume open questions</Button>
      : <Typography role="status" variant="body2">
        All questions answered. Review the intake check above.
      </Typography>}
    {!!data.answers.length && <Stack spacing={0.5}>
      <Typography variant="caption" sx={{ fontWeight: 700 }}>Your answers</Typography>
      {data.answers.map(answer => <Stack key={answer.key} direction="row" sx={{ justifyContent: 'space-between',
        alignItems: 'center', borderTop: 1, borderColor: 'divider', pt: 0.5 }}>
        <Box sx={{ minWidth: 0 }}>
          <Typography variant="body2">{fields.find(f => f.key === answer.key)?.title} · <strong>{answer.value}</strong></Typography>
          <Typography variant="caption" color="text.secondary">{answer.page ? 'Selected from page ' + answer.page
            : 'Reviewer entry · No PDF citation'}</Typography>
        </Box>
        <Button size="small" disabled={busy || (!!decision && decision.choice.reason !== 'application')}
          aria-label={'Edit ' + fields.find(f => f.key === answer.key)?.title}
          onClick={() => choose(answer.key)}>Edit</Button>
      </Stack>)}
    </Stack>}
    <Typography variant="caption" color="text.secondary">
      Local session only · No new AI calls. Saving clears any pending transfer.
    </Typography>
  </Stack>;
  return <Stack ref={field ? undefined : top} spacing={1}>{intake}{questions}</Stack>;
}
