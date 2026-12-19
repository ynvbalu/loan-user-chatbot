import { useState } from 'react';
import {
  Alert, Box, Button, LinearProgress, MenuItem, Paper, Stack, TextField, Typography,
} from '@mui/material';
import RefreshIcon from '@mui/icons-material/Refresh';
import { metricsApi, type MetricsSummary, type ProviderFilter } from '../../services/metrics';

const number = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 });
const usd = new Intl.NumberFormat('en-US', {
  style: 'currency', currency: 'USD', minimumFractionDigits: 2, maximumFractionDigits: 10,
});

function Breakdown({ title, rows }: { title: string; rows: [string, number][] }) {
  return (
    <Paper variant="outlined" sx={{ p: 3 }}>
      <Typography variant="h6" component="h2">{title}</Typography>
      <Box component="dl" sx={{ m: 0 }}>
        {rows.map(([label, value]) => (
          <Stack key={label} direction="row" spacing={2}
            sx={{ justifyContent: 'space-between', py: 1.5, borderBottom: 1, borderColor: 'divider', '&:last-child': { border: 0, pb: 0 } }}>
            <Typography component="dt" color="text.secondary">{label}</Typography>
            <Typography component="dd" sx={{ fontWeight: 600 }}>{number.format(value)}</Typography>
          </Stack>
        ))}
      </Box>
    </Paper>
  );
}

function Summary({ data }: { data: MetricsSummary }) {
  if (data.total_requests === 0) {
    return <Alert severity="info">No requests recorded for this selection. Send a chat message to get started.</Alert>;
  }

  const tokens = data.total_tokens ?? data.reported_tokens ?? null;
  const cost = data.estimated_cost_usd ?? data.known_cost_usd ?? null;
  const cards = [
    ['Total requests', number.format(data.total_requests)],
    [data.total_tokens === null ? 'Reported tokens' : 'Total tokens',
      tokens === null ? 'Unavailable' : number.format(tokens)],
    [data.estimated_cost_usd === null ? 'Estimated subtotal (USD)' : 'Estimated cost (USD)',
      cost === null ? 'Unavailable' : usd.format(cost)],
    ['Average latency', data.average_latency_ms === null ? 'Unavailable' : `${number.format(data.average_latency_ms)} ms`],
  ];

  return (
    <>
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 200px), 1fr))' }}>
        {cards.map(([label, value]) => (
          <Paper variant="outlined" key={label} sx={{ p: 2.5, borderTop: 3, borderTopColor: 'primary.main' }}>
            <Typography component="h2" variant="body2" color="text.secondary">{label}</Typography>
            <Typography variant="h5" component="p" sx={{ fontWeight: 600, mt: 1, overflowWrap: 'anywhere' }}>
              {value}
            </Typography>
          </Paper>
        ))}
      </Box>
      {(data.incomplete_usage_requests > 0 || data.missing_cost_requests > 0) && (
        <Alert severity="warning">
          Only reported usage and available estimates are included. Missing values are unknown.
          {data.incomplete_usage_requests > 0 && ` Requests with missing token data: ${number.format(data.incomplete_usage_requests)}.`}
          {data.missing_cost_requests > 0 && ` Requests with missing cost estimates: ${number.format(data.missing_cost_requests)}.`}
        </Alert>
      )}
      <Box sx={{ display: 'grid', gap: 2, gridTemplateColumns: { xs: '1fr', md: '1fr 1fr' } }}>
        <Breakdown title="Request activity" rows={[
          ['New requests', data.total_requests - data.replayed_requests],
          ['Cached replays', data.replayed_requests],
          ['HTTP errors', data.http_errors],
        ]} />
        <Breakdown title="Agent activity" rows={[
          ['Model calls', data.model_calls],
          ['Tool calls', data.tool_calls],
        ]} />
      </Box>
      <Typography variant="body2" color="text.secondary">
        Requests and average latency include cached replays. Replays add no model cost.
        Chat token counts and cost estimates exclude embeddings. Estimates use configured rates and may differ from your provider bill.
      </Typography>
    </>
  );
}

export default function Metrics() {
  const [provider, setProvider] = useState<ProviderFilter>('all');
  const { currentData, isFetching, isError, refetch, fulfilledTimeStamp } = metricsApi.useSummaryQuery(provider);

  return (
    <Stack spacing={3} sx={{ pb: 10, fontVariantNumeric: 'tabular-nums' }}>
      <Stack direction={{ xs: 'column', md: 'row' }} spacing={2} sx={{ justifyContent: 'space-between' }}>
        <Box>
          <Typography component="h1" variant="h4">AI Metrics</Typography>
          <Typography color="text.secondary">All recorded chat requests across sessions</Typography>
        </Box>
        <Stack direction="row" spacing={1} sx={{ alignItems: 'center', flexWrap: 'wrap' }} useFlexGap>
          <TextField select label="Provider" size="small" value={provider} sx={{ minWidth: 155 }}
            onChange={(event) => setProvider(event.target.value as ProviderFilter)}>
            <MenuItem value="all">All providers</MenuItem>
            <MenuItem value="mistral">Mistral</MenuItem>
            <MenuItem value="openai">OpenAI</MenuItem>
          </TextField>
          <Button startIcon={<RefreshIcon />} variant="outlined" disabled={isFetching}
            onClick={() => refetch()}>Refresh</Button>
        </Stack>
      </Stack>
      {isFetching && <LinearProgress aria-label="Loading AI metrics" />}
      {isError && (
        <Alert severity="error">
          Could not load AI metrics. Check the Python service and select Refresh.
          {currentData && ' Showing the last available results.'}
        </Alert>
      )}
      {currentData && <Summary data={currentData} />}
      {currentData && fulfilledTimeStamp && (
        <Typography variant="caption" color="text.secondary" role="status">
          Updated {new Date(fulfilledTimeStamp).toLocaleTimeString()}
        </Typography>
      )}
    </Stack>
  );
}
