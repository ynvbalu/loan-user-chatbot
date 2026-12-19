import { Box, Link, Stack, Typography } from '@mui/material';
import OpenInNewIcon from '@mui/icons-material/OpenInNew';
import type { FinancialEvidence } from '../services/financial';

export default function FinancialSources({ evidence }: { evidence: FinancialEvidence }) {
  return (
    <Stack component="section" aria-label="Financial sources" spacing={1} sx={{ mt: 1 }}>
      {evidence.source === 'historical_manual' && (
        <Typography variant="body2" color="warning.dark" sx={{ fontWeight: 600 }}>
          Historical reference only. Check current VA guidance before acting.
        </Typography>
      )}
      {evidence.citations.map((ref, index) => (
        <Box key={index} sx={{ bgcolor: 'background.paper', borderLeft: 3, borderColor: 'primary.light', p: 1.25 }}>
          <Link href={ref.url} target="_blank" rel="noopener noreferrer" variant="body2" underline="hover">
            [{index + 1}] {ref.title} · {ref.page ? '§ ' + ref.anchor + ' · Page ' + ref.page : ref.anchor}
            <OpenInNewIcon sx={{ fontSize: 14, ml: 0.5, verticalAlign: 'middle' }} />
          </Link>
          <Typography component="blockquote" variant="body2" sx={{ mt: 0.5, whiteSpace: 'pre-line' }}>
            {ref.quote}
          </Typography>
        </Box>
      ))}
      <Typography variant="caption" color="text.secondary">
        {evidence.citations.length} selected from {evidence.retrieved} retrieved passages · Read only
      </Typography>
    </Stack>
  );
}
