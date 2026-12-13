import { expect, test, type APIRequestContext, type Page } from '@playwright/test';
import { ask, openChat } from './chat';
import { backend, chatbot } from '../playwright.config';

const api = backend + '/api';
const status = 'Is Alex out of office?';
const followUp = 'How many loans does he have?';
const proposal = 'Transfer his loans to Linda';

async function propose(page: Page) {
  await ask(page, status, /alex is Out of Office/i);
  await ask(page, proposal, /alex to linda.*confirm/i);
}

async function loans(request: APIRequestContext, username: string) {
  const result = await request.get(api + '/loans/username/' + username);
  expect(result.ok()).toBeTruthy();
  return (await result.json() as { id: number }[]).map(loan => loan.id).sort();
}

test('dashboard displays seeded users, loans and availability', async ({ page }) => {
  await page.goto('/');
  for (const [title, value] of [['Total Users', '4'], ['Total Loans', '8'], ['OOO Users', '2']]) {
    await expect(page.getByText(title, { exact: true }).locator('..').getByRole('heading', {
      name: value, exact: true,
    })).toBeVisible();
  }
});

test('empty input is disabled and chat can reopen', async ({ page }) => {
  await openChat(page);
  await page.getByPlaceholder(/Type your message/).fill('   ');
  await expect(page.getByRole('button', { name: 'Send message' })).toBeDisabled();
  await page.getByRole('button', { name: 'Close chatbot' }).click();
  await page.getByRole('button', { name: 'Open chatbot' }).click();
  await expect(page.getByLabel('Chat history')).toBeVisible();
});

test('user count travels through the agent and Spring API', async ({ page }) => {
  await openChat(page);
  await ask(page, 'Count users', /There are 4 users/);
});

test('unknown user is reported', async ({ page }) => {
  await openChat(page);
  await ask(page, 'Is Nobody OOO?', /does not exist/);
});

test('history supplies a pronoun then switches to the latest user', async ({ page }) => {
  await openChat(page);
  await ask(page, status, /alex is Out of Office/i);
  await ask(page, 'What about Linda?', /linda is in office/i);
  await ask(page, status, /alex is Out of Office/i);
  await ask(page, followUp, /alex has 2 loan/i);
  await ask(page, 'Is Linda OOO?', /linda is in office/i);
  await ask(page, 'How many loans does she have?', /linda has 2 loan/i);
});

test('reload restores messages and server continuity', async ({ page }) => {
  await openChat(page);
  await ask(page, status, /Out of Office/);
  await page.reload();
  await page.getByRole('button', { name: 'Open chatbot' }).click();
  await expect(page.getByLabel('Chat history').locator('pre')).toHaveCount(1);
  await ask(page, followUp, /alex has 2 loan/i);
});

test('New Chat deletes pending approval and prior context', async ({ page }) => {
  await openChat(page);
  await propose(page);
  const reset = page.waitForResponse(r => r.request().method() === 'DELETE' && r.url().includes('/sessions/'));
  await page.getByRole('button', { name: 'New Chat' }).click();
  expect((await reset).status()).toBe(204);
  await expect(page.getByLabel('Chat history').locator('pre')).toHaveCount(0);
  await ask(page, 'Yes', /no pending/);
  await ask(page, followUp, /Which username/);
});

test('independent browser contexts cannot share a pending transfer', async ({ page, browser }) => {
  await openChat(page);
  await propose(page);
  const other = await browser.newPage({ baseURL: new URL(page.url()).origin });
  try {
    await openChat(other);
    await ask(other, 'Yes', /no pending/);
    await ask(other, followUp, /Which username/);
    await ask(page, 'No', /cancelled/);
  } finally {
    await other.close();
  }
});

test('history keeps only the last ten short exchanges', async ({ page }) => {
  await openChat(page);
  for (let i = 0; i < 12; i++) {
    await ask(page, 'padding ' + i, /Recorded/);
  }
  await ask(page, 'History check', /History pairs: 10\. Oldest: padding 2\./);
});

test('a verified user survives history eviction and is forgotten on reset', async ({ page }) => {
  await openChat(page);
  await ask(page, status, /alex is Out of Office/i);
  for (let i = 0; i < 10; i++) {
    await ask(page, 'padding ' + i, /Recorded/);
  }
  await ask(page, 'History check', /History pairs: 10\. Oldest: padding 0\./);
  await ask(page, followUp, /alex has 2 loan/i);
  await page.getByRole('button', { name: 'New Chat' }).click();
  await ask(page, followUp, /Which username/);
});

test('long messages trim older pairs before the ten-exchange cap', async ({ page }) => {
  await openChat(page);
  // Each message fits both counters, but eight cannot fit either input budget.
  for (let i = 0; i < 8; i++) {
    await ask(page, 'padding ' + i + '海'.repeat(1800), /Recorded/);
  }
  await ask(page, status, /Out of Office/);
  await ask(page, followUp, /alex has 2 loan/i);
  await ask(page, 'History check', /History pairs: [2-9]\. Oldest: (padding [1-7]|is alex o)/);
});

test('a changed OOO status blocks a previously proposed transfer', async ({ page, request }) => {
  const original = await loans(request, 'alex');
  await openChat(page);
  await propose(page);
  const url = api + '/users/username/alex/ooo';
  try {
    expect((await request.put(url, { data: { oooStatus: false } })).ok()).toBeTruthy();
    await ask(page, 'Yes', /Cannot transfer loans/);
    expect(await loans(request, 'alex')).toEqual(original);
  } finally {
    expect((await request.put(url, { data: { oooStatus: true } })).ok()).toBeTruthy();
  }
});

test('cancelling a proposal preserves ownership', async ({ page, request }) => {
  const original = await loans(request, 'alex');
  await openChat(page);
  await propose(page);
  await ask(page, 'No', /cancelled/);
  await ask(page, 'Yes', /no pending/);
  expect(await loans(request, 'alex')).toEqual(original);
});

test('an in-office source cannot transfer loans', async ({ page, request }) => {
  const original = await loans(request, 'linda');
  await openChat(page);
  await ask(page, 'Transfer loans from Linda to Alex', /Cannot transfer loans/);
  expect(await loans(request, 'linda')).toEqual(original);
});

test('a selected loan cannot become an all-loan transfer', async ({ page, request }) => {
  const original = await loans(request, 'alex');
  await openChat(page);
  await ask(page, 'Transfer loan #42 from Alex to Linda', /manual API for selected loan IDs/);
  await ask(page, 'Yes', /no pending/);
  expect(await loans(request, 'alex')).toEqual(original);
});

test('confirmation moves the correct loans once and refreshes the loan table', async ({ page, request }) => {
  const original = await loans(request, 'alex');
  const destination = await loans(request, 'linda');
  expect(original).toHaveLength(2);
  await openChat(page, '/loans');
  const rows = page.getByRole('row');
  await expect(rows.filter({ hasText: 'ALEX' })).toHaveCount(2);
  try {
    await propose(page);
    expect(await loans(request, 'alex')).toEqual(original);
    await ask(page, 'Yes', /Successfully transferred/);
    await expect(rows.filter({ hasText: 'ALEX' })).toHaveCount(0);
    await expect(rows.filter({ hasText: 'LINDA' })).toHaveCount(4);
    await ask(page, 'Yes', /no pending/);
    expect(await loans(request, 'alex')).toEqual([]);
    expect(await loans(request, 'linda')).toEqual([...destination, ...original].sort());
  } finally {
    const moved = (await loans(request, 'linda')).filter(id => original.includes(id));
    if (moved.length) {
      const restored = await request.post(api + '/loans/transfer', {
        data: { fromUsername: 'linda', toUsername: 'alex', loanIds: moved },
      });
      expect(restored.ok()).toBeTruthy();
    }
  }
});

test('conversational commands keep loan approval separate from money requests', async ({ page, request }) => {
  await openChat(page);
  const before = await loans(request, 'alex');
  await ask(page, 'since alex is OOO, move all loans from ALEX to LINDA\\', /Reply Yes/i);
  await ask(page, 'move funds from LINDA  to        BRIAN', /cannot move money/i);
  await ask(page, 'Yes', /no pending transfer/i);
  expect(await loans(request, 'alex')).toEqual(before);
});

test('OOO update refreshes the dashboard and subsequent status checks', async ({ page, request }) => {
  await openChat(page);
  try {
    await ask(page, 'then make LINDA out    of  office.\\', /Successfully set user linda/i);
    await expect(page.getByText('OOO Users').locator('..')).toContainText('3');
    await ask(page, 'Is Linda OOO?', /linda is Out of Office/i);
    await ask(page, 'Mark Linda as available', /linda as available/i);
    await expect(page.getByText('OOO Users').locator('..')).toContainText('2');
  } finally {
    const restored = await request.put(api + '/users/username/linda/ooo', { data: { oooStatus: false } });
    expect(restored.ok()).toBeTruthy();
  }
});

test('lost chat response warns the user without resubmitting', async ({ page }) => {
  await openChat(page);
  let attempts = 0;
  await page.route('**/api/v1/process', async route => {
    attempts++;
    await route.abort();
  });
  await ask(page, 'Count users', /Check the current records/);
  expect(attempts).toBe(1);
});

test('retry recovers a lost update response and a new submission gets a fresh ID', async ({ page, request }) => {
  await openChat(page);
  const ids: string[] = [];
  const url = api + '/users/username/linda/ooo';
  const command = 'Mark Linda as OOO';
  await page.route('**/api/v1/process', async route => {
    ids.push(route.request().postDataJSON().request_id);
    if (ids.length === 1) {
      // Drop the reply only after the real services have finished the write.
      const response = await route.fetch();
      expect(response.ok()).toBeTruthy();
      await route.abort();
      return;
    }
    await route.continue();
  });
  try {
    await ask(page, command, /Check the current records/);
    expect(ids).toHaveLength(1);
    expect(ids[0]).toMatch(/^[0-9a-f-]{36}$/);
    expect(await (await request.get(url)).json()).toBe(true);
    // Another operator changes the record before the first user retries.
    expect((await request.put(url, { data: { oooStatus: false } })).ok()).toBeTruthy();
    await page.getByRole('button', { name: 'Retry last message' }).click();
    await expect(page.getByLabel('Chat history').locator('pre').last()).toHaveText(/Successfully set user linda/i);
    expect(ids[1] === ids[0]).toBe(true);
    expect(await (await request.get(url)).json()).toBe(false);
    await ask(page, command, /Successfully set user linda/i);
    expect(ids).toHaveLength(3);
    expect(ids[2] !== ids[0]).toBe(true);
    expect(await (await request.get(url)).json()).toBe(true);
  } finally {
    expect((await request.put(url, { data: { oooStatus: false } })).ok()).toBeTruthy();
  }
});

test('structured loan counts match Spring and keep the plain chat contract', async ({ request }) => {
  const endpoint = chatbot + '/api/v1/process';
  const data = { text: 'How many loans does Alex have?', request_id: crypto.randomUUID() };
  const expected = await loans(request, 'alex');
  const reply = await request.post(endpoint + '/structured', { data });
  expect(reply.ok()).toBeTruthy();
  const result = await reply.json();
  expect(result).toEqual({
    message: expect.stringContaining('alex'),
    status: 'SUCCESS',
    tool_used: 'check_user_loans',
    data: { username: 'alex', loan_count: expected.length },
    metadata: {
      cost_status: 'estimated',
      estimated_cost_usd: process.env.E2E_PROVIDER === 'openai' ? 0.00025 : 0.00001485,
      latency_ms: expect.any(Number), model_latency_ms: expect.any(Number),
      tool_latency_ms: expect.any(Number), tool_calls: 1,
      model_calls: 3, reported_calls: 3, usage_status: 'complete',
      input_tokens: 47, output_tokens: 13, total_tokens: 60,
    },
  });
  expect(result.metadata.model_latency_ms).toBeGreaterThan(0);
  expect(result.metadata.tool_latency_ms).toBeGreaterThan(0);
  expect(result.metadata.latency_ms).toBeGreaterThanOrEqual(result.metadata.tool_latency_ms);
  const replay = await request.post(endpoint, { data });
  expect(replay.headers()['content-type']).toContain('text/plain');
  expect(await replay.text()).toContain('alex has ' + expected.length);
  expect(Number(replay.headers()['x-ai-latency-ms'])).toBeGreaterThanOrEqual(0);
  expect(Number(replay.headers()['x-ai-tool-latency-ms'])).toBe(0);
  expect(Number(replay.headers()['x-ai-model-latency-ms'])).toBe(0);
  expect(replay.headers()['x-ai-cost-status']).toBe('no_calls');
  expect(Number(replay.headers()['x-ai-estimated-cost-usd'])).toBe(0);
  expect(replay.headers()['x-ai-total-tokens']).toBe('0');
  expect(replay.headers()['x-ai-usage-status']).toBe('no_calls');
});

test('AI Metrics reads SQLite and refreshes after a chat request', async ({ page, request }) => {
  const summary = chatbot + '/api/v1/metrics/summary';
  const before = await (await request.get(summary)).json();
  await page.goto('/');
  await page.getByRole('button', { name: 'AI Metrics' }).click();
  const count = page.getByText('Total requests', { exact: true }).locator('..').locator('p');
  await expect(count).toHaveText(String(before.total_requests));
  await page.getByRole('button', { name: 'Open chatbot' }).click();
  await ask(page, 'Count users', /There are 4 users/);
  await page.getByRole('button', { name: 'Close chatbot' }).click();
  await expect(count).toHaveText(String(before.total_requests + 1));
  const after = await (await request.get(summary)).json();
  expect(after.total_requests).toBe(before.total_requests + 1);
  await expect(page.getByText('Model calls').locator('..').locator('dd')).toHaveText(String(after.model_calls));
  await page.getByRole('combobox', { name: 'Provider' }).click();
  const other = process.env.E2E_PROVIDER === 'openai' ? 'Mistral' : 'OpenAI';
  await page.getByRole('option', { name: other }).click();
  await expect(page.getByText(/No requests recorded/)).toBeVisible();
  await expect(count).toHaveCount(0);
});

test('AI Metrics labels partial amounts and keeps missing costs distinct from zero', async ({ page }) => {
  let knownCost: number | null = null;
  await page.route('**/metrics/summary*', route => route.fulfill({ json: {
    total_requests: 6, replayed_requests: 0, http_errors: 2, model_calls: 8, tool_calls: 4,
    incomplete_usage_requests: 2, missing_cost_requests: knownCost === null ? 6 : 5,
    total_tokens: null, reported_tokens: 10354, estimated_cost_usd: null, known_cost_usd: knownCost,
    average_latency_ms: 2561.9,
  } }));
  await page.goto('/metrics');
  await expect(page.getByText('Reported tokens').locator('..')).toContainText('10,354');
  const cost = page.getByText('Estimated subtotal (USD)').locator('..');
  await expect(cost).toContainText('Unavailable');
  knownCost = 0.000048;
  await page.getByRole('button', { name: 'Refresh' }).click();
  await expect(cost).toContainText('$0.000048');
  await expect(page.getByText(/Requests with missing cost estimates: 5/)).toBeVisible();
});

test('mobile AI Metrics recovers from failure and distinguishes incomplete usage from zero', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  let unavailable = true;
  await page.route('**/metrics/summary*', route => unavailable
    ? route.fulfill({ status: 503, json: { detail: 'unavailable' } })
    : route.fulfill({ json: {
      total_requests: 5, replayed_requests: 1, http_errors: 1, model_calls: 4, tool_calls: 2,
      incomplete_usage_requests: 1, missing_cost_requests: 1, total_tokens: null,
      reported_tokens: null, known_cost_usd: null, estimated_cost_usd: null, average_latency_ms: 12.5,
    } }));
  await page.goto('/');
  await page.getByRole('button', { name: 'open drawer' }).click();
  await page.getByRole('button', { name: 'AI Metrics' }).click();
  await expect(page.getByText(/Could not load AI metrics/)).toBeVisible();
  unavailable = false;
  await page.getByRole('button', { name: 'Refresh' }).click();
  await expect(page.getByText('Unavailable', { exact: true })).toHaveCount(2);
  await expect(page.getByText(/Requests with missing token data/)).toBeVisible();
  await expect(page.getByText('12.5 ms')).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
});
