import { Box, Typography } from '@mui/material';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import type { PolicyCitation } from '../services/chat';

export default function PolicySources({ citations }: { citations: PolicyCitation[] }) {
  return (
    <Box component="section" aria-label="Policy sources" sx={{ mt: 1.5, whiteSpace: 'normal' }}>
      <Typography component="h3" variant="subtitle2" sx={{ mb: 0.75, fontWeight: 600 }}>
        Policy sources ({citations.length})
      </Typography>
      {citations.map(ref => (
        <Box
          component="details"
          key={ref.reference}
          onToggle={event => {
            if (event.currentTarget.open) event.currentTarget.scrollIntoView({ block: 'nearest' });
          }}
          sx={{
            mb: 0.75, bgcolor: 'background.paper', borderRadius: 1,
            border: 1, borderColor: 'divider', overflowWrap: 'anywhere',
            '&[open] svg': { transform: 'rotate(180deg)' },
          }}
        >
          <Box
            component="summary"
            sx={{
              display: 'flex', alignItems: 'center', gap: 1, cursor: 'pointer', p: 1.25,
              borderRadius: 1, '&:hover': { bgcolor: 'action.hover' },
              '&:focus-visible': { outline: '2px solid', outlineColor: 'primary.main' },
              '&::-webkit-details-marker': { display: 'none' },
            }}
          >
            <Box component="span" sx={{ flex: 1, minWidth: 0 }}>
              <Typography component="span" variant="body2" color="primary" sx={{ fontWeight: 600 }}>
                [{ref.reference}] {ref.document_id} v{ref.version}
              </Typography>
              <Typography component="span" variant="body2" sx={{ display: 'block' }}>
                Section {ref.section} · {ref.heading}{ref.page !== null && ' · Page ' + ref.page}
              </Typography>
            </Box>
            <ExpandMoreIcon fontSize="small" color="action" />
          </Box>
          <Typography
            component="blockquote"
            variant="body2"
            sx={{
              mx: 1.25, mb: 1.25, pl: 1.25, borderLeft: 3, borderColor: 'primary.light',
              whiteSpace: 'pre-wrap', maxHeight: '25dvh', overflowY: 'auto',
            }}
            tabIndex={0}
          >
            {ref.quote}
          </Typography>
        </Box>
      ))}
    </Box>
  );
}
