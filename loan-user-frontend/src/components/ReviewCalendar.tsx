import { useState } from 'react';
import { Alert, Box, Button, Checkbox, FormControlLabel, Stack, Typography } from '@mui/material';
import EventNoteOutlinedIcon from '@mui/icons-material/EventNoteOutlined';
import type { Draft, Hold } from '../services/exceptions';

function treatment(row: Hold, draft: Draft) {
  if (row.status !== 'Approved') return row.status + ' · No adjustment';
  if (row.duration !== 'Full day') return 'Half day · No adjustment';
  if ([0, 6].includes(new Date(row.day).getUTCDay())) return 'Weekend · Already skipped';
  if (!draft.excluded_days.includes(row.day)) return 'Outside the review window';
  return 'Approved full day · Excluded once';
}

export function ReviewCalendar({ draft }: { draft: Draft }) {
  const { register, excluded_days: excluded, counted_days: days } = draft;
  const shifted = excluded.length > 0;
  const timeline = [...days, ...excluded].sort();
  return <Stack spacing={1}>
    <Box sx={{ bgcolor: 'action.hover', p: 1.25, borderRadius: 1.5, borderLeft: 3, borderColor: 'info.main' }}>
      <Typography variant="subtitle2">First review · {days[days.length - 1]}</Typography>
      <Typography variant="body2">
        {register ? 'Register v' + register.version + ' · ' + (shifted ?
          'Moved from ' + draft.baseline + ' by ' + excluded.length + ' business day' + (excluded.length === 1 ? '.' : 's.') :
          'No change to the original date.') : 'Provisional date assuming no holds.'} Day zero is {draft.day_zero}.
      </Typography>
      {register && <Box component="ol" aria-label="Review calendar" sx={{
        display: 'flex', flexWrap: 'wrap', gap: 0.5, listStyle: 'none', p: 0, my: 1,
      }}>
        {timeline.map(day => {
          const paused = excluded.includes(day);
          return <Box component="li" key={day} sx={{ textAlign: 'center', px: 0.75, py: 0.5, borderRadius: 1,
            bgcolor: paused ? 'warning.light' : 'background.paper', color: paused ? 'warning.contrastText' : 'text.primary' }}>
            <Typography component="div" variant="caption" sx={{ fontWeight: 700 }}>{day.slice(5)}</Typography>
            <Typography component="div" variant="caption">{paused ? 'Hold' : 'Day ' + (days.indexOf(day) + 1)}</Typography>
          </Box>;
        })}
      </Box>}
      <Typography variant="body2" sx={{ mt: 0.5 }}>Counted weekdays · {days.join(' · ')}</Typography>
      {shifted && <Typography variant="body2" sx={{ fontWeight: 600 }}>Excluded once per date · {excluded.join(' · ')}</Typography>}
    </Box>
    {register && <Box component="details" sx={{ '& summary': { cursor: 'pointer', color: 'primary.main', typography: 'body2' } }}>
      <summary>Hold evidence · {register.entries.length} entries</summary>
      {register.entries.length === 0 && <Typography variant="body2">No holds reported · Page 1</Typography>}
      {register.entries.map((row, index) => <Box key={index} sx={{ py: 0.75, borderBottom: 1, borderColor: 'divider' }}>
        <Typography variant="body2" sx={{ fontWeight: 600 }}>{row.day} · {row.reference} · Page {row.page}</Typography>
        <Typography variant="body2">{row.reason} · {treatment(row, draft)}</Typography>
      </Box>)}
      <Typography variant="caption">SLA-009 §2 · Only documented full business days pause the clock.</Typography>
    </Box>}
    <Typography variant="caption">Check the original documents and any full-day holds before relying on this date.</Typography>
  </Stack>;
}

type Props = {
  fileReference: string; replacing: boolean; busy: boolean; onApply: (pdf: File) => void;
};

export function HoldUpload({ fileReference, replacing, busy, onApply }: Props) {
  const [open, setOpen] = useState(false);
  const [file, setFile] = useState<File>();
  const [confirmed, setConfirmed] = useState(false);
  const invalid = file && (!file.name.toLowerCase().endsWith('.pdf') || !file.size || file.size > 5 * 1024 * 1024);
  if (!open) return <Button variant="outlined" startIcon={<EventNoteOutlinedIcon />} disabled={busy}
    onClick={() => setOpen(true)}>{replacing ? 'Replace hold register' : 'Add hold register'}</Button>;
  return <Stack spacing={0.75}>
    <Typography variant="subtitle2">Hold register · {fileReference}</Typography>
    <Typography variant="body2">Choose the complete training register PDF for this file. It replaces all previous entries.</Typography>
    <Box component="input" aria-label="Hold register PDF" type="file" accept=".pdf,application/pdf" disabled={busy}
      sx={{ width: '100%', minWidth: 0, fontSize: '0.85rem', py: 0.75 }}
      onChange={event => { setFile(event.target.files?.[0]); setConfirmed(false); }} />
    {invalid && <Alert severity="warning">Choose a nonempty PDF up to 5 MB.</Alert>}
    <FormControlLabel control={<Checkbox size="small" checked={confirmed} disabled={busy || !file || invalid}
      onChange={event => setConfirmed(event.target.checked)} />}
      label={<Typography variant="body2">I confirm this is a fictional training register</Typography>} />
    <Typography variant="caption">Local check · No model call. Applying the register clears a pending transfer.</Typography>
    <Stack direction="row" useFlexGap sx={{ flexWrap: 'wrap' }} spacing={1}>
      <Button variant="contained" disableElevation disabled={!confirmed || !file || invalid || busy}
        onClick={() => file && onApply(file)}>Recalculate date</Button>
      <Button disabled={busy} onClick={() => { setOpen(false); setFile(undefined); setConfirmed(false); }}>Cancel</Button>
    </Stack>
  </Stack>;
}
