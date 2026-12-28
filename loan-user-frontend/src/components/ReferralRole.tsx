import { Box, Stack, Typography } from '@mui/material';
import AccountTreeOutlinedIcon from '@mui/icons-material/AccountTreeOutlined';
import type { FlagResult } from '../services/flags';
import { readReferral, unavailable, type RequestEvidence } from '../services/referral';

export default function ReferralRole({ result, request }: { result: FlagResult; request: RequestEvidence }) {
  const referral = readReferral(result, request);
  if (typeof referral === 'string') return <Typography variant="body2" role="status">
    <strong>Role withheld.</strong> {unavailable[referral]}
  </Typography>;
  const r = referral;
  const reason = r.basis === 'tier' ? r.tier + ' tier raises the minimum review level.' :
    r.basis === 'amount' ? 'The amount requires a more senior reviewer.' : 'Amount and tier agree on this role.';
  return <Stack component="section" aria-label="Referral role" spacing={0.5} sx={{
    px: 1.25, py: 1, bgcolor: 'action.hover', borderRadius: 1.5, borderLeft: 3, borderColor: 'primary.main',
  }}>
    <Stack direction="row" spacing={0.75} sx={{ alignItems: 'center' }}>
      <AccountTreeOutlinedIcon fontSize="small" color="primary" />
      <Typography variant="subtitle2" component="h6">Suggested reviewer · {r.role}</Typography>
    </Stack>
    <Typography variant="body2">USD {r.amount} · {r.tier} tier</Typography>
    <Typography variant="body2">{reason}</Typography>
    <details>
      <summary>Referral evidence · AUTH-007 v{r.edition.version}</summary>
      <Typography variant="body2" sx={{ mt: 0.75 }}>
        Amount · USD {r.amount} · Application page {r.amount_page} · Currency page {r.currency_page}
      </Typography>
      <Typography variant="body2">Amount requires · {r.amount_role}</Typography>
      <Typography variant="body2">
        Tier minimum · {r.tier_role} · Flag report v{result.version} · {result.assessments[result.version - 1].report.assessed}
      </Typography>
      {r.clauses.map(c => <Box key={c.section} sx={{ mt: 1 }}>
        <Typography variant="subtitle2">§{c.section} · {c.heading} · Page {c.page}</Typography>
        <Typography variant="body2" sx={{ whiteSpace: 'pre-line' }}>{c.quote}</Typography>
      </Box>)}
    </details>
  </Stack>;
}
