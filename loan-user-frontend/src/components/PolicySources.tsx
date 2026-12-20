import { Box, Typography } from '@mui/material';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import type { PolicyCitation, PolicyTable } from '../services/chat';

function WorkloadTable({ table }: { table: PolicyTable }) {
  const { headers, rows, value_column: column } = table;
  return (
    <Box sx={{ mx: 1.25, mb: 1, overflowX: 'auto', borderRadius: 1, border: 1, borderColor: 'divider',
      '& th, & td': { p: 0.8, textAlign: 'left', verticalAlign: 'top', lineHeight: 1.35 },
      '& thead': { bgcolor: '#173955', color: '#fff' },
      '& tbody tr + tr': { borderTop: 1, borderColor: 'divider' },
      '& tbody tr:last-child': { bgcolor: '#e4f5ef', color: '#0d483a' },
      '& mark': { display: 'inline-block', bgcolor: '#126653', color: '#fff', fontWeight: 700,
        borderRadius: 0.75, px: 0.75, py: 0.25 },
    }}>
      <Box component="table" aria-label="Workload limits" sx={{
        width: '100%', minWidth: headers.length * 72, borderCollapse: 'collapse', fontSize: 13,
      }}>
        <thead><tr>{headers.map(h => <th key={h} scope="col">{h}</th>)}</tr></thead>
        <tbody>
          {rows.map((row, i) => <tr key={i}>
            {row.map((cell, j) => (
              <td key={headers[j]}>{i === rows.length - 1 && j === column
                ? <mark aria-label={'Cited limit ' + cell}>{cell}</mark> : cell}</td>
            ))}
          </tr>)}
        </tbody>
      </Box>
    </Box>
  );
}

function SourceQuote({ quote }: { quote: string }) {
  return (
    <Typography component="blockquote" variant="body2" tabIndex={0} sx={{
      mx: 1.25, mb: 1.25, pl: 1.25, borderLeft: 3, borderColor: 'primary.light',
      whiteSpace: 'pre-wrap', maxHeight: '25dvh', overflowY: 'auto',
    }}>
      {quote}
    </Typography>
  );
}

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
          {ref.table ? (
            <>
              <WorkloadTable table={ref.table} />
              <Box component="details" sx={{ '& summary': { cursor: 'pointer', mx: 1.25, pb: 1.25,
                typography: 'caption', color: 'primary.main' } }}>
                <summary>View original text</summary>
                <SourceQuote quote={ref.quote} />
              </Box>
            </>
          ) : <SourceQuote quote={ref.quote} />}
        </Box>
      ))}
    </Box>
  );
}
