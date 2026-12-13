import { createApi, fetchBaseQuery } from '@reduxjs/toolkit/query/react';

export const chatApiUrl = import.meta.env.VITE_CHAT_API_URL || 'http://localhost:8000/api/v1';
export type ProviderFilter = 'all' | 'mistral' | 'openai';

export interface MetricsSummary {
  total_requests: number;
  replayed_requests: number;
  http_errors: number;
  model_calls: number;
  tool_calls: number;
  incomplete_usage_requests: number;
  missing_cost_requests: number;
  reported_tokens: number | null;
  known_cost_usd: number | null;
  total_tokens: number | null;
  estimated_cost_usd: number | null;
  average_latency_ms: number | null;
}

export const metricsApi = createApi({
  reducerPath: 'metricsApi',
  baseQuery: fetchBaseQuery({ baseUrl: chatApiUrl, timeout: 8000 }),
  tagTypes: ['Metrics'],
  refetchOnMountOrArgChange: true,
  endpoints: (build) => ({
    summary: build.query<MetricsSummary, ProviderFilter>({
      query: (provider) => ({
        url: 'metrics/summary',
        params: provider === 'all' ? undefined : { provider },
      }),
      providesTags: ['Metrics'],
    }),
  }),
});
