import { Box, Button, Stack, Typography } from '@mui/material';
import FactCheckOutlinedIcon from '@mui/icons-material/FactCheckOutlined';
import type { Answers } from '../services/clarifications';
import type { ExtractedField } from '../services/extraction';

type Props = {
  data: Answers; fields: ExtractedField[]; busy: boolean; onRefresh?: () => void;
};

const labels = {
  needs_clarification: 'Clarification needed',
  needs_evidence: 'PDF evidence needed',
  ready_for_policy: 'Ready for policy review',
};

export default function ApplicationIntake({ data, fields, busy, onRefresh }: Props) {
  const { status, cited, needs_evidence: gaps } = data.intake;
  const ready = status === 'ready_for_policy';
  const missing = fields.filter(f => gaps.includes(f.key)).map(f => f.title);

  return <Stack component="section" aria-label="Intake check" spacing={0.75}
    sx={{ p: 1.5, border: 1, borderColor: 'divider', borderRadius: 2, overflowWrap: 'anywhere' }}>
    <Stack direction="row" sx={{ alignItems: 'center', gap: 0.75 }}>
      <FactCheckOutlinedIcon fontSize="small" color={ready ? 'success' : 'warning'} />
      <Typography component="h3" variant="subtitle2" sx={{ fontWeight: 700 }}>Intake check</Typography>
      <Typography variant="caption" color="text.secondary" sx={{ ml: 'auto' }}>Saved revision {data.revision}</Typography>
    </Stack>
    <Box role="status">
      <Typography variant="body2" sx={{ fontWeight: 700, color: ready ? 'success.dark' : 'warning.dark' }}>
        {labels[status]}
      </Typography>
      <Typography variant="body2">
        {cited.length} of {fields.length} fields cited · {data.remaining.length} open
      </Typography>
      {!!missing.length && <Typography variant="body2">Needs PDF evidence · {missing.join(', ')}</Typography>}
    </Box>
    <Typography variant="caption" color="text.secondary">
      {ready ? 'Check the quotes before proceeding. The policy specialist checks document requirements separately.'
        : data.remaining.length ? 'Review the open questions below. Leave uncertain answers open.'
          : 'Replace the PDF with one that supports these fields, then validate and extract again.'}
    </Typography>
    <Box component="details" sx={{ '& summary': { cursor: 'pointer', typography: 'body2', py: 0.5, color: 'primary.main' } }}>
      <summary>Review field sources</summary>
      {fields.map(field => {
        const answer = data.answers.find(a => a.key === field.key);
        const open = data.remaining.includes(field.key);
        const pages = [...new Set(field.evidence.map(p => p.page))];
        const source = open ? 'Open question' : answer?.page === null ? 'Reviewer entry · No citation'
          : answer ? 'Choice · Page ' + answer.page : (pages.length > 1 ? 'Pages ' : 'Page ') + pages.join(', ');
        return <Box key={field.key} sx={{ borderTop: 1, borderColor: 'divider', py: 0.5 }}>
          <Typography variant="body2">{field.title}{!open && ' · ' + (answer?.value ?? field.evidence[0].value)}</Typography>
          <Typography variant="caption" color="text.secondary">
            {source}{!!field.invalid_pages.length && ' · Check page ' + field.invalid_pages.join(', ')}
          </Typography>
        </Box>;
      })}
    </Box>
    {onRefresh && <Button size="small" disabled={busy} sx={{ alignSelf: 'flex-start' }} onClick={onRefresh}>
      Recheck intake
    </Button>}
  </Stack>;
}
