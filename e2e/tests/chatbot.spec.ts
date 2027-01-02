import { expect, test, type APIRequestContext, type Locator, type Page } from '@playwright/test';
import { statSync } from 'node:fs';
import { ask, openChat } from './chat';
import { backend, chatbot } from '../playwright.config';
import * as application from '../../loan-user-frontend/src/services/application';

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
  await page.route('**/api/v1/process/structured', async route => {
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
  await page.route('**/api/v1/process/structured', async route => {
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

const policyReply = {
  status: 'SUCCESS', tool_used: 'search_loan_policies',
  message: [
    'Training policy as of 2026-12-13', 'Check the owner first. [1] Confirm the proposal in time. [2]',
    '[1] LOAN-POL-001 v2.0, section 1, Eligibility, page 2',
    '[2] CHAT-004 v1.0, section 2, Confirmation',
    '', 'Current records', 'No changes were made.',
  ].join('\n'),
  data: {
    as_of: '2026-12-13',
    citations: [
      { reference: 1, document_id: 'LOAN-POL-001', version: '2.0', section: '1', heading: 'Eligibility',
        page: 2, quote: 'The source must be out of office at transfer time.' },
      { reference: 2, document_id: 'CHAT-004', version: '1.0', section: '2', heading: 'Confirmation',
        page: null, quote: 'At exactly 300 seconds it has expired.' },
    ],
  },
};

const strategiesUrl = '**/api/v1/policy/search-strategies';
const strategyOptions = { default: 'semantic', strategies: ['semantic', 'keyword', 'hybrid', 'hybrid_reranked'] };
const strategyPicker = (page: Page) => page.getByRole('combobox', { name: 'Search strategy' });

const ranking = {
  scope: 'policy', strategy: 'hybrid_reranked', as_of: '2026-12-13', revision: 'a'.repeat(64),
  embedding_model: 'mistral-embed', vector_store: 'Qdrant', candidates: 9, retrieval_ms: 245, total_ms: 1520,
  passages: [
    { rank: 1, previous_rank: 4, document_id: 'LOAN-POL-001', version: '2.0', section: '1', page: 2,
      excerpt: 'The source must be out of office.', sent: true, cited: true },
    { rank: 2, previous_rank: 1, document_id: 'CHAT-004', version: '1.0', section: '2', page: null,
      excerpt: 'Confirmation expires.', sent: true, cited: true },
    { rank: 3, previous_rank: 2, document_id: 'CHAT-004', version: '1.0', section: '3', page: null,
      excerpt: '<img src=x onerror=alert(1)>', sent: true, cited: false },
    { rank: 4, previous_rank: 7, document_id: 'CHAT-004', version: '1.0', section: '4', page: null,
      excerpt: 'x'.repeat(220), sent: false, cited: false },
  ],
};

test('retrieval details keep the original ranks, timing and citations without another search', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 760 });
  await page.route(strategiesUrl, route => route.fulfill({ json: strategyOptions }));
  let requests = 0;
  await page.route('**/api/v1/process/structured', route => {
    requests++;
    return route.fulfill({ json: { ...policyReply, retrieval: ranking } });
  });
  await openChat(page);
  await strategyPicker(page).selectOption('hybrid_reranked');
  await ask(page, 'What are the transfer rules?', /Check the owner/);
  await strategyPicker(page).selectOption('keyword');
  const summary = page.getByText('View retrieval details', { exact: true }).locator('..');
  await summary.press('Enter');
  const details = page.getByRole('region', { name: 'Retrieval details' });
  await expect(details).toContainText('Hybrid + Reranking');
  await expect(details).toContainText('245 ms');
  await expect(details).toContainText('1.52 s');
  await expect(details.locator('li').first()).toContainText('4 → 1');
  await expect(details.getByText('Cited', { exact: true }).locator('xpath=ancestor::li')).toHaveCount(2);
  await expect(details.locator('li').last()).toContainText('Not sent to model');
  await expect(details.locator('img')).toHaveCount(0);
  expect(await details.evaluate(el => el.scrollWidth <= el.clientWidth)).toBeTruthy();
  await summary.click();
  await page.reload();
  await page.getByRole('button', { name: 'Open chatbot' }).click();
  await summary.click();
  await expect(details).toContainText('Hybrid + Reranking');
  expect(requests).toBe(1);
  await page.getByRole('button', { name: 'New Chat' }).click();
  await expect(summary).toHaveCount(0);
});

test('policy details must match the answer date and cannot reuse one citation for two rows', async ({ page }) => {
  const details = { ...ranking, strategy: 'semantic', candidates: 2,
    passages: ranking.passages.slice(0, 2).map(row => ({ ...row, previous_rank: null })) };
  const duplicate = { ...details.passages[0], rank: 3, excerpt: 'A different passage from the same section.' };
  const responses = [
    { ...details, as_of: '2026-12-01' },
    { ...details, candidates: 3, passages: [...details.passages, duplicate] },
    details,
  ];
  let index = 0;
  await page.route('**/api/v1/process/structured', route =>
    route.fulfill({ json: { ...policyReply, retrieval: responses[index++] } }));
  await openChat(page);
  for (const i of responses.keys()) await ask(page, 'Policy ' + i, /Check the owner/);
  const panels = page.getByText('View retrieval details', { exact: true });
  await expect(panels).toHaveCount(1);
  await page.evaluate(() => {
    const saved = JSON.parse(sessionStorage.getItem('loan-chat-v1')!);
    saved.messages.at(-1).retrieval.as_of = '2026-12-01';
    sessionStorage.setItem('loan-chat-v1', JSON.stringify(saved));
  });
  await page.reload();
  await page.getByRole('button', { name: 'Open chatbot' }).click();
  await expect(page.getByText(/Check the owner first/)).toHaveCount(3);
  await expect(panels).toHaveCount(0);
  expect(index).toBe(3);
});

test('retrieval details reject mismatches and stay hidden on skipped and legacy replies', async ({ page }) => {
  const empty = { ...ranking, strategy: 'semantic', passages: [], candidates: 0 };
  const missing = { message: 'No matching passage.', status: 'NEEDS_INPUT', tool_used: 'search_loan_policies' };
  const responses = [
    { ...missing, retrieval: empty },
    { ...missing, retrieval: { ...empty, total_ms: -1 } },
    { ...missing, retrieval: { ...empty, strategy: 'hybrid' } },
    { ...missing, retrieval: { ...empty, scope: 'regulation' } },
    { ...missing, retrieval: { ...empty, candidates: 1, passages: [ranking.passages[2]] } },
    { ...missing, tool_used: 'check_user_ooo', retrieval: empty },
    { ...missing, status: 'MESSAGE', tool_used: null },
    missing,
  ];
  let count = 0;
  await page.route('**/api/v1/process/structured', route => route.fulfill({ json: responses[count++] }));
  await openChat(page);
  for (const [i] of responses.entries()) {
    await ask(page, 'Lookup ' + i, /No matching passage/);
    await expect(page.getByText('View retrieval details')).toHaveCount(1);
  }
  await page.getByText('View retrieval details').click();
  await expect(page.getByText('No passages matched.')).toBeVisible();
  expect(count).toBe(responses.length);
});

test('policy search uses the keyboard choice per submission and resets in a new chat', async ({ page, context }) => {
  await context.route(strategiesUrl, route => route.fulfill({ json: strategyOptions }));
  const sent: string[] = [];
  await page.route('**/api/v1/process/structured', async route => {
    sent.push(route.request().postDataJSON().search_strategy);
    await route.fulfill({ json: policyReply });
  });
  await openChat(page);
  const picker = strategyPicker(page);
  await expect(picker).toHaveValue('semantic');
  await expect(picker.locator('option')).toHaveText([
    'Semantic Search', 'Keyword Search', 'Hybrid Search', 'Hybrid + Reranking',
  ]);
  await expect(page.getByText('Applies to document questions only.')).toBeVisible();
  // Native Mac selects open a menu on ArrowDown. Type the option initials instead.
  const mac = process.platform === 'darwin';
  await picker.press(mac ? 'k' : 'ArrowDown');
  await expect(picker).toHaveValue('keyword');
  expect(sent).toEqual([]);
  await ask(page, 'What are the transfer rules?', /Check the owner first/);
  if (mac) {
    await picker.press('h');
    await picker.press('h');
  } else {
    await picker.press('End');
  }
  await expect(picker).toHaveValue('hybrid_reranked');
  await expect(page.getByRole('region', { name: 'Policy sources' })).toHaveCount(1);
  expect(sent).toEqual(['keyword']);
  await ask(page, 'What are the transfer rules?', /Check the owner first/);
  expect(sent).toEqual(['keyword', 'hybrid_reranked']);
  const other = await context.newPage();
  await openChat(other);
  await expect(strategyPicker(other)).toHaveValue('semantic');
  await other.close();
  await expect(picker).toHaveValue('hybrid_reranked');
  await page.getByRole('button', { name: 'New Chat' }).click();
  await expect(picker).toHaveValue('semantic');
  await expect(page.getByLabel('Chat history').locator('pre')).toHaveCount(0);
  expect(sent).toHaveLength(2);
});

test('retry preserves the original strategy and ID even after changing the dropdown', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 720 });
  await page.route(strategiesUrl, route => route.fulfill({
    json: { default: 'semantic', strategies: ['semantic', 'hybrid'] },
  }));
  const sent: { search_strategy: string; request_id: string }[] = [];
  await page.route('**/api/v1/process/structured', async route => {
    sent.push(route.request().postDataJSON());
    if (sent.length === 1) return route.abort();
    await route.fulfill({ json: policyReply });
  });
  await openChat(page);
  const picker = strategyPicker(page);
  await expect(picker.locator('option')).toHaveText(['Semantic Search', 'Hybrid Search']);
  await picker.selectOption('hybrid');
  await ask(page, 'What are the transfer rules?', /Check the current records/);
  await picker.selectOption('semantic');
  await page.getByRole('button', { name: 'Retry last message' }).click();
  await expect(page.getByLabel('Chat history').locator('pre').last()).toContainText('Reply to your earlier request');
  expect(sent[0].search_strategy).toBe('hybrid');
  expect(sent[1].request_id === sent[0].request_id).toBe(true);
  expect(sent[1].search_strategy).toBe('hybrid');
  await ask(page, 'What are the transfer rules?', /Check the owner first/);
  expect(sent[2].request_id !== sent[0].request_id).toBe(true);
  expect(sent[2].search_strategy).toBe('semantic');
  const chat = page.getByLabel('Chatbot window');
  expect(await chat.evaluate(node => node.scrollWidth <= node.clientWidth)).toBe(true);
});

test('disabled or unusable policy options keep the original request format', async ({ page }) => {
  const responses = [
    { json: { default: null, strategies: [] } },
    { json: { default: 'semantic', strategies: ['semantic'] } },
    { json: { default: 'semantic', strategies: ['semantic', 'semantic'] } },
    { json: { default: 'semantic', strategies: ['semantic', 'toString'] } },
    { json: { default: 'keyword', strategies: ['semantic', 'hybrid'] } },
    { status: 404, body: 'Not found' },
  ];
  let loaded = 0;
  const sent: boolean[] = [];
  await page.route(strategiesUrl, route => route.fulfill(responses[loaded++]));
  await page.route('**/api/v1/process/structured', async route => {
    sent.push('search_strategy' in route.request().postDataJSON());
    await route.fulfill({ json: { message: 'There are 4 users.' } });
  });
  for (let i = 0; i < responses.length; i++) {
    const ready = page.waitForResponse(strategiesUrl);
    if (!i) await openChat(page);
    else await page.getByRole('button', { name: 'Open chatbot' }).click();
    await (await ready).finished();
    await ask(page, 'Count users', /There are 4 users/);
    await expect(strategyPicker(page)).toHaveCount(0);
    await page.getByRole('button', { name: 'Close chatbot' }).click();
  }
  expect(sent).toEqual(responses.map(() => false));
});

test('a disabled selection refreshes available choices without resending the question', async ({ page }) => {
  let loads = 0;
  await page.route(strategiesUrl, route => route.fulfill({
    json: ++loads === 1 ? strategyOptions : { default: 'semantic', strategies: ['semantic', 'keyword'] },
  }));
  let attempts = 0;
  await page.route('**/api/v1/process/structured', async route => {
    attempts++;
    await route.fulfill({ status: 422, json: { detail: 'This policy search strategy is disabled.' } });
  });
  await openChat(page);
  await strategyPicker(page).selectOption('hybrid');
  await page.getByPlaceholder(/Type your message/).fill('What are the transfer rules?');
  await page.getByRole('button', { name: 'Send message' }).click();
  await expect(page.getByText(/strategy is no longer available/)).toBeVisible();
  await expect(strategyPicker(page).locator('option')).toHaveText(['Semantic Search', 'Keyword Search']);
  await expect(strategyPicker(page)).toHaveValue('semantic');
  await expect(page.getByRole('button', { name: 'Retry last message' })).toHaveCount(0);
  expect(attempts).toBe(1);
});

test('policy sources expand by keyboard, survive reload and clear with New Chat', async ({ page }) => {
  await openChat(page);
  const requests: string[] = [];
  await page.route('**/api/v1/process**', async route => {
    requests.push(new URL(route.request().url()).pathname);
    await route.fulfill({ json: policyReply });
  });
  await ask(page, 'What are the transfer rules?', /Check the owner first\. \[1\].*\[2\]/);
  const answer = page.getByLabel('Chat history').locator('pre').last();
  await expect(answer).toContainText('No changes were made');
  await expect(answer).not.toContainText('LOAN-POL-001');
  const sources = page.getByRole('region', { name: 'Policy sources' });
  const rows = sources.locator('summary');
  await expect(rows).toHaveCount(2);
  await expect(rows.first()).toContainText('[1] LOAN-POL-001 v2.0');
  await expect(rows.first()).toContainText('Section 1 · Eligibility · Page 2');
  await expect(rows.last()).toContainText('[2] CHAT-004 v1.0');
  await expect(rows.last()).not.toContainText('Page');
  const quotes = sources.locator('blockquote');
  await expect(quotes.first()).toBeHidden();
  await rows.first().press('Enter');
  await expect(quotes.first()).toBeVisible();
  await expect(quotes.first()).toHaveText(policyReply.data.citations[0].quote);
  await expect(quotes.last()).toBeHidden();
  await page.reload();
  await page.getByRole('button', { name: 'Open chatbot' }).click();
  await rows.last().click();
  await expect(quotes.last()).toBeVisible();
  await expect(quotes.last()).toHaveText(policyReply.data.citations[1].quote);
  await page.getByRole('button', { name: 'New Chat' }).click();
  await expect(sources).toHaveCount(0);
  expect(requests).toEqual(['/api/v1/process/structured']);
});

for (const format of ['PDF', 'Markdown']) {
  test('policy table keeps the cited ' + format + ' row and rejects altered cells after reload', async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 720 });
    await openChat(page);
    const table = {
      headers: ['Coverage role', 'Maximum active', 'Example free capacity'],
      rows: [['Loan officer', '14 loans', '10 active'], ['Senior loan officer', '32 loans', '27 active']],
      value_column: 1,
    };
    const quote = format === 'PDF' ? [table.headers, ...table.rows].map(r => r.join(' ')).join('\n')
      : [table.headers, ['---', '---', '---'], ...table.rows].map(r => '| ' + r.join(' | ') + ' |').join('\n');
    const source = { ...policyReply.data.citations[0], page: format === 'PDF' ? 2 : null, quote, table };
    let sent = 0;
    await page.route('**/api/v1/process/structured', route => {
      sent++;
      return route.fulfill({ json: { ...policyReply, message: 'The limit is 32 active loans. [1]',
        data: { citations: [source] } } });
    });
    await ask(page, 'Senior loan officer workload limit?', /32 active loans/);
    const history = page.getByLabel('Chat history');
    const region = history.getByRole('region', { name: 'Policy sources' });
    const grid = region.getByRole('table', { name: 'Workload limits' });
    await region.locator('summary').first().press('Enter');
    await expect(grid.getByRole('columnheader')).toHaveText(table.headers);
    await expect(grid.locator('mark')).toHaveText('32 loans');
    await expect(grid.getByRole('row').last().getByRole('cell')).toHaveText(table.rows[1]);
    await region.getByText('View original text').click();
    await expect(region.locator('blockquote')).toHaveText(quote);
    expect(await history.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
    await page.reload();
    await page.getByRole('button', { name: 'Open chatbot' }).click();
    await region.locator('summary').first().click();
    await expect(grid.locator('mark')).toHaveText('32 loans');
    await page.evaluate(() => {
      const saved = JSON.parse(sessionStorage.getItem('loan-chat-v1')!);
      saved.messages.at(-1).citations[0].table.rows[1][1] = '999 loans';
      sessionStorage.setItem('loan-chat-v1', JSON.stringify(saved));
    });
    await page.reload();
    await page.getByRole('button', { name: 'Open chatbot' }).click();
    await region.locator('summary').first().click();
    await expect(grid).toHaveCount(0);
    await expect(region.locator('blockquote')).toHaveText(quote);
    expect(sent).toBe(1);
  });
}

test('PDF citations reject shifted cells even when all the words are unchanged', async ({ page }) => {
  const headers = ['Coverage role', 'Maximum active', 'Example free capacity'];
  const valid = ['Senior loan officer', '32 loans', '27 active leaves 5 slots'];
  const quote = headers.join(' ') + '\nSenior loan officer 32 loans 27 active\nleaves 5 slots';
  const rows = [
    valid,
    ['Senior loan officer 32 loans', '27', 'active leaves 5 slots'],
    ['Senior loan officer', '32 loans 27', 'active leaves 5 slots'],
  ];
  let requests = 0;
  await page.route('**/api/v1/process/structured', route => {
    const table = { headers, rows: [rows[requests++]], value_column: 1 };
    const ref = { ...policyReply.data.citations[0], quote, page: 2, table };
    return route.fulfill({ json: { ...policyReply, message: 'The limit is 32 loans. [1]', data: { citations: [ref] } } });
  });
  await openChat(page);
  for (const i of rows.keys()) {
    await ask(page, 'Senior loan officer limit ' + i, /32 loans/);
    const region = page.getByRole('region', { name: 'Policy sources' }).nth(i);
    await region.locator('summary').first().click();
    if (i === 0) {
      await expect(region.locator('mark')).toHaveText('32 loans');
    } else {
      await expect(region.getByRole('table')).toHaveCount(0);
      await expect(region.locator('blockquote')).toHaveText(quote);
    }
  }
  expect(requests).toBe(3);
});

test('policy quotes are inert text and wrap in a narrow chat window', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 680 });
  await openChat(page);
  const quote = '<img src=x onerror="alert(1)"> ' + 'long'.repeat(110);
  const source = { ...policyReply.data.citations[0], quote };
  await page.route('**/api/v1/process/structured', route => route.fulfill({ json: {
    ...policyReply, message: 'Read the training example. [1]', data: { citations: [source] },
  } }));
  await ask(page, 'Show the training policy', /training example/);
  const history = page.getByLabel('Chat history');
  await history.locator('summary').click();
  await expect(history.locator('blockquote')).toHaveText(quote);
  await expect(history.locator('img')).toHaveCount(0);
  expect(await history.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
});

test('malformed citations and unsupported answers keep their text without another submission', async ({ page }) => {
  await openChat(page);
  const replies = [
    { ...policyReply, data: { citations: [policyReply.data.citations[1]] } },
    { ...policyReply, status: 'NEEDS_INPUT', message: 'Please clarify the policy.' },
    { ...policyReply, tool_used: 'check_user_loans', message: 'No matching loans.' },
  ];
  let sent = 0;
  await page.route('**/api/v1/process**', route => route.fulfill({ json: replies[sent++] }));
  await ask(page, 'First question', /LOAN-POL-001/);
  await ask(page, 'Second question', /Please clarify/);
  await ask(page, 'Third question', /No matching loans/);
  await expect(page.getByRole('region', { name: 'Policy sources' })).toHaveCount(0);
  expect(sent).toBe(3);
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

const scopeUrl = '**/api/v1/financial/sources';
const financialScopes = ['regulation', 'official_interpretation', 'historical_manual'];
const cfpb = 'Consumer Financial Protection Bureau (CFPB)';
const va = 'U.S. Department of Veterans Affairs (VA)';
const sourcePicker = (page: Page) => page.getByRole('combobox', { name: 'Chat source' });

const reviewButton = (page: Page) => page.getByRole('button', { name: 'Review file', exact: true });
const startUrl = '**/api/v1/review/start';
const reviewOptions = '**/api/v1/review/scenarios';
const reviewEnabled = process.env.REVIEW_GRAPH_ENABLED?.trim().toLowerCase() === 'true';

test('review discovery is optional and older services leave chat available', async ({ page }) => {
  const response = page.waitForResponse(reviewOptions);
  await openChat(page);
  await response;
  if (reviewEnabled) await expect(reviewButton(page)).toBeVisible();
  else await expect(reviewButton(page)).toHaveCount(0);
  await page.getByRole('button', { name: 'Close chatbot' }).click();
  await page.route(reviewOptions, route => route.fulfill({ status: 404 }));
  const old = page.waitForResponse(reviewOptions);
  await page.getByRole('button', { name: 'Open chatbot' }).click();
  await old;
  await expect(reviewButton(page)).toHaveCount(0);
  await ask(page, 'Count users', /There are 4 users/);
});

test('review never sends drafts or falls back to chat on a mismatched or lost response', async ({ page }) => {
  await page.route(reviewOptions, route => route.fulfill({ json: ['missing', 'complete'] }));
  await page.route(scopeUrl, route => route.fulfill({ json: financialScopes }));
  await page.route(strategiesUrl, route => route.fulfill({ json: strategyOptions }));
  const starts: Record<string, string>[] = [];
  let chatRequests = 0;
  page.on('request', req => { if (req.url().includes('/process')) chatRequests++; });
  await page.route(startUrl, route => {
    const body = route.request().postDataJSON();
    starts.push(body);
    if (starts.length === 1) return route.abort();
    return route.fulfill({ json: { request_id: body.request_id, scenario: 'complete', transfer_cancelled: false,
      steps: [{ node: 'intake', detail: 'Wrong sample' }, { node: 'policy', detail: 'Wrong policy' },
        { node: 'draft', detail: 'Wrong draft' }] } });
  });
  await openChat(page);
  await strategyPicker(page).selectOption('keyword');
  await page.getByPlaceholder(/Type your message/).fill('Keep my draft');
  await sourcePicker(page).selectOption('regulation');
  await expect(reviewButton(page)).toHaveCount(0);
  await sourcePicker(page).selectOption('');
  await reviewButton(page).click();
  await page.getByRole('button', { name: 'Start review' }).click();
  await page.getByRole('button', { name: 'Retry review' }).click();
  await expect.poll(() => starts.length).toBe(2);
  await expect(page.getByRole('alert')).toContainText('No verified result');
  expect(Object.keys(starts[0]).sort()).toEqual(['request_id', 'scenario', 'session_id']);
  expect(starts[1]).toEqual(starts[0]);
  expect(chatRequests).toBe(0);
  await expect(page.getByText('Wrong draft')).toHaveCount(0);
  await page.getByRole('button', { name: 'Back to chat' }).click();
  await expect(strategyPicker(page)).toHaveValue('keyword');
  await expect(page.getByPlaceholder(/Type your message/)).toHaveValue('Keep my draft');
});

if (reviewEnabled) {
  const applicationUrl = '**/api/v1/review/application';
  const examplePdf = '../loan-user-agentic-python-service/knowledge_base/policies/file-requirements-v1.0.pdf';

  async function openApplication(page: Page) {
    await reviewButton(page).press('Enter');
    await page.getByRole('button', { name: 'Application PDF' }).press('Enter');
    return page.getByRole('region', { name: 'Application document check' });
  }

  // Tiny ASCII PDF with an optional second requested amount.
  function disputedFile(extraText = '', conflict = true, receipts?: string[], amount = '48,000') {
    const product = receipts?.some(line => line.startsWith('Valuation ')) ? 'Home loan' : 'Business loan';
    return twoPageFile(['Facility: ' + (receipts ? product : 'Equipment loan') + extraText,
      'Costs USD 75,000 and we seek USD ' + amount],
    ['Dossier JW-021', conflict ? 'Financing sought USD 49,000' : 'End of application', ...(receipts ?? [])]);
  }

  function twoPageFile(first: string[], second: string[]) {
    const objects = ['<< /Type /Catalog /Pages 2 0 R >>', '<< /Type /Pages /Count 2 /Kids [3 0 R 5 0 R] >>'];
    for (const rows of [first, second]) {
      const stream = 'BT /F1 12 Tf 20 450 Td (' + rows.join(') Tj 0 -20 Td (') + ') Tj ET\n';
      objects.push('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 400 500] /Resources << /Font << /F1 7 0 R >> >>' +
        ' /Contents ' + (objects.length + 2) + ' 0 R >>', `<< /Length ${stream.length} >>\nstream\n${stream}endstream`);
    }
    objects.push('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>');
    let output = '%PDF-1.4\n';
    let xref = 'xref\n0 8\n0000000000 65535 f \n';
    objects.forEach((obj, i) => {
      xref += String(output.length).padStart(10, '0') + ' 00000 n \n';
      output += `${i + 1} 0 obj\n${obj}\nendobj\n`;
    });
    const buffer = Buffer.from(output + xref + 'trailer\n<< /Root 1 0 R /Size 8 >>\nstartxref\n' + output.length + '\n%%EOF');
    return { name: 'training-conflict.pdf', mimeType: 'application/pdf', buffer };
  }

  test('application extraction shows physical pages, keeps conflicts and clears on replacement', async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 700 });
    await openChat(page);
    const panel = await openApplication(page);
    const posts: string[] = [];
    page.on('request', req => { if (req.method() === 'POST') posts.push(new URL(req.url()).pathname); });
    const picker = panel.locator('input[type=file]');
    await picker.setInputFiles(disputedFile());
    await panel.getByRole('checkbox').check();
    await panel.getByRole('button', { name: 'Upload and validate' }).click();
    await expect(panel.getByRole('status')).toContainText('PDF passed validation');
    const button = panel.getByRole('button', { name: 'Extract fields with Mistral' });
    if (process.env.E2E_PROVIDER === 'openai') {
      await expect(panel.getByText(/requires Mistral/)).toBeVisible();
      await expect(button).toHaveCount(0);
      return;
    }
    await expect(button).toBeDisabled();
    const consent = panel.getByRole('checkbox', { name: /Send all page text/ });
    await expect(consent).not.toBeChecked();
    await consent.press('Space');
    await expect(button).toBeEnabled();
    expect(posts).toEqual(['/api/v1/review/application']);
    await button.press('Enter');
    const amount = panel.locator('summary').filter({ hasText: 'Requested amount' });
    await expect(amount).toContainText('Conflict');
    await expect(amount).toContainText('Pages 1, 2');
    await amount.press('Enter');
    const expanded = panel.locator('details[open]');
    await expect(expanded.getByText(/we seek USD 48,000/)).toBeVisible();
    await expect(expanded.getByText(/Financing sought USD 49,000/)).toBeVisible();
    await expect(panel.locator('summary').filter({ hasText: 'Purchase price' })).toContainText('75,000.00');
    await expect(panel.locator('summary').filter({ hasText: 'Loan term' })).toContainText('Not found');
    expect(await panel.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
    expect(await page.evaluate(() => JSON.stringify(sessionStorage).includes('JW-021'))).toBe(false);
    await picker.setInputFiles(examplePdf);
    await expect(amount).toHaveCount(0);
    await expect(button).toHaveCount(0);
    expect(posts).toEqual(['/api/v1/review/application', '/api/v1/review/application/extract']);
    await panel.getByRole('checkbox').check();
    await panel.getByRole('button', { name: 'Upload and validate' }).click();
    await expect(consent).not.toBeChecked();
    await expect(button).toBeDisabled();
    expect(posts.filter(path => path.endsWith('/extract'))).toHaveLength(1);
  });

  if (process.env.E2E_PROVIDER !== 'openai') {
    async function extractApplication(page: Page, file = disputedFile()) {
      await openChat(page);
      const panel = await openApplication(page);
      await panel.locator('input[type=file]').setInputFiles(file);
      await panel.getByRole('checkbox').check();
      await panel.getByRole('button', { name: 'Upload and validate' }).click();
      await panel.getByRole('checkbox', { name: /Send all page text/ }).check();
      await panel.getByRole('button', { name: 'Extract fields with Mistral' }).click();
      return panel;
    }

    async function openQuestions(page: Page) {
      const panel = await extractApplication(page);
      const questions = panel.getByRole('region', { name: 'Clarify application' });
      await expect(questions.getByText('5 open · 0 answered')).toBeVisible();
      return questions;
    }

    const terms = ' 36 months at 6.5% Received 7 December 2026';
    const partial = ['Application form', 'Income summary', 'Business profile'].map(n => n + ' received 7 December 2026');

    async function openExceptions(page: Page, complete = true, amount = '48,000') {
      const receipts = complete ? [...partial, 'Cash-flow summary received 9 December 2026'] : partial;
      const panel = await extractApplication(page, disputedFile(terms, false, receipts, amount));
      return reviewExtracted(panel);
    }

    async function reviewExtracted(panel: Locator) {
      const policy = panel.getByRole('region', { name: 'Policy specialist' });
      const review = policy.getByRole('region', { name: 'Exception and review specialist' });
      await policy.getByRole('checkbox').check();
      await policy.getByRole('button', { name: 'Run policy check' }).click();
      const verify = policy.getByRole('button', { name: 'Verify policy' });
      await expect(verify).toBeVisible();
      await expect(review).toHaveCount(0);
      await verify.click();
      const start = review.getByRole('button', { name: 'Review exceptions' });
      await expect(start).toBeDisabled();
      await review.getByRole('checkbox').press('Space');
      await start.press('Enter');
      return { panel, policy, review };
    }

    test('exception specialist requests the missing receipt without a date estimate', async ({ page }) => {
      await page.setViewportSize({ width: 375, height: 740 });
      const { review } = await openExceptions(page, false);
      await expect(review.getByRole('listitem')).toHaveText(['Cash-flow summary']);
      await expect(review).toContainText('Timing stays blocked');
      await review.locator('summary').press('Enter');
      await expect(review).toContainText('DOC-012 v1.0 · §2 · Page 3');
      await expect(review).not.toContainText('SLA-009');
      await expect(review).not.toContainText('First review');
      await expect(review.getByRole('button', { name: 'Add hold register' })).toHaveCount(0);
      expect(await review.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
    });

    async function uploadFlags(review: Locator, first: string[], second: string[], replace = false, file = 'JW-021') {
      const flags = review.getByRole('region', { name: 'Exception flags' });
      const header = 'Training flag report | ' + file + ' | 2026-12-13 | ';
      const pdf = twoPageFile([header + '1/2', ...first], [header + '2/2', ...second]);
      await flags.getByRole('button', { name: replace ? 'Replace flag report' : 'Add flag report' }).click();
      await flags.getByLabel('Flag report PDF').setInputFiles(pdf);
      const submit = flags.getByRole('button', { name: 'Reconcile flags' });
      await expect(submit).toBeDisabled();
      await flags.getByRole('checkbox').check();
      await submit.press('Enter');
      return flags;
    }

    async function openBrief(page: Page, policy: Locator) {
      await policy.getByRole('button', { name: 'View review brief' }).press('Enter');
      const brief = page.getByRole('dialog', { name: /Review brief · JW-021/ });
      await expect(brief).toBeVisible();
      return brief;
    }

    test('review brief combines receipts, hold and referral and refreshes after correction', async ({ page }) => {
      await page.setViewportSize({ width: 375, height: 740 });
      const { policy, review } = await openExceptions(page);
      await uploadHolds(review);
      await expect(review).toContainText('First review · 2026-12-16');
      const flags = await uploadFlags(review, ['Critical | No', 'Open count | 1', 'F01 | Open'], ['F01 | Open']);
      await expect(flags).toContainText('Senior loan officer');
      const seen: string[] = [];
      page.on('request', r => { if (r.url().includes('/application/')) seen.push(r.method()); });
      const brief = await openBrief(page, policy);
      for (const text of ['2026-12-16', 'Moved from 2026-12-15', 'Enterprise desk', '4 of 4',
        '2026-12-11', 'Senior loan officer', 'Elevated', 'USD 48,000.00']) await expect(brief).toContainText(text);
      await brief.getByText('Sources and calculations').press('Enter');
      await expect(brief.getByText('Cash-flow summary', { exact: true })).toBeVisible();
      for (const text of ['DOC-012', 'SLA-009', 'RISK-008', 'AUTH-007', 'Hold register v1', 'Flag report v1']) {
        await expect(brief).toContainText(text);
      }
      await brief.locator('summary').filter({ hasText: 'AUTH-007' }).first().press('Enter');
      await expect(brief.getByText(/Use the full application amount/)).toBeVisible();
      expect(await brief.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
      expect(seen).toEqual(['GET']);
      await brief.getByRole('button', { name: 'Close brief' }).press('Enter');
      await expect(brief).toHaveCount(0);
      await uploadHolds(review, 'Half day', 'JW-021', true);
      await expect(review).toContainText('First review · 2026-12-15');
      const corrected = await openBrief(page, policy);
      await expect(corrected).toContainText('First review · 2026-12-15');
      await expect(corrected).toContainText('Senior loan officer');
      await expect(corrected).not.toContainText('2026-12-16');
      await page.keyboard.press('Escape');
      await expect(corrected).toHaveCount(0);
      await page.getByRole('button', { name: 'New Chat' }).click();
      await expect(page.getByRole('button', { name: 'View review brief' })).toHaveCount(0);
    });

    test('review brief prioritizes critical attention while retaining missing receipts', async ({ page }) => {
      const { policy, review } = await openExceptions(page, false);
      const brief = await openBrief(page, policy);
      await expect(brief).toContainText('Review date withheld');
      await expect(brief).toContainText('Missing · Cash-flow summary');
      await expect(brief).toContainText('No flag report');
      await brief.getByRole('button', { name: 'Close brief' }).click();
      const flags = await uploadFlags(review, ['Critical | Yes'], ['Critical | Yes']);
      await expect(flags).toContainText('Immediate human attention');
      const urgent = await openBrief(page, policy);
      await expect(urgent).toContainText('Contact a human reviewer immediately');
      await expect(urgent).toContainText('Missing · Cash-flow summary');
      await expect(urgent).toContainText('Supply the reported open count');
      await expect(urgent).not.toContainText('Credit committee');
    });

    test('review brief keeps cited critical evidence when the tier policy cannot be verified', async ({ page }) => {
      const { policy, review } = await openExceptions(page);
      const flags = await uploadFlags(review, ['Open count | 0'], ['Critical | Yes']);
      await expect(flags).toContainText('Credit committee');
      const endpoint = applicationUrl + '/extract/policy/brief*';
      for (const change of ['file', 'date', 'page', 'urgent', 'missing', 'valid']) {
        await page.route(endpoint, async route => {
          const response = await route.fetch();
          const json = await response.json();
          const report = json.flags.assessments[0].report;
          json.flags = null;
          json.unassessed_report = change === 'missing' ? null : report;
          if (change === 'file') report.file_reference = 'OTHER';
          if (change === 'date') report.assessed = '2025-12-10';
          if (change === 'page') report.rows.pop();
          if (change === 'urgent') report.rows[1].value = 'No';
          await route.fulfill({ response, json });
        }, { times: 1 });
        if (change !== 'valid') {
          await policy.getByRole('button', { name: 'View review brief' }).click();
          await expect(policy).toContainText('Could not verify the brief');
          await expect(page.getByRole('dialog', { name: /Review brief/ })).toHaveCount(0);
        }
      }
      const brief = await openBrief(page, policy);
      await expect(brief).toContainText('Immediate human attention');
      await expect(brief).toContainText('Cannot verify the flag rules');
      await expect(brief).toContainText('First review · 2026-12-15');
      await expect(brief).not.toContainText('Credit committee');
      await brief.getByText('Sources and calculations').press('Enter');
      await expect(brief.getByText('Yes · Page 2', { exact: true })).toBeVisible();
      await page.keyboard.press('Escape');
      await expect(await openBrief(page, policy)).toContainText('Credit committee');
    });

    test('review brief asks for a policy check if the report is valid but risk rules are unavailable', async ({ page }) => {
      const { policy, review } = await openExceptions(page);
      const flags = await uploadFlags(review, ['Critical | No'], ['Open count | 0']);
      await expect(flags).toContainText('Suggested reviewer · Loan officer');
      await page.route(applicationUrl + '/extract/policy/brief*', async route => {
        const response = await route.fetch();
        const json = await response.json();
        json.unassessed_report = json.flags.assessments[0].report;
        json.flags = null;
        json.action = 'check_flag_policy';
        await route.fulfill({ response, json });
      }, { times: 1 });
      const brief = await openBrief(page, policy);
      await expect(brief).toContainText('Ask the policy owner to verify RISK-008');
      await expect(brief).not.toContainText('corrected, signed flag report');
      await expect(brief).toContainText('Withheld');
    });

    test('review brief hides the old date during a source outage and keeps the critical alert', async ({ page }) => {
      const { policy, review } = await openExceptions(page);
      const flags = await uploadFlags(review, ['Critical | Yes'], ['Open count | 0']);
      await expect(flags).toContainText('Credit committee');
      await expect(review).toContainText('First review · 2026-12-15');
      for (const status of [412, 503, 504]) {
        await page.route(applicationUrl + '/extract/policy/brief*',
          route => route.fulfill({ status }), { times: 1 });
        await policy.getByRole('button', { name: 'View review brief' }).click();
        await expect(policy).toContainText('Findings are hidden');
        await expect(policy).toContainText('Immediate human attention');
        await expect(policy).not.toContainText('First review ·');
        await policy.getByRole('button', { name: 'Retry verification' }).click();
      }
      const brief = await openBrief(page, policy);
      await expect(brief).toContainText('First review · 2026-12-15');
      await expect(brief).toContainText('Credit committee');
    });

    const decisionUrl = applicationUrl + '/extract/policy/brief/decision';
    const pauseUrl = applicationUrl + '/extract/policy/brief/pause';

    async function openDecision(page: Page, policy: Locator) {
      const brief = await openBrief(page, policy);
      await brief.getByRole('button', { name: 'Review decision' }).press('Enter');
      await expect(brief).toContainText('LangGraph paused');
      await expect(brief.getByRole('button', { name: 'Confirm decision' })).toBeDisabled();
      return brief;
    }

    test('reviewer can close a paused brief and return without submitting a choice', async ({ page }) => {
      const { policy, review } = await openExceptions(page);
      await expect(review).toContainText('First review · 2026-12-15');
      const posts: string[] = [];
      page.on('request', r => {
        if (r.method() === 'POST' && r.url().includes('/application/')) posts.push(new URL(r.url()).pathname);
      });
      const paused = page.waitForResponse(pauseUrl);
      const brief = await openDecision(page, policy);
      const first = await (await paused).json();
      expect(first).toMatchObject({ status: 'awaiting_reviewer', replayed: false, model_calls: 0 });
      await brief.getByRole('radio', { name: 'Accept brief' }).check();
      await brief.getByRole('button', { name: 'Close brief' }).click();
      await expect(brief).toHaveCount(0);
      const reopened = await openBrief(page, policy);
      await expect(reopened).toContainText('Waiting for your decision');
      await expect(reopened).not.toContainText('Brief accepted');
      const reused = page.waitForResponse(pauseUrl);
      await reopened.getByRole('button', { name: 'Review decision' }).press('Enter');
      expect(await (await reused).json()).toMatchObject({ replayed: true, pause_id: first.pause_id });
      await expect(reopened.getByRole('button', { name: 'Confirm decision' })).toBeDisabled();
      const pausePath = pauseUrl.slice(2);
      expect(posts).toEqual([pausePath, pausePath]);
      await reopened.getByRole('radio', { name: 'Accept brief' }).check();
      await reopened.getByRole('button', { name: 'Confirm acceptance' }).click();
      await expect(reopened).toContainText('Review resumed');
      await expect(reopened).toContainText('Brief accepted');
      await expect(reopened).not.toContainText('Waiting for your decision');
      expect(posts).toEqual([pausePath, pausePath, decisionUrl.slice(2)]);
    });

    test('reviewer recovers a lost pause and rejects a mismatched pause receipt', async ({ page }) => {
      const { policy, review } = await openExceptions(page);
      await expect(review).toContainText('First review · 2026-12-15');
      for (const kind of ['lost', 'mismatched', 'invalid pause']) {
        const brief = await openBrief(page, policy);
        await page.route(pauseUrl, async route => {
          const response = await route.fetch();
          expect(response.ok()).toBe(true);
          if (kind === 'lost') return route.abort('failed');
          const change = kind === 'mismatched' ? { hold_version: 7 } : { pause_id: '' };
          await route.fulfill({ response, json: { ...await response.json(), ...change } });
        }, { times: 1 });
        await brief.getByRole('button', { name: 'Review decision' }).click();
        await expect(brief).toHaveCount(0);
        await expect(policy).toContainText('Could not verify the brief');
      }
      const reused = page.waitForResponse(pauseUrl);
      await openDecision(page, policy);
      expect((await (await reused).json()).replayed).toBe(true);
    });

    test('reviewer requests a corrected hold and accepts only the new brief on mobile', async ({ page }) => {
      await page.setViewportSize({ width: 375, height: 740 });
      const { policy, review } = await openExceptions(page);
      await uploadHolds(review);
      await expect(review).toContainText('First review · 2026-12-16');
      const brief = await openDecision(page, policy);
      await brief.getByRole('radio', { name: 'Request correction' }).press('Space');
      const confirm = brief.getByRole('button', { name: 'Confirm correction' });
      await expect(confirm).toBeDisabled();
      await brief.getByLabel('Decision reason').selectOption('holds');
      expect(await brief.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
      await confirm.press('Enter');
      await expect(brief).toContainText('Correction requested');
      await expect(brief.getByRole('button', { name: 'Review decision' })).toHaveCount(0);
      await brief.getByRole('button', { name: 'Close brief' }).press('Enter');
      await expect(brief).toHaveCount(0);
      await uploadHolds(review, 'Half day', 'JW-021', true);
      await expect(review).toContainText('First review · 2026-12-15');
      const updated = await openDecision(page, policy);
      await expect(updated).toContainText('Holds v2');
      await updated.getByRole('radio', { name: 'Accept brief' }).check();
      await updated.getByRole('button', { name: 'Confirm acceptance' }).click();
      await expect(updated).toContainText('Brief accepted');
      await page.keyboard.press('Escape');
      await expect(updated).toHaveCount(0);
      await expect(policy).toContainText('Review closed. The loan is unchanged.');
      await expect(review).toHaveCount(0);
      const closed = await openBrief(page, policy);
      await expect(closed).toContainText('Brief accepted');
      await expect(closed.getByRole('button', { name: 'Review decision' })).toHaveCount(0);
    });

    test('reviewer cannot accept missing evidence or clear a critical alert by escalating', async ({ page }) => {
      const { policy, review } = await openExceptions(page, false);
      await expect(review).toContainText('Timing stays blocked');
      const missing = await openDecision(page, policy);
      await expect(missing.getByRole('radio', { name: 'Accept brief' })).toBeDisabled();
      await missing.getByRole('button', { name: 'Back to brief' }).click();
      await expect(missing.getByRole('heading', { name: /Review brief/ })).toBeFocused();
      await page.keyboard.press('Escape');
      await expect(missing).toHaveCount(0);
      const flags = await uploadFlags(review, ['Critical | Yes'], ['Open count | 0']);
      await expect(flags).toContainText('Credit committee');
      const urgent = await openDecision(page, policy);
      await expect(urgent.getByRole('radio', { name: 'Accept brief' })).toBeDisabled();
      await urgent.getByRole('radio', { name: 'Escalate' }).check();
      await urgent.getByLabel('Decision reason').selectOption('critical');
      await urgent.getByRole('button', { name: 'Confirm escalation' }).click();
      for (const message of ['Escalation recorded', 'No notification was sent.', 'Credit committee']) {
        await expect(urgent).toContainText(message);
      }
    });

    test('reviewer can retry the same confirmed choice after a lost response', async ({ page }) => {
      const { policy, review } = await openExceptions(page);
      await expect(review).toContainText('First review · 2026-12-15');
      const brief = await openDecision(page, policy);
      await page.route(decisionUrl, async route => {
        const saved = await route.fetch();
        expect(saved.ok()).toBe(true);
        await route.abort('failed');
      }, { times: 1 });
      await brief.getByRole('radio', { name: 'Accept brief' }).check();
      await brief.getByRole('button', { name: 'Confirm acceptance' }).click();
      const retry = brief.getByRole('button', { name: 'Retry same decision' });
      await expect(retry).toBeEnabled();
      await expect(brief.getByRole('radio', { name: 'Escalate' })).toBeDisabled();
      await page.route(decisionUrl, async route => {
        const response = await route.fetch();
        const json = await response.json();
        json.choice.pause_id = '11111111-1111-4111-8111-111111111111';
        await route.fulfill({ response, json });
      }, { times: 1 });
      const mismatched = page.waitForResponse(decisionUrl);
      await retry.click();
      await mismatched;
      await expect(retry).toBeEnabled();
      await expect(brief).not.toContainText('Brief accepted');
      const reply = page.waitForResponse(decisionUrl);
      await retry.click();
      expect((await (await reply).json()).replayed).toBe(true);
      await expect(brief).toContainText('Brief accepted');
    });

    test('reviewer cannot request another correction on the final decision', async ({ page }) => {
      const { policy, review } = await openExceptions(page);
      await expect(review).toContainText('First review · 2026-12-15');
      await page.route(applicationUrl + '/extract/policy/brief*', async route => {
        const response = await route.fetch();
        await route.fulfill({ response, json: { ...await response.json(), can_request_correction: false } });
      }, { times: 1 });
      const brief = await openDecision(page, policy);
      await expect(brief).toContainText('one decision left');
      await expect(brief.getByRole('radio', { name: 'Request correction' })).toBeDisabled();
      await expect(brief.getByRole('radio', { name: 'Escalate' })).toBeEnabled();
      await expect(brief.getByRole('radio', { name: 'Accept brief' })).toBeEnabled();
    });

    test('reviewer rejects a different pause, outcome or timestamp under the saved decision ID', async ({ page }) => {
      const { policy, review } = await openExceptions(page);
      await expect(review).toContainText('First review · 2026-12-15');
      const brief = await openDecision(page, policy);
      await brief.getByRole('radio', { name: 'Accept brief' }).check();
      await brief.getByRole('button', { name: 'Confirm acceptance' }).click();
      await expect(brief).toContainText('Brief accepted');
      await brief.getByRole('button', { name: 'Close brief' }).click();
      await expect(brief).toHaveCount(0);
      for (const change of ['outcome', 'time', 'pause']) {
        await page.route(applicationUrl + '/extract/policy/brief*', async route => {
          const response = await route.fetch();
          const json = await response.json();
          if (change === 'outcome') Object.assign(json.decision.choice, { action: 'escalate', reason: 'manual' });
          else if (change === 'pause') json.decision.choice.pause_id = '11111111-1111-4111-8111-111111111111';
          else json.decision.recorded_at = '2025-01-15T00:00:00Z';
          await route.fulfill({ response, json });
        }, { times: 1 });
        await policy.getByRole('button', { name: 'View review brief' }).click();
        await expect(policy).toContainText('Could not verify the brief');
        await expect(brief).toHaveCount(0);
        await expect(policy).toContainText('Brief accepted');
        await expect(policy).not.toContainText('Escalation recorded');
      }
      await expect(await openBrief(page, policy)).toContainText('Brief accepted');
    });

    test('reviewer must reverify after a gateway or service failure while pausing', async ({ page }) => {
      const { policy, review } = await openExceptions(page);
      const flags = await uploadFlags(review, ['Critical | Yes'], ['Open count | 0']);
      await expect(flags).toContainText('Credit committee');
      for (const status of [502, 404]) {
        const brief = await openBrief(page, policy);
        await page.route(pauseUrl, route => route.fulfill({ status }), { times: 1 });
        await brief.getByRole('button', { name: 'Review decision' }).click();
        await expect(brief).toHaveCount(0);
        await expect(policy).toContainText('Findings are hidden');
        await expect(policy).toContainText('Immediate human attention');
        await expect(policy).not.toContainText('First review ·');
        await policy.getByRole('button', { name: 'Retry verification' }).click();
      }
      await expect(await openDecision(page, policy)).toContainText('Immediate human attention');
    });

    test('reviewer retains the critical alert and hides the date after an unavailable decision check', async ({ page }) => {
      const { policy, review } = await openExceptions(page);
      const flags = await uploadFlags(review, ['Critical | Yes'], ['Open count | 0']);
      await expect(flags).toContainText('Credit committee');
      for (const status of [503, 504, 500]) {
        const brief = await openDecision(page, policy);
        await page.route(decisionUrl, route => route.fulfill({ status }), { times: 1 });
        await brief.getByRole('radio', { name: 'Escalate' }).check();
        await brief.getByLabel('Decision reason').selectOption('critical');
        await brief.getByRole('button', { name: 'Confirm escalation' }).click();
        await expect(brief).toHaveCount(0);
        await expect(policy).toContainText('Findings are hidden');
        await expect(policy).toContainText('Immediate human attention');
        await expect(policy).not.toContainText('First review ·');
        await expect(policy).not.toContainText('Escalation recorded');
        await policy.getByRole('button', { name: 'Retry verification' }).click();
      }
      await expect(await openBrief(page, policy)).toContainText('Credit committee');
    });

    test('reviewer must recheck the evidence when the brief becomes stale', async ({ page }) => {
      const { policy, review } = await openExceptions(page);
      await expect(review).toContainText('First review · 2026-12-15');
      const brief = await openDecision(page, policy);
      await page.route(decisionUrl, route => route.fulfill({ status: 409 }), { times: 1 });
      await brief.getByRole('radio', { name: 'Accept brief' }).check();
      await brief.getByRole('button', { name: 'Confirm acceptance' }).click();
      await expect(brief).toHaveCount(0);
      await expect(policy).toContainText('Findings are hidden');
      await expect(policy).not.toContainText('Brief accepted');
      await policy.getByRole('button', { name: 'Retry verification' }).click();
      await expect(await openBrief(page, policy)).toContainText('First review · 2026-12-15');
    });

    test('review brief shows a manual handoff when no policy covers the file', async ({ page }) => {
      const panel = await extractApplication(page, disputedFile(
        terms.replace('7 December 2026', '30 November 2026'), false, partial));
      const policy = panel.getByRole('region', { name: 'Policy specialist' });
      await policy.getByRole('checkbox').check();
      await policy.getByRole('button', { name: 'Run policy check' }).click();
      const brief = await openBrief(page, policy);
      await expect(brief).toContainText('No checklist covers the application date');
      await expect(brief).toContainText('Review date withheld');
      await expect(brief).not.toContainText('Enterprise desk');
    });

    test('review brief rejects altered evidence and a stale register', async ({ page }) => {
      const { policy } = await openExceptions(page);
      const view = policy.getByRole('button', { name: 'View review brief' });
      const endpoint = applicationUrl + '/extract/policy/brief*';
      for (const key of ['page', 'date', 'action', 'version']) {
        await page.route(endpoint, async route => {
          const response = await route.fetch();
          const json = await response.json();
          if (key === 'page') json.facts.amount.page++;
          if (key === 'date') json.review.draft.counted_days[3] = '2026-12-18';
          if (key === 'action') json.action = 'urgent';
          if (key === 'version') json.policy.flag_version++;
          await route.fulfill({ response, json });
        }, { times: 1 });
        await view.click();
        await expect(policy).toContainText('Could not verify the brief');
        await expect(page.getByRole('dialog', { name: /Review brief/ })).toHaveCount(0);
      }
      await page.route(endpoint, route => route.fulfill({ status: 409 }), { times: 1 });
      await view.click();
      await expect(policy.getByRole('button', { name: 'Retry verification' })).toBeVisible();
      await expect(policy).not.toContainText('First review ·');
    });

    test('referral follows the confirmed USD page when the same number appears in CAD', async ({ page }) => {
      const file = twoPageFile(['Facility: Business loan' + terms, 'Costs USD 75,000 and we seek CAD 49,000'],
        ['Dossier JW-021', 'Financing sought USD 49,000', ...partial, 'Cash-flow summary received 9 December 2026']);
      const panel = await extractApplication(page, file);
      await panel.getByRole('radio', { name: /USD · Page 2/ }).check();
      await panel.getByRole('button', { name: 'Save answer' }).click();
      const { review } = await reviewExtracted(panel);
      const flags = await uploadFlags(review, ['Critical | No'], ['Open count | 0']);
      const role = flags.getByRole('region', { name: 'Referral role' });
      await expect(role).toContainText('Suggested reviewer · Loan officer');
      await role.locator('summary').press('Enter');
      await expect(role.getByText(/USD 49,000.00 · Application page 2 · Currency page 2/)).toBeVisible();
    });

    test('referral role uses the inclusive ceiling, tier minimum and current report on recovery', async ({ page }) => {
      await page.setViewportSize({ width: 375, height: 740 });
      const { review, policy } = await openExceptions(page, true, '100,000');
      const role = review.getByRole('region', { name: 'Referral role' });
      await expect(review).toContainText('Role withheld');
      await expect(role).toHaveCount(0);
      const flags = await uploadFlags(review, ['Critical | No'], ['Open count | 0']);
      await expect(role).toContainText('Suggested reviewer · Loan officer');
      await uploadFlags(review, ['Critical | No', 'Open count | 1', 'F01 | Open'], ['F01 | Open'], true);
      await expect(role).toContainText('Suggested reviewer · Senior loan officer');
      await role.locator('summary').press('Enter');
      await expect(role.getByText(/Amount · USD 100,000.00 · Application page 1/)).toBeVisible();
      await expect(role.getByText('Amount requires · Loan officer')).toBeVisible();
      await expect(role.getByText('§2 · Overrides · Page 3')).toBeVisible();
      expect(await role.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
      await policy.getByRole('button', { name: 'Verify again' }).click();
      await review.getByRole('button', { name: 'Recover exception review' }).click();
      await expect(role).toHaveCount(0);
      await flags.getByRole('button', { name: 'Recover flag review' }).click();
      await expect(role).toContainText('Suggested reviewer · Senior loan officer');
      await uploadFlags(review, ['Open count | 0'], ['Open count | 0'], true);
      await expect(flags).toContainText('Role withheld');
      await expect(role).toHaveCount(0);
      await expect(review).toContainText('First review · 2026-12-15');
    });

    test('referral role changes from credit manager to committee on a critical report', async ({ page }) => {
      const { review } = await openExceptions(page, true, '350,001');
      const flags = await uploadFlags(review, ['Critical | No', 'Open count | 1'], ['F01 | Open']);
      await expect(flags).toContainText('Suggested reviewer · Credit manager');
      await expect(flags).toContainText('The amount requires a more senior reviewer');
      await uploadFlags(review, ['Critical | Yes'], ['Open count | 0'], true);
      await expect(flags).toContainText('Suggested reviewer · Credit committee');
      await expect(flags).toContainText('Immediate human attention');
    });

    test('referral role withholds altered or missing evidence without losing a critical warning', async ({ page }) => {
      const { review } = await openExceptions(page, true, '40,000');
      const flags = await uploadFlags(review, ['Critical | Yes'], ['Open count | 0']);
      await expect(flags).toContainText('Suggested reviewer · Credit committee');
      for (const change of ['role', 'amount', 'tier', 'citation', 'missing']) {
        await page.route(applicationUrl + '/extract/policy/exceptions/flags*', async route => {
          const response = await route.fetch();
          const json = await response.json();
          if (change === 'role') json.referral.role = 'Loan officer';
          if (change === 'amount') json.referral.amount = '40,000.01';
          if (change === 'tier') json.referral.tier = 'Standard';
          if (change === 'citation') json.referral.clauses[0].page++;
          if (change === 'missing') delete json.referral;
          await route.fulfill({ response, json });
        }, { times: 1 });
        await uploadFlags(review, ['Critical | Yes'], ['Open count | 0'], true);
        await expect(flags).toContainText('Role withheld');
        await expect(flags).not.toContainText('Suggested reviewer');
        await expect(flags).toContainText('Immediate human attention');
        await expect(review).toContainText('First review · 2026-12-15');
      }
    });

    test('flag review counts IDs once, preserves dated evidence and recovers alongside a hold', async ({ page }) => {
      await page.setViewportSize({ width: 375, height: 740 });
      const { review, policy } = await openExceptions(page);
      await expect(review).toContainText('No flag report · Tier unassigned');
      await uploadHolds(review);
      await expect(review).toContainText('First review · 2026-12-16');
      const flags = await uploadFlags(review, ['Critical | No', 'Open count | 1', 'F01 | Open'],
        ['f01 | Open', 'F02 | Closed | 2026-12-10']);
      await expect(flags).toContainText('Elevated · 1 distinct open flag');
      await expect(flags).toContainText('Closed before assessment · F02');
      await flags.locator('summary').filter({ hasText: 'Flag evidence' }).press('Enter');
      await expect(flags.getByText('F01 · Open · Page 1')).toBeVisible();
      await expect(flags.getByText('F01 · Open · Page 2')).toBeVisible();
      await flags.locator('summary').filter({ hasText: 'RISK-008' }).press('Enter');
      await expect(flags.getByText(/§6 .* Page 5/)).toBeVisible();
      expect(await flags.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
      await policy.getByRole('button', { name: 'Verify again' }).click();
      await review.getByRole('button', { name: 'Recover exception review' }).click();
      await flags.getByRole('button', { name: 'Recover flag review' }).click();
      await expect(flags).toContainText('Elevated · 1 distinct open flag');
      await expect(review).toContainText('First review · 2026-12-16');
    });

    test('flag review asks for a correction and calls attention to a critical event even on partial intake', async ({ page }) => {
      const { review } = await openExceptions(page, false);
      const flags = await uploadFlags(review, ['Critical | No', 'F01 | Open'], ['Open count | 1', 'F01 | Closed']);
      await expect(flags).toContainText('Disputed · F01');
      await expect(flags).toContainText('Request the latest signed training report');
      await uploadFlags(review, ['Open count | 0'], ['Open count | 0'], true);
      await expect(flags).toContainText('Confirm whether there is a critical exception');
      await uploadFlags(review, ['Critical | Yes'], ['Open count | Unknown'], true);
      await expect(flags).toContainText('Immediate human attention');
      await expect(flags).toContainText('Supply the reported open count');
      await uploadFlags(review, ['Critical | Yes'], ['Open count | 0'], true);
      await expect(flags).toContainText('High · 0 distinct open flags');
      await expect(flags).toContainText('Critical override');
      await flags.locator('summary').filter({ hasText: 'Assessment history' }).click();
      await expect(flags.getByText(/v3 · 2026-12-13 · Tier unassigned/)).toBeVisible();
      await expect(review).toContainText('Timing stays blocked');
    });

    test('flag review rejects a foreign file and hides unverified tiers, versions and citations', async ({ page }) => {
      const { review } = await openExceptions(page);
      const flags = await uploadFlags(review, ['Critical | No'], ['Open count | 0'], false, 'FOREIGN');
      await expect(flags).toContainText('Report rejected');
      await expect(flags.getByRole('button', { name: 'Recover flag review' })).toHaveCount(0);
      await uploadFlags(review, ['Critical | No'], ['Open count | 0']);
      await expect(flags).toContainText('Standard · 0 distinct open flags');
      await uploadFlags(review, ['Critical | Yes'], ['Open count | 0'], true, 'OTHER');
      await expect(flags).toContainText('Report rejected');
      await expect(flags).not.toContainText('Standard');
      const recover = flags.getByRole('button', { name: 'Recover flag review' });
      for (const change of ['tier', 'page', 'version']) {
        await page.route(applicationUrl + '/extract/policy/exceptions/flags*', async route => {
          const response = await route.fetch();
          const json = await response.json();
          if (change === 'tier') json.assessments[0].tier = 'High';
          if (change === 'page') json.clauses[0].page++;
          if (change === 'version') json.version++;
          await route.fulfill({ response, json });
        }, { times: 1 });
        await recover.click();
        await expect(flags).toContainText('Could not confirm this assessment');
        await expect(flags).not.toContainText('distinct open');
      }
      await recover.click();
      await expect(flags).toContainText('Standard · 0 distinct open flags');
      await expect(review).toContainText('First review · 2026-12-15');
    });

    test('flag review hides a stale date when another reviewer updates the hold calendar', async ({ page }) => {
      const { review, policy } = await openExceptions(page);
      await expect(review).toContainText('First review · 2026-12-15');
      await page.route(applicationUrl + '/extract/policy/exceptions/flags*', async route => {
        const register = twoPageFile(['Training hold register | JW-021 | 1/2',
          'A | 2026-12-11 | Approved | Full day | Correction'], ['Training hold register | JW-021 | 2/2',
          'B | 2026-12-12 | Approved | Full day | Audit']);
        const response = await route.fetch({ url: route.request().url().replace('/flags?', '/holds?'),
          postData: register.buffer });
        expect(response.status()).toBe(200);
        await route.continue();
      }, { times: 1 });
      await uploadFlags(review, ['Critical | Yes'], ['Open count | 0']);
      const retry = policy.getByRole('button', { name: 'Retry verification' });
      await expect(retry).toBeVisible({ timeout: 4000 });
      await expect(policy).not.toContainText('First review');
      await retry.click();
      await review.getByRole('button', { name: 'Recover exception review' }).click();
      await expect(review).toContainText('First review · 2026-12-16');
      await expect(review).toContainText('Immediate human attention');
      await review.getByRole('button', { name: 'Recover flag review' }).click();
      await expect(review).toContainText('High · 0 distinct open flags');
    });

    test('flag review retains a critical warning after rejection and recalculation until corrected', async ({ page }) => {
      const { review } = await openExceptions(page);
      const flags = await uploadFlags(review, ['Critical | Yes'], ['Open count | 0']);
      await expect(flags).toContainText('High · 0 distinct open flags');
      await uploadFlags(review, ['Critical | No'], ['Open count | 0'], true, 'WRONG');
      await expect(flags).toContainText('Report rejected');
      await expect(flags).toContainText('Immediate human attention', { timeout: 3000 });
      await expect(flags).not.toContainText('High ·');
      await uploadHolds(review);
      await expect(review).toContainText('First review · 2026-12-16');
      await expect(flags).toContainText('Immediate human attention');
      await uploadFlags(review, ['Critical | No'], ['Open count | 0'], true);
      await expect(flags).toContainText('Standard · 0 distinct open flags');
      await expect(flags).not.toContainText('Immediate human attention');
    });

    test('flag review rejects an incomplete page range even if the count matches', async ({ page }) => {
      const { review } = await openExceptions(page);
      await page.route(applicationUrl + '/extract/policy/exceptions/flags*', async route => {
        const response = await route.fetch();
        const json = await response.json();
        json.assessments[0].report.rows.pop();
        await route.fulfill({ response, json });
      }, { times: 1 });
      const flags = await uploadFlags(review, ['Critical | No', 'Open count | 0'], ['Open count | 0']);
      await expect(flags).toContainText('Could not confirm this assessment', { timeout: 3000 });
      await expect(flags).not.toContainText('Standard ·');
      await flags.getByRole('button', { name: 'Recover flag review' }).click();
      await flags.locator('summary').filter({ hasText: 'Flag evidence' }).click();
      await expect(flags.getByText('Open count · 0 · Page 2')).toBeVisible();
    });

    test('flag review keeps the upload form steady while checking a report', async ({ page }) => {
      const { review } = await openExceptions(page);
      const flags = review.getByRole('region', { name: 'Exception flags' });
      let resume!: () => void;
      const gate = new Promise<void>(resolve => { resume = resolve; });
      await page.route(applicationUrl + '/extract/policy/exceptions/flags*', async route => {
        await gate;
        await route.continue();
      }, { times: 1 });
      try {
        await uploadFlags(review, ['Critical | No'], ['Open count | 0']);
        await expect(flags.getByRole('progressbar')).toBeVisible();
        await expect(flags.getByLabel('Flag report PDF')).toBeVisible();
        await expect(flags.getByRole('button', { name: 'Reconcile flags' })).toBeDisabled();
      } finally {
        resume();
      }
      await expect(flags).toContainText('Standard · 0 distinct open flags');
    });

    async function uploadHolds(review: Locator, duration = 'Full day', reference = 'JW-021', replace = false) {
      const header = 'Training hold register | ' + reference + ' | ';
      const friday = ' | 2026-12-11 | Approved | ' + duration + ' | Correction';
      const pdf = twoPageFile([header + '1/2', 'F01' + friday],
        [header + '2/2', 'F02' + friday, 'S01 | 2026-12-12 | Approved | Full day | Audit']);
      await review.getByRole('button', { name: replace ? 'Replace hold register' : 'Add hold register' }).press('Enter');
      await review.getByLabel('Hold register PDF').setInputFiles(pdf);
      const run = review.getByRole('button', { name: 'Recalculate date' });
      await expect(run).toBeDisabled();
      await review.getByRole('checkbox').press('Space');
      await run.press('Enter');
    }

    test('documented holds skip Friday once, recover and replace on a narrow screen', async ({ page }) => {
      await page.setViewportSize({ width: 375, height: 740 });
      const { policy, review } = await openExceptions(page);
      await expect(review).toContainText('First review · 2026-12-15');
      const methods: string[] = [];
      page.on('request', req => {
        if (req.url().includes('/policy/exceptions') && req.method() !== 'OPTIONS') methods.push(req.method());
      });
      await uploadHolds(review);
      await expect(review).toContainText('First review · 2026-12-16');
      await expect(review).toContainText('2026-12-10 · 2026-12-14 · 2026-12-15 · 2026-12-16');
      await review.getByText('Hold evidence', { exact: false }).press('Enter');
      await expect(review).toContainText('F01 · Page 1');
      await expect(review).toContainText('F02 · Page 2');
      await expect(review).toContainText('Weekend · Already skipped');
      expect(await review.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
      await policy.getByRole('button', { name: 'Verify again' }).click();
      await review.getByRole('button', { name: 'Recover exception review' }).click();
      await expect(review).toContainText('First review · 2026-12-16');
      await uploadHolds(review, 'Half day', 'JW-021', true);
      await expect(review).toContainText('Register v2 · No change');
      await expect(review).toContainText('First review · 2026-12-15');
      await expect(review).not.toContainText('2026-12-16');
      expect(methods).toEqual(['PUT', 'GET', 'PUT']);
    });

    test('documented holds reject a register for another application', async ({ page }) => {
      const { review } = await openExceptions(page);
      await uploadHolds(review, 'Full day', 'JW-010');
      await expect(review).toContainText('Register rejected');
      await expect(review).toContainText('First review · 2026-12-15');
      await uploadHolds(review);
      await expect(review).toContainText('First review · 2026-12-16');
    });

    test('documented holds hide the old calendar if a rejected register cannot be rechecked', async ({ page }) => {
      const { review, policy } = await openExceptions(page);
      await expect(review).toContainText('First review · 2026-12-15');
      const reads: string[] = [];
      await page.route(applicationUrl + '/extract/policy/exceptions?*', async route => {
        reads.push(route.request().method());
        await route.fulfill({ status: 412 });
      });
      await uploadHolds(review, 'Full day', 'JW-010');
      await expect(policy.getByRole('button', { name: 'Retry verification' })).toBeVisible();
      await expect(policy).not.toContainText('First review');
      expect(reads).toEqual(['GET']);
    });

    test('documented holds reject a verification older than the corrected register', async ({ page }) => {
      const { review, policy } = await openExceptions(page);
      await uploadHolds(review);
      await expect(review).toContainText('Register v1');
      await uploadHolds(review, 'Half day', 'JW-021', true);
      await expect(review).toContainText('Register v2');
      await page.route(applicationUrl + '/extract/policy/verify?*', async route => {
        const response = await route.fetch();
        const json = await response.json();
        expect(json.hold_version).toBe(2);
        await route.fulfill({ response, json: { ...json, hold_version: 1 } });
      }, { times: 1 });
      await policy.getByRole('button', { name: 'Verify again' }).click();
      await policy.getByRole('button', { name: 'Retry verification' }).click({ timeout: 6000 });
      await review.getByRole('button', { name: 'Recover exception review' }).click();
      await expect(review).toContainText('Register v2');
      await expect(review).toContainText('First review · 2026-12-15');
    });

    test('documented holds withhold altered calendars and recover the saved review', async ({ page }) => {
      const { review } = await openExceptions(page);
      await page.route(applicationUrl + '/extract/policy/exceptions/holds*', async route => {
        const req = route.request();
        expect(req.method()).toBe('PUT');
        expect(req.headers()['x-share-exception-evidence']).toBeUndefined();
        expect(req.headers()['x-training-only']).toBe('true');
        const response = await route.fetch();
        const json = await response.json();
        json.draft.excluded_days = ['2026-12-12'];
        await route.fulfill({ response, json });
      });
      await uploadHolds(review);
      const recover = review.getByRole('button', { name: 'Recover exception review' });
      await expect(recover).toBeVisible();
      await expect(review).not.toContainText('First review');
      await recover.click();
      await expect(review).toContainText('First review · 2026-12-16');
    });

    test('exception specialist counts weekdays and clears the draft on file replacement', async ({ page }) => {
      const { panel, review } = await openExceptions(page);
      await expect(review).toContainText('First review · 2026-12-15');
      await expect(review).toContainText('Provisional date assuming no holds');
      await expect(review).toContainText('2026-12-10 · 2026-12-11 · 2026-12-14 · 2026-12-15');
      await review.locator('summary').click();
      await expect(review).toContainText('Cash-flow summary · 2026-12-09 · Page 2');
      await expect(review).toContainText('SLA-009 v2.0 · §1 · Page 2');
      await panel.locator('input[type=file]').setInputFiles(disputedFile());
      await expect(review).toHaveCount(0);
      await expect(panel).not.toContainText('2026-12-15');
    });

    test('exception specialist rejects altered dates and citations and recovers by GET', async ({ page }) => {
      const methods: string[] = [];
      await page.route(applicationUrl + '/extract/policy/exceptions*', async route => {
        const req = route.request();
        methods.push(req.method());
        expect(req.headers()['x-share-exception-evidence']).toBe(req.method() === 'POST' ? 'mistral' : undefined);
        expect(req.postData()).toBeNull();
        expect(new URL(req.url()).search).toBe('?revision=1');
        const response = await route.fetch();
        const json = await response.json();
        if (methods.length === 1) json.draft.counted_days[1] = '2026-12-12';
        if (methods.length === 2) json.draft.sources[2].page = 1;
        if (methods.length === 3) json.draft.recommendation.missing = ['Valuation'];
        if (methods.length === 4) json.revision = 2;
        await route.fulfill({ response, json });
      });
      const { review } = await openExceptions(page);
      const recover = review.getByRole('button', { name: 'Recover exception review' });
      for (let i = 0; i < 4; i++) {
        await expect(recover).toBeVisible();
        await expect(review).not.toContainText('First review');
        await recover.click();
      }
      await expect(review).toContainText('Recovered locally');
      await expect(review).toContainText('First review · 2026-12-15');
      expect(methods).toEqual(['POST', 'GET', 'GET', 'GET', 'GET']);
    });

    test('exception specialist offers read-only recovery after verifying again', async ({ page }) => {
      const methods: string[] = [];
      await page.route(applicationUrl + '/extract/policy/exceptions*', async route => {
        methods.push(route.request().method());
        await route.continue();
      });
      const { policy, review } = await openExceptions(page);
      await expect(review).toContainText('First review · 2026-12-15');
      await policy.getByRole('button', { name: 'Verify again' }).click();
      const recover = review.getByRole('button', { name: 'Recover exception review' });
      await expect(recover).toBeVisible();
      await expect(review.getByRole('checkbox')).toHaveCount(0);
      await recover.press('Enter');
      await expect(review).toContainText('Recovered locally');
      await expect(review).toContainText('First review · 2026-12-15');
      expect(methods).toEqual(['POST', 'GET']);
    });

    test('exception specialist stops after a timed-out attempt with no saved result', async ({ page }) => {
      await page.route(applicationUrl + '/extract/policy/exceptions*', route => route.fulfill({ status: 504 }));
      const { policy, review } = await openExceptions(page);
      const retry = policy.getByRole('button', { name: 'Retry verification' });
      await expect(retry).toBeFocused();
      await page.route(applicationUrl + '/extract/policy/verify*', async route => {
        const response = await route.fetch();
        await route.fulfill({ response, json: { ...await response.json(), exception_status: 'unavailable' } });
      });
      await retry.press('Enter');
      await expect(review).toContainText('Check the file manually');
      await expect(review.getByRole('checkbox')).toHaveCount(0);
      await expect(review.getByRole('button')).toHaveCount(0);
    });

    for (const status of [410, 412, 503]) {
      test(`exception specialist hides earlier findings and restores focus after ${status}`, async ({ page }) => {
        await page.route(applicationUrl + '/extract/policy/exceptions*', route => route.fulfill({ status }));
        const { policy, review } = await openExceptions(page);
        const retry = policy.getByRole('button', { name: 'Retry verification' });
        await expect(retry).toBeVisible();
        await expect(review).toHaveCount(0);
        await expect(policy).not.toContainText('business days');
        await expect(retry).toBeFocused();
      });
    }

    test('policy specialist compares only the home loan rows and verifies the archived source', async ({ page }) => {
      await page.setViewportSize({ width: 375, height: 740 });
      const panel = await extractApplication(page, disputedFile(terms, false,
        [...partial.slice(0, 2), 'Property summary received 7 December 2026', 'Valuation received 9 December 2026']));
      let reads = 0;
      await page.route(applicationUrl + '/extract/policy/verify*', async route => {
        expect(route.request().method()).toBe('GET');
        const response = await route.fetch();
        const json = await response.json();
        const history = json.checklist.earlier_targets;
        reads++;
        if (reads === 1) history.length = 0;
        if (reads === 2) history[0].edition.effective_until = '2026-12-10';
        if (reads === 3) {
          history[0].business_days = 8;
          history[0].clause.quote = history[0].clause.quote.replace('7 business days', '8 business days');
        }
        if (reads === 4) history[0].clause.page = 2;
        await route.fulfill({ response, json });
      });
      const policy = panel.getByRole('region', { name: 'Policy specialist' });
      await policy.getByRole('checkbox').check();
      await policy.getByRole('button', { name: 'Run policy check' }).click();
      const comparison = policy.getByRole('region', { name: 'Policy comparison' });
      await expect(comparison).toContainText('Applies · 5 business days');
      await expect(comparison).toContainText('Excluded · 7 business days');
      await expect(comparison).toContainText('Not valid on or after 2026-12-01');
      await comparison.locator('summary').press('Enter');
      await expect(comparison.getByText('Home loan 7 business days Complete file received')).toBeVisible();
      await expect(comparison).toContainText('SLA-009 v2.0 · §1 · Page 2');
      await expect(comparison).toContainText('SLA-009 v1.0 · §1 · Page 1');
      expect(await policy.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
      expect(reads).toBe(0);
      await policy.getByRole('button', { name: 'Verify policy' }).click();
      for (let i = 0; i < 4; i++) {
        const retry = policy.getByRole('button', { name: 'Retry verification' });
        await expect(retry).toBeVisible();
        await expect(comparison).toHaveCount(0);
        await expect(policy).not.toContainText('business days');
        await retry.click();
      }
      await expect(comparison).toBeVisible();
      await expect(policy).toContainText('Day zero 2026-12-09 · 5 business days');
      expect(reads).toBe(5);
    });

    for (const [issue, explanation] of [
      ['overlapping_editions', 'Policy dates overlap'],
      ['conflicting_rules', 'competing rows or sections'],
    ]) {
      test('policy specialist withholds findings for ' + issue, async ({ page }) => {
        const panel = await extractApplication(page, disputedFile(terms, false, partial));
        await page.route(applicationUrl + '/extract/policy', async route => {
          const headers = route.request().headers();
          await route.fulfill({ json: {
            extraction_id: headers['x-review-request'], validation_id: headers['x-validation-request'],
            revision: 1, issue, checklist: null, model_calls: 0,
            replayed: false, verified_against_sources: false, exception_status: null, hold_version: 0, flag_version: 0,
            flag_urgent: false,
            transfer_cancelled: false,
            decisions: [{ step: 'policy', reason: 'intake_validated' }, { step: 'manual_review', reason: 'unverified' }],
            validation: { revision: 1, checks: [{ worker: 'policy', input_valid: false, output_valid: false, count: null }] },
          } });
        });
        const policy = panel.getByRole('region', { name: 'Policy specialist' });
        await policy.getByRole('checkbox').check();
        await policy.getByRole('button', { name: 'Run policy check' }).click();
        await expect(policy.getByRole('alert')).toContainText('Policy conflict · Findings withheld');
        await expect(policy.getByRole('alert')).toContainText(explanation);
        await expect(policy).toContainText('No model call');
        await expect(policy).not.toContainText('business days');
        await expect(policy.getByRole('button', { name: 'Verify policy' })).toHaveCount(0);
      });
    }

    test('policy specialist requests only missing receipts and withholds timing', async ({ page }) => {
      await page.setViewportSize({ width: 375, height: 720 });
      const panel = await extractApplication(page, disputedFile(terms, false, partial));
      const policy = panel.getByRole('region', { name: 'Policy specialist' });
      const start = policy.getByRole('button', { name: 'Run policy check' });
      await expect(start).toBeDisabled();
      await policy.getByRole('checkbox').press('Space');
      await start.press('Enter');
      await expect(policy).toContainText('3 of 4 receipts cited');
      await expect(policy).toContainText('Timing policy pending');
      await expect(policy).toContainText('DOC-012 v1.0 · Effective from 2026-12-01');
      await expect(policy.getByRole('alert')).toContainText('Request Cash-flow summary');
      await expect(policy).not.toContainText('Review target');
      const rules = policy.getByRole('region', { name: 'Selected rules and conditions' });
      const blocked = rules.getByRole('button', { name: /Timing blocked/ });
      await blocked.press('Enter');
      await expect(blocked).toHaveAttribute('aria-expanded', 'true');
      await expect(rules).toContainText('Business profile · Cash-flow summary');
      await expect(rules).toContainText('Still needed · Cash-flow summary');
      await expect(rules).toContainText('request only the missing items');
      await expect(rules).toContainText('DOC-012 §2 · p. 3');
      await expect(rules).not.toContainText('Day zero');
      await expect(rules).not.toContainText('SLA-009');
      expect(await policy.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
      await blocked.press('Space');
      await expect(blocked).toHaveAttribute('aria-expanded', 'false');
      await policy.locator('summary').press('Enter');
      await expect(policy.getByText('DOC-012 v1.0 · Page 2')).toBeVisible();
      await expect(policy).not.toContainText('SLA-009 v2.0');
      await policy.getByRole('button', { name: 'Verify policy' }).press('Enter');
      const receipt = policy.getByRole('region', { name: 'Policy verification' });
      await expect(receipt).toContainText('2 clauses matched · 3 rules checked');
      await expect(policy.getByRole('button', { name: 'Verify again' })).toBeFocused();
      await expect(receipt).toContainText('Timing blocked · Still needed · Cash-flow summary');
      await expect(receipt).toContainText('Missing receipt');
      await expect(receipt).not.toContainText('Day zero');
      await expect(receipt).not.toContainText('SLA-009');
      expect(await policy.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
      await panel.locator('input[type=file]').setInputFiles(disputedFile());
      await expect(policy).toHaveCount(0);
    });

    test('policy specialist stops when the application predates checklist coverage', async ({ page }) => {
      const panel = await extractApplication(page, disputedFile(
        terms.replace('7 December 2026', '30 November 2026'), false, partial));
      const policy = panel.getByRole('region', { name: 'Policy specialist' });
      await policy.getByRole('checkbox').check();
      await policy.getByRole('button', { name: 'Run policy check' }).click();
      await expect(policy).toContainText('No checklist covers the application date');
      await expect(policy.getByRole('button', { name: 'Verify policy' })).toHaveCount(0);
      await expect(policy).toContainText('No model call');
      await expect(policy).not.toContainText('Review target');
    });

    test('policy specialist recovers a complete checklist after a mismatched page without resubmission', async ({ page }) => {
      let writes = 0;
      await page.route(applicationUrl + '/extract/policy*', async route => {
        if (route.request().method() !== 'POST') return route.continue();
        writes++;
        expect(route.request().postDataJSON()).toEqual({ revision: 1 });
        const response = await route.fetch();
        const json = await response.json();
        json.checklist.items[0].page = 1;
        await route.fulfill({ response, json });
      });
      const panel = await extractApplication(page, disputedFile(terms, false,
        [...partial, 'Cash-flow summary received 9 December 2026']));
      const policy = panel.getByRole('region', { name: 'Policy specialist' });
      await policy.getByRole('checkbox').check();
      await policy.getByRole('button', { name: 'Run policy check' }).click();
      await policy.getByRole('button', { name: 'Recover policy result' }).click();
      await expect(policy).toContainText('Recovered · No new call');
      await expect(policy).toContainText('4 of 4 receipts cited');
      await expect(policy).toContainText('2026-12-09 · Page 2');
      await expect(policy).toContainText('4 business days from receipt of the complete file');
      await policy.locator('summary').click();
      await expect(policy.getByText('SLA-009 v2.0 · Page 3')).toBeVisible();
      expect(writes).toBe(1);
    });

    test('policy specialist verifies locally and withholds a changed finding across intake refresh', async ({ page }) => {
      const attempts: string[] = [];
      await page.route(applicationUrl + '/extract/policy/**', async route => {
        const req = route.request();
        expect(new URL(req.url()).pathname + new URL(req.url()).search)
          .toBe('/api/v1/review/application/extract/policy/verify?revision=1');
        expect(req.headers()['x-share-policy-product']).toBeUndefined();
        expect(req.postData()).toBeNull();
        attempts.push(req.method());
        const response = await route.fetch();
        const json = await response.json();
        if (attempts.length === 2) {
          json.checklist.business_days = 8;
          json.checklist.clauses[2].quote = json.checklist.clauses[2].quote.replace('4 business days', '8 business days');
          json.checklist.rules.target_row = 'Business loan 8 business days Complete file received';
        }
        if (attempts.length === 3) json.verified_against_sources = false;
        if (attempts.length === 4) return route.fulfill({ status: 412, body: '' });
        await route.fulfill({ response, json });
      });
      const panel = await extractApplication(page, disputedFile(terms, false,
        [...partial, 'Cash-flow summary received 9 December 2026']));
      const policy = panel.getByRole('region', { name: 'Policy specialist' });
      await policy.getByRole('checkbox').check();
      await policy.getByRole('button', { name: 'Run policy check' }).click();
      await policy.getByRole('button', { name: 'Verify policy' }).click();
      const receipt = policy.getByRole('region', { name: 'Policy verification' });
      await expect(receipt).toContainText('Verified against sources · No new model call');
      await expect(receipt).toContainText('4 clauses matched · 10 rules checked');
      await expect(policy.getByRole('region', { name: 'Policy comparison' })).toHaveCount(0);
      await expect(receipt).toContainText('Day zero 2026-12-09 · 4 business days');
      await expect(receipt).toContainText('2026-12-09 · Page 2');
      await policy.getByRole('button', { name: 'Verify again' }).click();
      const retry = policy.getByRole('button', { name: 'Retry verification' });
      await expect(retry).toBeVisible();
      await expect(retry).toBeFocused();
      const refresh = page.waitForResponse(applicationUrl + '/extract/clarifications');
      await panel.getByRole('button', { name: 'Recheck intake' }).click();
      await refresh;
      for (let attempt = 0; attempt < 3; attempt++) {
        await expect(retry).toBeVisible();
        await expect(receipt).toHaveCount(0);
        await expect(policy).not.toContainText('business days');
        await expect(policy.getByRole('button', { name: 'Run policy check' })).toHaveCount(0);
        await retry.click();
      }
      await expect(receipt).toContainText('4 business days');
      expect(attempts).toEqual(Array(5).fill('GET'));
    });

    test('policy specialist rejects rows that disagree with the cited rules and preserves a rechecked result', async ({ page }) => {
      const methods: string[] = [];
      await page.route(applicationUrl + '/extract/policy*', async route => {
        methods.push(route.request().method());
        const response = await route.fetch();
        const json = await response.json();
        if (methods.length === 1) json.checklist.items.pop();
        if (methods.length === 2) json.checklist.owner = 'Housing desk';
        if (methods.length === 3) json.checklist.business_days = 5;
        if (methods.length === 4) json.checklist.clauses[2].quote = 'Review timing unavailable';
        if (methods.length === 5) json.checklist.application_date = '2026-12-06';
        if (methods.length === 6) json.checklist.complete_date = '2026-12-07';
        if (methods.length === 7) json.checklist.timing_edition.effective_until = '2026-12-09';
        if (methods.length === 8) json.checklist.checklist_edition.version = '3.0';
        if (methods.length === 9) json.checklist.timing_edition.effective_from = '2026-12-03';
        if (methods.length === 10) json.checklist.checklist_edition.effective_until = '2026-12-31';
        if (methods.length === 11) json.checklist.as_of = '2026-12-12';
        if (methods.length === 12) json.checklist.clauses[2].heading = 'Unrelated guidance';
        if (methods.length === 13) json.checklist.rules.pause = json.checklist.rules.resume;
        if (methods.length === 14) delete json.checklist.rules.all_required;
        if (methods.length === 15) json.checklist.rules.target_row = 'Home loan 5 business days Complete file received';
        if (methods.length === 16) json.checklist.rules.weekdays = 'Count every calendar day.';
        if (methods.length === 17) json.checklist.rules.deadline = '2026-12-15';
        await route.fulfill({ response, json });
      });
      const panel = await extractApplication(page, disputedFile(terms, false,
        [...partial, 'Cash-flow summary received 9 December 2026']));
      const policy = panel.getByRole('region', { name: 'Policy specialist' });
      await policy.getByRole('checkbox').check();
      await policy.getByRole('button', { name: 'Run policy check' }).click();
      const recover = policy.getByRole('button', { name: 'Recover policy result' });
      for (let i = 0; i < 17; i++) {
        await expect(recover).toBeVisible({ timeout: 4000 });
        await expect(policy).not.toContainText('Review target');
        await recover.click();
      }
      await expect(policy).toContainText('4 of 4 receipts cited');
      const rechecked = page.waitForResponse(applicationUrl + '/extract/clarifications');
      await panel.getByRole('button', { name: 'Recheck intake' }).click();
      await rechecked;
      await expect(policy).toContainText('4 business days from receipt of the complete file');
      await expect(policy.getByRole('checkbox')).toHaveCount(0);
      const dates = policy.getByRole('region', { name: 'Why these policies apply' });
      await expect(dates).toContainText('Application received · 2026-12-07 · Page 1');
      await expect(dates).toContainText('Last required receipt · 2026-12-09 · Page 2');
      await expect(dates).toContainText('SLA-009 v2.0 · Effective from 2026-12-01');
      const rules = policy.getByRole('region', { name: 'Selected rules and conditions' });
      await rules.getByRole('button', { name: /Timing condition met/ }).click();
      await expect(rules).toContainText('4 business days · Day zero 2026-12-09');
      await expect(rules).toContainText('Count Monday through Friday.');
      await expect(rules).toContainText('SLA-009 §2 · p. 3');
      await expect(rules).toContainText('Retain days already counted');
      await expect(rules).toContainText('No hold assumed');
      await expect(rules).not.toContainText('Still needed');
      expect(methods).toEqual(['POST', ...Array(17).fill('GET')]);
    });

    test('policy specialist blocks unknown products and clears on edits', async ({ page }) => {
      const panel = await extractApplication(page, disputedFile(terms));
      const policy = panel.getByRole('region', { name: 'Policy specialist' });
      await expect(panel.getByText('Clarification needed')).toBeVisible();
      await expect(policy).toHaveCount(0);
      await panel.getByRole('radio', { name: /49,000.00 · Page 2/ }).check();
      await panel.getByRole('button', { name: 'Save answer' }).click();
      await policy.getByRole('checkbox').check();
      await policy.getByRole('button', { name: 'Run policy check' }).click();
      await expect(policy).toContainText('No model call');
      await expect(policy).toContainText('No exact product match');
      await panel.getByRole('button', { name: 'Edit Requested amount' }).click();
      await expect(policy).toHaveCount(0);
      await panel.getByRole('button', { name: 'Cancel', exact: true }).click();
      await expect(policy).toContainText('No exact product match', { timeout: 4000 });
      await panel.getByRole('button', { name: 'Edit Requested amount' }).click();
      await panel.getByRole('button', { name: 'Reopen question' }).click();
      await expect(panel.getByText('Clarification needed')).toBeVisible();
      await panel.getByRole('radio', { name: /49,000.00 · Page 2/ }).check();
      await panel.getByRole('button', { name: 'Save answer' }).click();
      await expect(policy.getByRole('checkbox')).not.toBeChecked();
      await expect(policy).not.toContainText('No exact product match');
    });
    test('intake stays blocked when the extracted quote omits the rate type', async ({ page }) => {
      // The test provider quotes only "36 months at 6.5%" and misses the next word.
      const panel = await extractApplication(page, disputedFile(terms.replace('6.5%', '6.5% fixed'), false));
      const check = panel.getByRole('region', { name: 'Intake check' });
      await expect(check).toContainText('Clarification needed');
      await expect(check).toContainText('7 of 8 fields cited');
      await panel.getByRole('textbox', { name: 'Annual rate' }).fill('6.5% fixed');
      await panel.getByRole('button', { name: 'Save answer' }).click();
      await expect(check).toContainText('PDF evidence needed');
      await check.locator('summary').press('Enter');
      await expect(check.getByText('Reviewer entry · No citation · Check page 1')).toBeVisible();
      await expect(check).not.toContainText('Ready for policy review');
    });

    test('intake checks a complete PDF without questions and rechecks without resubmitting it', async ({ page }) => {
      const writes: string[] = [];
      page.on('request', request => {
        if (['POST', 'PUT'].includes(request.method())) writes.push(new URL(request.url()).pathname);
      });
      const panel = await extractApplication(page, disputedFile(terms, false));
      const check = panel.getByRole('region', { name: 'Intake check' });
      await expect(check).toContainText('Ready for policy review');
      await expect(check).toContainText('8 of 8 fields cited');
      await expect(panel.getByRole('region', { name: 'Clarify application' })).toHaveCount(0);
      await check.locator('summary').press('Enter');
      await expect(check.getByText(/File reference · JW-021/)).toBeVisible();
      const read = page.waitForResponse(r => r.url().endsWith('/clarifications') && r.request().method() === 'GET');
      await check.getByRole('button', { name: 'Recheck intake' }).press('Enter');
      await read;
      await expect(check).toContainText('Ready for policy review');
      await panel.locator('input[type=file]').setInputFiles(disputedFile());
      await expect(check).toHaveCount(0);
      expect(writes).toEqual(['/api/v1/review/application', '/api/v1/review/application/extract']);
    });

    test('intake follows the exact cited choice and revokes readiness on reopen', async ({ page }) => {
      await page.setViewportSize({ width: 375, height: 720 });
      const panel = await extractApplication(page, disputedFile(terms));
      const check = panel.getByRole('region', { name: 'Intake check' });
      await expect(check).toContainText('Clarification needed');
      await panel.getByRole('radio', { name: /49,000.00 · Page 2/ }).press('Space');
      await panel.getByRole('button', { name: 'Save answer' }).press('Enter');
      await expect(check).toContainText('Ready for policy review');
      await check.locator('summary').press('Enter');
      await expect(check.getByText('Choice · Page 2')).toBeVisible();
      await expect(check.getByText('Requested amount · 49,000.00')).toBeVisible();
      expect(await check.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
      await panel.getByRole('button', { name: 'Edit Requested amount' }).click();
      await panel.getByRole('button', { name: 'Reopen question' }).click();
      await expect(check).toContainText('Clarification needed');
      await expect(check).not.toContainText('Choice · Page 2');
      await expect(check).not.toContainText('Ready for policy review');
    });

    test('intake rejects a false ready response and mismatched sources before recovery', async ({ page }) => {
      let reads = 0;
      await page.route(applicationUrl + '/extract/clarifications', async route => {
        const response = await route.fetch();
        const json = await response.json();
        if (++reads === 1) json.intake.status = 'ready_for_policy';
        else if (reads === 2) json.intake.cited[0] = 'amount';
        await route.fulfill({ response, json });
      });
      const panel = await extractApplication(page);
      for (let i = 0; i < 2; i++) {
        await expect(panel.getByText('Ready for policy review')).toHaveCount(0);
        await panel.getByRole('button', { name: 'Reload answers' }).click();
      }
      await expect(panel.getByText('Clarification needed')).toBeVisible();
      expect(reads).toBe(3);
    });

    test('clarification selects a cited conflict, validates entries and reopens a question on mobile', async ({ page }) => {
      await page.setViewportSize({ width: 375, height: 720 });
      const posts: string[] = [];
      page.on('request', req => { if (req.method() === 'POST') posts.push(new URL(req.url()).pathname); });
      const panel = await openQuestions(page);
      const save = panel.getByRole('button', { name: 'Save answer' });
      await expect(save).toBeDisabled();
      await expect(panel.getByRole('radio')).toHaveCount(2);
      await panel.getByRole('radio', { name: /49,000.00 · Page 2/ }).press('Space');
      await save.press('Enter');
      await expect(panel.getByText('Selected from page 2')).toBeVisible();
      // The simulated model marked the second amount and its currency uncertain.
      const currency = panel.getByRole('textbox', { name: 'Currency' });
      await currency.fill('CAD');
      await save.click();
      await expect(panel.getByRole('alert')).toContainText('currency');
      await expect(panel.getByText('4 open · 1 answered')).toBeVisible();
      await currency.fill('USD');
      await save.click();
      const rate = panel.getByRole('textbox', { name: 'Annual rate' });
      await rate.fill('500%');
      await save.click();
      await expect(panel.getByRole('alert')).toContainText('Check the value');
      await rate.fill('6.5%');
      await save.click();
      await expect(panel.getByText('Reviewer entry · No PDF citation')).toHaveCount(2);
      await panel.getByRole('button', { name: 'Leave open' }).click();
      await panel.getByRole('textbox', { name: 'Application received' }).fill('2026-12-09');
      await save.click();
      await panel.getByRole('textbox', { name: 'Loan term' }).fill('five years');
      await save.click();
      await expect(panel.getByText(/All questions answered/)).toBeVisible();
      const intake = page.getByRole('region', { name: 'Intake check' });
      await expect(intake).toContainText('PDF evidence needed');
      await expect(intake).toContainText('Needs PDF evidence · Currency, Annual rate, Loan term, Application received');
      await expect(intake).not.toContainText('Ready for policy review');
      await expect(panel.getByText('60 months')).toBeVisible();
      await panel.getByRole('button', { name: 'Edit Requested amount' }).click();
      await panel.getByRole('radio', { name: /48,000.00 · Page 1/ }).check();
      await panel.getByRole('button', { name: 'Update answer' }).click();
      await expect(panel.getByText('Selected from page 1')).toBeVisible();
      await panel.getByRole('button', { name: 'Edit Annual rate' }).click();
      await panel.getByRole('button', { name: 'Reopen question' }).click();
      await expect(panel.getByText('1 open · 4 answered')).toBeVisible();
      await expect(rate).toHaveValue('');
      await expect(page.locator('summary').filter({ hasText: 'Requested amount' })).toContainText('Conflict');
      expect(await panel.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
      expect(await page.evaluate(() => JSON.stringify(sessionStorage).includes('49,000.00'))).toBe(false);
      expect(posts).toEqual(['/api/v1/review/application', '/api/v1/review/application/extract']);
      await page.locator('input[type=file]').setInputFiles(examplePdf);
      await expect(panel).toHaveCount(0);
    });

    test('clarification rejects a save that changes a different answer and a stale reload', async ({ page }) => {
      const panel = await openQuestions(page);
      const save = panel.getByRole('button', { name: 'Save answer' });
      await panel.getByRole('radio', { name: /48,000.00 · Page 1/ }).check();
      await save.click();
      await panel.getByRole('textbox', { name: 'Currency' }).fill('USD');
      let reads = 0;
      await page.route(applicationUrl + '/extract/clarifications', async route => {
        const response = await route.fetch();
        const json = await response.json();
        if (route.request().method() === 'PUT') {
          // A valid quote, but the reviewer never selected this page.
          Object.assign(json.answers[0], { page: 2, evidence_index: 1, value: '49,000.00' });
        } else if (++reads === 1) {
          json.revision = 1;
          json.remaining.unshift(...json.answers.map((a: { key: string }) => a.key));
          json.answers = [];
        } else if (reads === 2) {
          // The last confirmed revision had exactly one answer, on page 1.
          json.revision = 2;
          json.remaining.unshift(json.answers.pop().key);
          Object.assign(json.answers[0], { page: 2, evidence_index: 1, value: '49,000.00' });
        }
        await route.fulfill({ response, json });
      });
      await save.click();
      const reload = page.getByRole('button', { name: 'Reload answers' });
      await expect(reload).toBeVisible();
      await expect(page.getByText('Selected from page 2')).toHaveCount(0);
      await reload.click();
      await expect(reload).toBeVisible();
      await reload.click();
      await expect(reload).toBeVisible();
      await reload.click();
      await expect(panel.getByText('Selected from page 1')).toBeVisible();
      await expect(panel.getByText('3 open · 2 answered')).toBeVisible();
    });

    test('clarification reloads a lost save without repeating it and rejects mismatched evidence', async ({ page }) => {
      const panel = await openQuestions(page);
      let writes = 0;
      let reads = 0;
      await page.route(applicationUrl + '/extract/clarifications', async route => {
        const response = await route.fetch();
        if (route.request().method() === 'PUT') {
          writes++;
          expect(response.status()).toBe(200);
          return route.abort();
        }
        const json = await response.json();
        if (++reads === 1) json.answers[0].page = 2;
        return route.fulfill({ response, json });
      });
      await panel.getByRole('radio', { name: /48,000.00 · Page 1/ }).check();
      await panel.getByRole('button', { name: 'Save answer' }).click();
      const reload = page.getByRole('button', { name: 'Reload answers' });
      await reload.click();
      await expect(reload).toBeVisible();
      await expect(page.getByText('Selected from page 2')).toHaveCount(0);
      await reload.click();
      await expect(panel.getByText('Selected from page 1')).toBeVisible();
      expect([writes, reads]).toEqual([1, 2]);
      await page.getByRole('button', { name: 'New Chat' }).click();
      await expect(panel).toHaveCount(0);
    });

    test('oversized application text stops locally without offering recovery', async ({ page }) => {
      await openChat(page);
      const panel = await openApplication(page);
      await panel.locator('input[type=file]').setInputFiles(disputedFile(' training'.repeat(8000)));
      await panel.getByRole('checkbox').check();
      await panel.getByRole('button', { name: 'Upload and validate' }).click();
      await panel.getByRole('checkbox', { name: /Send all page text/ }).check();
      await panel.getByRole('button', { name: 'Extract fields with Mistral' }).click();
      await expect(panel.getByText(/No model call was made.*shorter training PDF/)).toBeVisible();
      await expect(panel.getByRole('button', { name: 'Recover extraction' })).toHaveCount(0);
    });

    test('application extraction recovers a lost reply without a second model request', async ({ page }) => {
      await openChat(page);
      const panel = await openApplication(page);
      await panel.locator('input[type=file]').setInputFiles(disputedFile());
      await panel.getByRole('checkbox').check();
      await panel.getByRole('button', { name: 'Upload and validate' }).click();
      const start = panel.getByRole('button', { name: 'Extract fields with Mistral' });
      await expect(start).toBeVisible();
      let calls = 0;
      await page.route(applicationUrl + '/extract', async route => {
        calls++;
        const done = await route.fetch();
        expect(done.status()).toBe(200);
        await route.abort();
      });
      await panel.getByRole('checkbox', { name: /Send all page text/ }).check();
      await start.click();
      await panel.getByRole('button', { name: 'Recover extraction' }).click({ timeout: 8000 });
      await expect(panel.getByText(/Recovered · No new call/)).toBeVisible();
      await expect(panel.locator('summary').filter({ hasText: 'File reference' })).toContainText('JW-021');
      expect(calls).toBe(1);
      await page.getByRole('button', { name: 'New Chat' }).click();
      await expect(page.getByText(/JW-021/)).toHaveCount(0);
    });
  }

  test('application upload requires confirmation and validates locally without sending the draft', async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 700 });
    await openChat(page);
    const draft = page.getByPlaceholder(/Type your message/);
    await draft.fill('Keep this draft');
    let uploads = 0;
    const unexpected: string[] = [];
    page.on('request', req => {
      if (req.method() !== 'POST') return;
      if (req.url().endsWith('/review/application')) uploads++;
      else unexpected.push(req.method());
    });
    const panel = await openApplication(page);
    const chooser = page.waitForEvent('filechooser');
    await panel.getByRole('button', { name: 'Choose PDF' }).press('Enter');
    await (await chooser).setFiles(examplePdf);
    const validate = panel.getByRole('button', { name: 'Upload and validate' });
    await expect(validate).toBeDisabled();
    await panel.getByRole('checkbox').press('Space');
    expect(uploads).toBe(0);
    const sent = page.waitForResponse(res => res.request().method() === 'POST' && res.url().endsWith('/review/application'));
    await validate.press('Enter');
    const response = await sent;
    const upload = response.request();
    expect(upload.headers()['content-type']).toBe('application/pdf');
    expect(response.status()).toBe(200);
    expect(upload.url()).not.toContain('file-requirements');
    await expect(panel.getByRole('status')).toContainText('PDF passed validation');
    expect(await panel.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
    expect(await page.evaluate(() => JSON.stringify(sessionStorage).includes('file-requirements'))).toBe(false);
    await panel.getByRole('button', { name: 'Remove' }).click();
    await expect(panel.getByRole('status')).toHaveCount(0);
    await page.getByRole('button', { name: 'Back to chat' }).click();
    await expect(draft).toHaveValue('Keep this draft');
    expect(uploads).toBe(1);
    expect(unexpected).toEqual([]);
  });

  test('application picker blocks unsupported files and the server rejects a renamed file', async ({ page }) => {
    await openChat(page);
    const panel = await openApplication(page);
    const picker = panel.locator('input[type=file]');
    let uploads = 0;
    page.on('request', req => {
      if (req.method() === 'POST' && req.url().endsWith('/review/application')) uploads++;
    });
    await picker.setInputFiles({ name: 'sample.txt', mimeType: 'text/plain', buffer: Buffer.from('Text') });
    await expect(panel.getByRole('alert')).toContainText('.pdf extension');
    await picker.setInputFiles({ name: 'empty.pdf', mimeType: 'application/pdf', buffer: Buffer.alloc(0) });
    await expect(panel.getByRole('alert')).toContainText('empty');
    await picker.setInputFiles({ name: 'large.pdf', mimeType: 'application/pdf', buffer: Buffer.alloc(5242881) });
    await expect(panel.getByRole('alert')).toContainText('5 MiB');
    expect(uploads).toBe(0);
    await picker.setInputFiles({ name: 'sample.pdf', mimeType: 'application/pdf', buffer: Buffer.from('Invalid') });
    await panel.getByRole('checkbox').check();
    await panel.getByRole('button', { name: 'Upload and validate' }).click();
    await expect(panel.getByRole('alert')).toContainText('damaged or invalid');
    expect(uploads).toBe(1);
    await picker.setInputFiles(examplePdf);
    await expect(panel.getByRole('checkbox')).not.toBeChecked();
    await expect(panel.getByRole('alert')).toHaveCount(0);
    await page.getByRole('button', { name: 'New Chat' }).click();
    await expect(panel).toHaveCount(0);
    await openApplication(page);
    await expect(panel.getByRole('button', { name: 'Choose PDF' })).toBeVisible();
    await expect(panel.getByRole('checkbox')).toHaveCount(0);
  });

  test('application settings restrict file checks to local endpoints and bounded limits', () => {
    const origin = 'http://localhost:3001';
    for (const base of ['https://example.org/api', '//example.org/api', 'https://localhost.example.org/api',
      'http://localhost@example.org/api', 'file:///api', 'http://[', '/api?redirect=other']) {
      expect(application.localApplicationEndpoint(base, origin)).toBeUndefined();
    }
    for (const base of ['/api/v1', 'http://127.0.0.1:8000/api/v1', 'https://[::1]/api/v1']) {
      expect(application.localApplicationEndpoint(base, origin)).toBe(new URL(base, origin).href + '/review/application');
    }
    expect(application.localApplicationEndpoint('/api', 'https://example.org')).toBeUndefined();
    expect(application.readLimits({ max_pages: 21, max_bytes: 5242880 })).toBeUndefined();
    expect(application.readLimits({ max_pages: 20, max_bytes: 5242881 })).toBeUndefined();
  });

  test('application recovery gets the saved result without uploading a second time', async ({ page }) => {
    await openChat(page);
    const panel = await openApplication(page);
    let uploads = 0;
    let recoveries = 0;
    let requestId: string | undefined;
    await page.route(applicationUrl, async route => {
      uploads++;
      requestId = route.request().headers()['x-review-request'];
      const original = await route.fetch();
      expect(original.status()).toBe(200);
      await route.abort();
    });
    await page.route(applicationUrl + '/receipt', async route => {
      recoveries++;
      expect(route.request().method()).toBe('GET');
      expect(route.request().postData()).toBeNull();
      expect(route.request().headers()['x-review-request'] === requestId).toBeTruthy();
      await route.continue();
    });
    await panel.locator('input[type=file]').setInputFiles(examplePdf);
    await panel.getByRole('checkbox').check();
    await panel.getByRole('button', { name: 'Upload and validate' }).click();
    await expect(panel.getByRole('alert')).toContainText('Could not verify');
    expect(recoveries).toBe(0);
    await panel.getByRole('button', { name: 'Recover result' }).click({ timeout: 3000 });
    await expect(panel.getByRole('status')).toContainText('PDF passed validation');
    expect(uploads).toBe(1);
    expect(recoveries).toBe(1);
  });

  test('application receipt mismatches and eviction require a new confirmation', async ({ page }) => {
    await openChat(page);
    const panel = await openApplication(page);
    let count = 0;
    await page.route(/\/review\/application(?:\/receipt)?$/, route => {
      count++;
      expect(route.request().method()).toBe(count === 1 ? 'POST' : 'GET');
      if (count === 4) return route.fulfill({ status: 410 });
      return route.fulfill({ json: {
        request_id: count === 1 ? 'wrong' : route.request().headers()['x-review-request'],
        byte_count: statSync(examplePdf).size + (count === 2 ? 1 : 0),
        transfer_cancelled: false, replayed: count === 2,
        check: { outcome: 'valid', pages: 1, unreadable_pages: [] } } });
    });
    await panel.locator('input[type=file]').setInputFiles(examplePdf);
    await panel.getByRole('checkbox').check();
    for (const attempt of [1, 2, 3]) {
      await panel.getByRole('button', { name: attempt === 1 ? 'Upload and validate' : 'Recover result' }).click();
      await expect(panel.getByRole('alert')).toContainText('Could not verify');
      await expect(panel.getByRole('button', { name: 'Recover result' })).toBeEnabled();
      await expect(panel.getByText('PDF passed validation')).toHaveCount(0);
      expect(count).toBe(attempt);
    }
    await panel.getByRole('button', { name: 'Recover result' }).click();
    await expect(panel.getByRole('alert')).toContainText('No saved result');
    await expect(panel.getByRole('checkbox')).not.toBeChecked();
    await expect(panel.getByRole('button', { name: 'Upload and validate' })).toBeDisabled();
    expect(count).toBe(4);
  });

  test('review starts only on an explicit action and shows each real graph path', async ({ page }) => {
    let starts = 0;
    page.on('request', req => { if (req.url().endsWith('/review/start')) starts++; });
    await openChat(page);
    await ask(page, 'Review this loan application', /Choose Review file/);
    await reviewButton(page).press('Enter');
    const panel = page.getByRole('region', { name: 'File review' });
    const traffic: string[] = [];
    page.on('request', req => {
      if (req.url().startsWith(backend + '/') || req.url().includes('/process')) traffic.push(req.method());
    });
    const cases = [
      ['Missing item', 2, 'cash-flow summary and its receipt date'],
      ['Complete file', 3, 'ready for human review'],
      ['One timeout', 4, 'ready for human review'],
      ['Policy outage', 4, 'Refer to a reviewer'],
    ] as const;
    for (const [index, [label, count, outcome]] of cases.entries()) {
      await panel.getByRole('button', { name: new RegExp(label) }).press('Space');
      expect(starts).toBe(index);
      await panel.getByRole('button', { name: 'Start review' }).press('Enter');
      await expect(panel.getByRole('listitem')).toHaveCount(count);
      await expect(panel.getByText('Input and output checked')).toHaveCount(count - 1);
      await expect(panel.getByRole('listitem').last()).toContainText(outcome);
      expect(starts).toBe(index + 1);
    }
    expect(traffic).toEqual([]);
    await page.getByRole('button', { name: 'New Chat' }).click();
    await expect(panel).toHaveCount(0);
    await expect(page.getByLabel('Chat history').locator('pre')).toHaveCount(0);
    await reviewButton(page).click();
    await expect(panel.getByRole('listitem')).toHaveCount(0);
  });

  test('review cancels a pending transfer without changing ownership on a phone', async ({ page, request }) => {
    await page.setViewportSize({ width: 375, height: 700 });
    await openChat(page);
    await propose(page);
    const before = await loans(request, 'alex');
    await reviewButton(page).click();
    await page.getByRole('button', { name: 'Start review' }).click();
    await expect(page.getByText('Pending transfer cancelled. No loans moved.')).toBeVisible();
    const panel = page.getByRole('region', { name: 'File review' });
    expect(await panel.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
    await page.getByRole('button', { name: 'Back to chat' }).click();
    await ask(page, 'Yes', /no pending transfer/i);
    expect(await loans(request, 'alex')).toEqual(before);
  });
}
const financeReply = {
  status: 'SUCCESS', tool_used: 'search_financial_documents', message: 'Public extract',
  data: { source: 'regulation', retrieved: 5, historical: false, citations: [{
    document_id: 'CFPB-1024.40', title: 'Continuity of contact', edition: '2023-04-19', anchor: 'b-2', page: null,
    quote: 'Example extract <b>inert</b>',
    url: 'https://www.consumerfinance.gov/rules-policy/regulations/1024/40/#b-2',
  }] },
};

const retrieveDecision = { step: 'retrieve', reason: 'source_selected' };
const assessDecision = { step: 'assess', reason: 'passages_found' };
const retrievalCheck = { worker: 'retrieve', input_valid: true, output_valid: true, count: 5 };
const selectionCheck = { worker: 'assess', input_valid: true, output_valid: true, count: 1 };

test('explicit public review isolates the draft, binds the evidence and retries the same request', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 700 });
  await page.route('**/api/v1/review/sources', route => route.fulfill({ json: financialScopes }));
  const starts: Record<string, string>[] = [];
  let unexpected = 0;
  page.on('request', req => {
    if (req.url().includes('/process') || req.url().endsWith('/review/start')) unexpected++;
  });
  await page.route('**/api/v1/review/evidence', route => {
    const body = route.request().postDataJSON();
    starts.push(body);
    if (starts.length === 1) return route.abort();
    return route.fulfill({ json: { ...financeReply, financial_source: 'regulation', request_id: body.request_id,
      replayed: true, transfer_cancelled: false, steps: ['retrieve', 'assess', 'cite'],
      validation: { revision: 1, checks: [retrievalCheck, selectionCheck] },
      supervisor: [retrieveDecision, assessDecision, { step: 'cite', reason: 'verified' }],
      metadata: { model_calls: 0, tool_calls: 0, latency_ms: 5 } } });
  });
  await openChat(page);
  await page.getByPlaceholder(/Type your message/).fill('Keep this private draft');
  await reviewButton(page).click();
  const panel = page.getByRole('region', { name: 'Public document review' });
  const askPublic = panel.getByRole('textbox', { name: 'Public question' });
  const start = panel.getByRole('button', { name: 'Start live review' });
  await expect(start).toBeDisabled();
  await expect(askPublic).toHaveValue('');
  await askPublic.fill('Which records?');
  expect(starts).toHaveLength(0);
  await start.click();
  await panel.getByRole('button', { name: 'Retry review' }).click();
  await expect(panel.getByRole('blockquote')).toContainText('Example extract');
  await expect(panel.getByText(/Replayed result · 0 Mistral model calls/)).toBeVisible();
  await panel.getByText('Supervisor decisions').press('Enter');
  await expect(panel.getByText(/passed the evidence and source checks/)).toBeVisible();
  await panel.getByText('Validation checks · Passed').press('Enter');
  await expect(panel.getByText(/5 passages passed source checks/)).toBeVisible();
  await expect(panel.getByText(/1 passage selected from the verified results/)).toBeVisible();
  expect(await panel.evaluate(el => el.scrollWidth <= el.clientWidth)).toBeTruthy();
  expect(starts).toHaveLength(2);
  expect(starts[1]).toEqual({ ...starts[0], replay_only: true });
  expect(starts[0].text).toBe('Which records?');
  await panel.getByRole('combobox').selectOption('historical_manual');
  await expect(askPublic).toHaveValue('');
  await askPublic.fill('Which manual?');
  await start.click();
  await expect(panel.getByRole('alert')).toContainText('No verified result');
  await expect(panel.getByRole('blockquote')).toHaveCount(0);
  expect(unexpected).toBe(0);
  await page.getByRole('button', { name: 'Back to chat' }).click();
  await expect(page.getByPlaceholder(/Type your message/)).toHaveValue('Keep this private draft');
});

test('supervisor explains skipped assessment, unsupported questions and manual stops without new calls', async ({ page }) => {
  await page.route('**/api/v1/review/sources', route => route.fulfill({ json: financialScopes }));
  const outcomes = [
    [retrieveDecision, { step: 'insufficient', reason: 'no_passages' }],
    [retrieveDecision, assessDecision, { step: 'insufficient', reason: 'unsupported' }],
    [retrieveDecision, assessDecision, { step: 'manual_review', reason: 'unverified' }],
    [retrieveDecision, { step: 'manual_review', reason: 'call_limit' }],
    [retrieveDecision, { step: 'manual_review', reason: 'invalid_passages' }],
  ];
  let starts = 0;
  await page.route('**/api/v1/review/evidence', route => {
    const supervisor = outcomes[starts++];
    return route.fulfill({ json: { ...financeReply, data: null, status: 'MESSAGE', financial_source: 'regulation',
      request_id: route.request().postDataJSON().request_id, replayed: false, transfer_cancelled: false,
      steps: supervisor.map(d => d.step), supervisor,
      metadata: { model_calls: supervisor.length === 3 ? 1 : 0, tool_calls: 1, latency_ms: 150 } } });
  });
  await openChat(page);
  await reviewButton(page).click();
  const panel = page.getByRole('region', { name: 'Public document review' });
  const reasons = [/model check was skipped/, /did not support the full question/,
    /selection could not be verified/, /reached its call limit/, /failed the source checks/];
  for (const [i, reason] of reasons.entries()) {
    await panel.getByRole('textbox').fill('Which section ' + (i + 1) + '?');
    await panel.getByRole('button', { name: 'Start live review' }).click();
    await panel.getByText('Supervisor decisions').click();
    await expect(panel.getByText(reason)).toBeVisible();
    await expect(panel.getByText(i < 2 ? /Which section or event/ : /Check the selected source manually/)).toBeVisible();
    await expect(panel.getByRole('blockquote')).toHaveCount(0);
    if (i === 0) await expect(panel.getByText('Retrieve → Insufficient evidence')).toBeVisible();
    expect(starts).toBe(i + 1);
  }
});

test('the review distinguishes valid abstention from rejected output', async ({ page }) => {
  await page.route('**/api/v1/review/sources', route => route.fulfill({ json: financialScopes }));
  let starts = 0;
  await page.route('**/api/v1/review/evidence', route => {
    const rejected = ++starts === 2;
    const last = rejected ? { step: 'manual_review', reason: 'unverified' } :
      { step: 'insufficient', reason: 'unsupported' };
    return route.fulfill({ json: {
      ...financeReply, status: 'MESSAGE', data: null, financial_source: 'regulation',
      request_id: route.request().postDataJSON().request_id, transfer_cancelled: false, replayed: false,
      steps: ['retrieve', 'assess', last.step], supervisor: [retrieveDecision, assessDecision, last],
      validation: { revision: 1, checks: [retrievalCheck,
        { ...selectionCheck, output_valid: !rejected, count: rejected ? null : 0 }] },
      metadata: { model_calls: 1, tool_calls: 1, latency_ms: 50 },
    } });
  });
  await openChat(page);
  await reviewButton(page).click();
  const panel = page.getByRole('region', { name: 'Public document review' });
  await panel.getByRole('textbox').fill('Which records?');
  await panel.getByRole('button', { name: 'Start live review' }).click();
  await panel.getByText('Validation checks · Passed').click();
  await expect(panel.getByText(/No supporting passage selected/)).toBeVisible();
  await panel.getByRole('button', { name: 'Run again' }).click();
  await panel.getByText('Validation checks · Review stopped').click();
  await expect(panel.getByText(/Output rejected/)).toBeVisible();
  await expect(panel.getByRole('blockquote')).toHaveCount(0);
  expect(starts).toBe(2);
});

test('the review cannot cite when validation is stale or differs from the displayed evidence', async ({ page }) => {
  await page.route('**/api/v1/review/sources', route => route.fulfill({ json: financialScopes }));
  const invalid = [
    { revision: 2, checks: [retrievalCheck, selectionCheck] },
    { revision: 1, checks: [selectionCheck, retrievalCheck] },
    { revision: 1, checks: [retrievalCheck, { ...selectionCheck, count: 2 }] },
    { revision: 1, checks: [{ ...retrievalCheck, count: 4 }, selectionCheck] },
    { revision: 1, checks: [retrievalCheck, { ...selectionCheck, input_valid: false }] },
  ];
  let starts = 0;
  await page.route('**/api/v1/review/evidence', route => route.fulfill({ json: {
    ...financeReply, financial_source: 'regulation', request_id: route.request().postDataJSON().request_id,
    transfer_cancelled: false, replayed: false, steps: ['retrieve', 'assess', 'cite'],
    supervisor: [retrieveDecision, assessDecision, { step: 'cite', reason: 'verified' }],
    validation: invalid[starts++], metadata: { model_calls: 1, tool_calls: 1, latency_ms: 80 },
  } }));
  await openChat(page);
  await reviewButton(page).click();
  const panel = page.getByRole('region', { name: 'Public document review' });
  for (const i of invalid.keys()) {
    await panel.getByRole('textbox').fill('Which records? ' + i);
    await panel.getByRole('button', { name: 'Start live review' }).click();
    await expect(panel.getByRole('alert')).toContainText('No verified result');
    await expect(panel.getByRole('blockquote')).toHaveCount(0);
  }
  expect(starts).toBe(invalid.length);
});

test('review handles a missing worker update before a search without prompting for a retry', async ({ page }) => {
  await page.route('**/api/v1/review/sources', route => route.fulfill({ json: financialScopes }));
  await page.route('**/api/v1/review/evidence', route => route.fulfill({ json: {
    ...financeReply, status: 'MESSAGE', data: null, financial_source: 'regulation',
    request_id: route.request().postDataJSON().request_id, transfer_cancelled: false, replayed: false,
    steps: ['retrieve', 'manual_review'],
    supervisor: [retrieveDecision, { step: 'manual_review', reason: 'no_progress' }],
    validation: { revision: 1, checks: [{ ...retrievalCheck, output_valid: false, count: null }] },
    metadata: { model_calls: 0, tool_calls: 0, latency_ms: 5 },
  } }));
  await openChat(page);
  await reviewButton(page).click();
  const panel = page.getByRole('region', { name: 'Public document review' });
  await panel.getByRole('textbox').fill('Which records?');
  await panel.getByRole('button', { name: 'Start live review' }).click();
  await expect(panel.getByText('Validation checks · Review stopped')).toBeVisible({ timeout: 3000 });
  await expect(panel.getByRole('button', { name: 'Retry review' })).toHaveCount(0);
});

test('review hides diagnostics after failed validation or inconsistent abstention', async ({ page }) => {
  await page.route('**/api/v1/review/sources', route => route.fulfill({ json: financialScopes }));
  const passage = { ...ranking.passages[0], previous_rank: null, document_id: 'CFPB-1024.40',
    version: '2023-04-19', section: 'b-2', page: null, cited: false };
  const retrieval = { ...ranking, scope: 'regulation', strategy: 'semantic', as_of: passage.version,
    candidates: 1, passages: [passage] };
  let i = 0;
  await page.route('**/api/v1/review/evidence', route => {
    const rejected = i === 0;
    const last = rejected ? { step: 'manual_review', reason: 'unverified' }
      : { step: 'insufficient', reason: 'unsupported' };
    const count = i++ === 1 ? 2 : 1;
    return route.fulfill({ json: {
      ...financeReply, status: 'MESSAGE', data: null, financial_source: 'regulation', retrieval,
      request_id: route.request().postDataJSON().request_id, transfer_cancelled: false, replayed: false,
      steps: ['retrieve', 'assess', last.step], supervisor: [retrieveDecision, assessDecision, last],
      validation: { revision: 1, checks: [{ ...retrievalCheck, count },
        { ...selectionCheck, output_valid: !rejected, count: rejected ? null : 0 }] },
      metadata: { model_calls: 1, tool_calls: 1, latency_ms: 5 },
    } });
  });
  await openChat(page);
  await reviewButton(page).click();
  const panel = page.getByRole('region', { name: 'Public document review' });
  for (const index of [0, 1, 2]) {
    await panel.getByRole('textbox').fill('Which records? ' + index);
    await panel.getByRole('button', { name: 'Start live review' }).click();
    await expect(panel.getByText(/Validation checks/)).toBeVisible();
    await expect(panel.getByText('View retrieval details')).toHaveCount(index === 2 ? 1 : 0, { timeout: 1800 });
  }
});

test('review rejects repeated citations even when their count matches the summary', async ({ page }) => {
  await page.route('**/api/v1/review/sources', route => route.fulfill({ json: financialScopes }));
  const citation = financeReply.data.citations[0];
  await page.route('**/api/v1/review/evidence', route => route.fulfill({ json: {
    ...financeReply, financial_source: 'regulation', request_id: route.request().postDataJSON().request_id,
    data: { ...financeReply.data, citations: [citation, citation] },
    replayed: false, transfer_cancelled: false, steps: ['retrieve', 'assess', 'cite'],
    supervisor: [retrieveDecision, assessDecision, { step: 'cite', reason: 'verified' }],
    validation: { revision: 1, checks: [retrievalCheck, { ...selectionCheck, count: 2 }] },
    metadata: { model_calls: 1, tool_calls: 1, latency_ms: 15 },
  } }));
  await openChat(page);
  await reviewButton(page).click();
  const panel = page.getByRole('region', { name: 'Public document review' });
  await panel.getByRole('textbox').fill('Which records?');
  await panel.getByRole('button', { name: 'Start live review' }).click();
  await expect(panel.getByRole('alert')).toContainText('No verified result', { timeout: 3000 });
  await expect(panel.getByRole('blockquote')).toHaveCount(0);
});

test('the widget suppresses citations when supervisor decisions disagree with the path', async ({ page }) => {
  await page.route('**/api/v1/review/sources', route => route.fulfill({ json: financialScopes }));
  await page.route('**/api/v1/review/evidence', route => route.fulfill({ json: {
    ...financeReply, request_id: route.request().postDataJSON().request_id, financial_source: 'regulation',
    replayed: false, transfer_cancelled: false, steps: ['retrieve', 'assess', 'cite'],
    supervisor: [retrieveDecision, assessDecision, { step: 'cite', reason: 'unsupported' }],
    metadata: { model_calls: 1, tool_calls: 1, latency_ms: 15 },
  } }));
  await openChat(page);
  await reviewButton(page).click();
  const panel = page.getByRole('region', { name: 'Public document review' });
  await panel.getByRole('textbox').fill('Which records?');
  await panel.getByRole('button', { name: 'Start live review' }).click();
  await expect(panel.getByRole('alert')).toContainText('No verified result');
  await expect(panel.getByRole('blockquote')).toHaveCount(0);
  await expect(panel.getByText('Supervisor decisions')).toHaveCount(0);
});

test('supervised reviews reject contradictory usage or a citation from a different edition', async ({ page }) => {
  await page.route('**/api/v1/review/sources', route => route.fulfill({ json: financialScopes }));
  const inconsistent = [
    { replayed: false, model_calls: 0, tool_calls: 1 },
    { replayed: true, model_calls: 0, tool_calls: 1 },
    { replayed: false, model_calls: 1, tool_calls: 2 },
    { replayed: false, model_calls: 1, tool_calls: 1, edition: '2021-01-01' },
  ];
  let count = 0;
  await page.route('**/api/v1/review/evidence', route => {
    const { replayed, model_calls, tool_calls, edition } = inconsistent[count++];
    const citation = financeReply.data.citations[0];
    return route.fulfill({ json: {
      ...financeReply, request_id: route.request().postDataJSON().request_id, financial_source: 'regulation',
      data: { ...financeReply.data, citations: [{ ...citation, edition: edition ?? citation.edition }] },
      replayed, transfer_cancelled: false, steps: ['retrieve', 'assess', 'cite'],
      supervisor: [retrieveDecision, assessDecision, { step: 'cite', reason: 'verified' }],
      metadata: { model_calls, tool_calls, latency_ms: 15 },
    } });
  });
  await openChat(page);
  await reviewButton(page).click();
  const panel = page.getByRole('region', { name: 'Public document review' });
  for (const i of inconsistent.keys()) {
    await panel.getByRole('textbox').fill('Which records? ' + i);
    await panel.getByRole('button', { name: 'Start live review' }).click();
    await expect(panel.getByRole('alert')).toContainText('No verified result', { timeout: 3000 });
    await expect(panel.getByRole('blockquote')).toHaveCount(0);
  }
  expect(count).toBe(inconsistent.length);
});

test('a gateway error can only recover an existing review before a new paid start', async ({ page }) => {
  await page.route('**/api/v1/review/sources', route => route.fulfill({ json: financialScopes }));
  const requests: { request_id: string; replay_only?: boolean }[] = [];
  await page.route('**/api/v1/review/evidence', route => {
    const body = route.request().postDataJSON();
    requests.push(body);
    if (requests.length === 1) return route.fulfill({ status: 502 });
    if (requests.length === 2) return route.fulfill({ status: 410 });
    return route.fulfill({ json: { ...financeReply, financial_source: 'regulation', request_id: body.request_id,
      replayed: false, transfer_cancelled: false, steps: ['retrieve', 'assess', 'cite'],
      metadata: { model_calls: 1, latency_ms: 90 } } });
  });
  await openChat(page);
  await reviewButton(page).click();
  const panel = page.getByRole('region', { name: 'Public document review' });
  await panel.getByRole('textbox').fill('Which records?');
  const start = panel.getByRole('button', { name: 'Start live review' });
  await start.click();
  await expect(panel.getByRole('alert')).toContainText('saved result');
  await panel.getByRole('button', { name: 'Retry review' }).click();
  await expect(panel.getByRole('alert')).toContainText('No saved result');
  expect(requests).toHaveLength(2);
  expect(requests[1]).toEqual({ ...requests[0], replay_only: true });
  await start.click();
  await expect(panel.getByRole('blockquote')).toContainText('Example extract');
  expect(requests[2].request_id).not.toBe(requests[0].request_id);
  expect(requests[2].replay_only).toBeFalsy();
});

test('reopening a review cannot switch from live documents to samples or discard the question', async ({ page }) => {
  let online = true;
  await page.route('**/api/v1/review/sources', route => route.fulfill({ json: online ? financialScopes : [] }));
  await page.route(reviewOptions, route => route.fulfill({ json: ['complete'] }));
  await openChat(page);
  await reviewButton(page).click();
  const panel = page.getByRole('region', { name: 'Public document review' });
  await panel.getByRole('textbox').fill('Which records?');
  await page.getByRole('button', { name: 'Close chatbot' }).click();
  online = false;
  await page.getByRole('button', { name: 'Open chatbot' }).click();
  await expect(panel.getByRole('alert')).toContainText('unavailable');
  await expect(panel.getByRole('textbox')).toHaveValue('Which records?');
  await expect(panel.getByRole('button', { name: 'Start live review' })).toBeDisabled();
  await expect(page.getByRole('region', { name: 'File review' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Back to chat' }).click();
  await reviewButton(page).click();
  await expect(page.getByRole('region', { name: 'File review' })).toBeVisible();
});

test('financial source picker shows full agency names without submitting a search', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 700 });
  await page.route(scopeUrl, route => route.fulfill({ json: financialScopes }));
  let searches = 0;
  await page.route('**/api/v1/process/structured', route => {
    searches++;
    return route.abort();
  });
  await openChat(page, '/metrics');
  const picker = sourcePicker(page);
  // A collapsed native select can expose options without the optgroup nodes.
  await expect(picker.locator(`optgroup[label="${cfpb}"] option`)).toHaveText([
    'CFPB · Regulation X', 'CFPB · Official interpretations',
  ]);
  await expect(picker.locator(`optgroup[label="${va}"] option`)).toHaveText(['VA · Manual 26-3 (archived)']);
  for (const source of financialScopes) {
    await picker.selectOption(source);
    const agency = source === 'historical_manual' ? va : cfpb;
    const selected = picker.locator('option:checked');
    const title = (await selected.innerText()).split(' · ')[1];
    await expect(selected).toHaveAccessibleName(agency + ' · ' + title);
    await expect(picker).toHaveAccessibleDescription(agency + ' Read only · Each question runs a paid search. Use public information only.');
    await expect(page.locator('#chat-source-helper-text')).toContainText(agency);
    expect(await page.getByLabel('Chatbot window').evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true);
  }
  await picker.selectOption('');
  await expect(page.locator('#chat-source-helper-text')).toHaveCount(0);
  expect(searches).toBe(0);
});

test('financial results and abstentions show their own read-only rankings', async ({ page }) => {
  await page.route(scopeUrl, route => route.fulfill({ json: financialScopes }));
  const passage = { ...ranking.passages[0], previous_rank: null, document_id: 'CFPB-1024.40',
    version: '2023-04-19', section: 'b-2', page: null, excerpt: financeReply.data.citations[0].quote };
  const retrieval = { ...ranking, scope: 'regulation', strategy: 'semantic', as_of: passage.version,
    candidates: 1, passages: [passage] };
  let count = 0;
  await page.route('**/api/v1/process/structured', route => route.fulfill({ json: ++count === 1
    ? { ...financeReply, data: { ...financeReply.data, retrieved: 1 }, retrieval }
    : { message: 'No evidence.', status: 'MESSAGE', tool_used: 'search_financial_documents',
      retrieval: { ...retrieval, passages: [{ ...passage, cited: false }] } } }));
  await openChat(page, '/metrics');
  await sourcePicker(page).selectOption('regulation');
  await ask(page, 'Which records?', /Regulation X/);
  await ask(page, 'What address?', /No evidence/);
  await sourcePicker(page).selectOption('historical_manual');
  const toggles = page.getByText('View retrieval details', { exact: true });
  await expect(toggles).toHaveCount(2);
  await toggles.first().click();
  await toggles.last().click();
  const panels = page.getByRole('region', { name: 'Retrieval details' });
  await expect(panels.first()).toContainText(cfpb + ' · Regulation X');
  await expect(panels.last()).toContainText(cfpb + ' · Regulation X');
  await expect(panels.first().locator('li')).toContainText('Cited');
  await expect(panels.last().locator('li')).toContainText('Not cited');
  expect(count).toBe(2);
});

test('financial ranking matches each cited excerpt once, even at a shared location', async ({ page }) => {
  const citation = financeReply.data.citations[0];
  const quote = 'A second record.\n  ' + '📘'.repeat(230);
  const other = { ...citation, quote };
  const excerpt = Array.from(quote.replace(/\s+/g, ' ')).slice(0, 219).join('') + '…';
  const row = { ...ranking.passages[0], previous_rank: null, document_id: citation.document_id,
    version: citation.edition, section: citation.anchor, page: null, excerpt: citation.quote };
  const second = { ...row, rank: 2, excerpt };
  const rows = [[row, { ...row, rank: 2 }], [row, { ...second, excerpt: 'Unrelated text' }],
    [row, { ...second, sent: false }], [{ ...second, rank: 1 }, { ...row, rank: 2 }]];
  await page.route(scopeUrl, route => route.fulfill({ json: financialScopes }));
  let index = 0;
  await page.route('**/api/v1/process/structured', route => route.fulfill({ json: {
    ...financeReply, data: { ...financeReply.data, retrieved: 2, citations: [citation, other] },
    retrieval: { ...ranking, scope: 'regulation', strategy: 'semantic', as_of: citation.edition,
      candidates: 2, passages: rows[index++] },
  } }));
  await openChat(page, '/metrics');
  await sourcePicker(page).selectOption('regulation');
  for (const i of rows.keys()) await ask(page, 'Records ' + i, /Regulation X/);
  const panels = page.getByText('View retrieval details', { exact: true });
  await expect(panels).toHaveCount(1);
  await panels.click();
  await expect(page.getByRole('region', { name: 'Retrieval details' }).locator('li').first()).toContainText(excerpt);
  expect(index).toBe(4);
});

test('financial chat isolates the source, displays safe extracts and resets with New Chat', async ({ page }) => {
  await page.route(scopeUrl, route => route.fulfill({ json: financialScopes }));
  await page.route(strategiesUrl, route => route.fulfill({ json: strategyOptions }));
  const business: string[] = [];
  page.on('request', req => {
    if (req.url().startsWith(backend + '/')) business.push(req.method());
  });
  const submissions: { financial_source?: string; search_strategy?: string }[] = [];
  await page.route('**/api/v1/process/structured', route => {
    submissions.push(route.request().postDataJSON());
    return route.fulfill({ json: financeReply });
  });
  await openChat(page, '/metrics');
  const picker = sourcePicker(page);
  await expect(picker).toHaveValue('');
  await expect(strategyPicker(page)).toBeVisible();
  await picker.selectOption('regulation');
  await expect(strategyPicker(page)).toHaveCount(0);
  await ask(page, 'Which records?', /Regulation X.*2023-04-19/);
  expect(submissions[0].financial_source).toBe('regulation');
  expect(submissions[0].search_strategy).toBeUndefined();
  const panel = page.getByRole('region', { name: 'Financial sources' });
  await expect(panel.getByRole('link')).toHaveAttribute('href', financeReply.data.citations[0].url);
  await expect(panel.locator('blockquote')).toHaveText('Example extract <b>inert</b>');
  await expect(panel.locator('b')).toHaveCount(0);
  await page.evaluate(() => {
    const saved = JSON.parse(sessionStorage.getItem('loan-chat-v1')!);
    saved.messages.at(-1).text = 'CFPB · Regulation X · 2023-04-19 edition';
    sessionStorage.setItem('loan-chat-v1', JSON.stringify(saved));
  });
  await page.reload();
  await page.getByRole('button', { name: 'Open chatbot' }).click();
  await expect(panel).toBeVisible();
  await expect(page.getByLabel('Chat history').locator('pre')).toContainText(cfpb + ' · Regulation X');
  await expect(picker).toHaveValue('regulation', { timeout: 2000 });
  await page.getByRole('button', { name: 'New Chat' }).click();
  await expect(panel).toHaveCount(0);
  await expect(picker).toHaveValue('');
  expect(business).toEqual([]);
  expect(submissions).toHaveLength(1);
});

test('financial retries retain the submission and never make untrusted citations clickable', async ({ page }) => {
  await page.route(scopeUrl, route => route.fulfill({ json: financialScopes }));
  const attempts: string[] = [];
  const ref = { ...financeReply.data.citations[0], url: 'https://untrusted.example/' };
  await page.route('**/api/v1/process/structured', route => {
    attempts.push(route.request().postData()!);
    if (attempts.length === 1) return route.abort();
    return route.fulfill({ json: { ...financeReply, data: { ...financeReply.data, citations: [ref] } } });
  });
  await openChat(page, '/metrics');
  await sourcePicker(page).selectOption('regulation');
  await ask(page, 'Which records?', /No document result/);
  await page.getByRole('button', { name: 'Retry last message' }).click();
  await expect(page.getByText('Could not verify the financial citations.')).toBeVisible();
  expect(attempts).toHaveLength(2);
  expect(attempts[1] === attempts[0]).toBe(true);
  await expect(page.getByLabel('Chat history').getByRole('link')).toHaveCount(0);
});

test('long VA extracts open at the archive warning and keep the PDF page', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 740 });
  await page.route(scopeUrl, route => route.fulfill({ json: financialScopes }));
  const url = 'https://web.archive.org/web/20220707225024id_/https://www.benefits.va.gov/WARMS/docs/admin26/m26_03/Manual_26_3.pdf#page=19';
  const ref = { document_id: 'VA-26-3', title: 'Manual 26-3', anchor: '2.06', page: 19, edition: '2017-06-09',
    quote: 'A long historical extract. '.repeat(60), url };
  await page.route('**/api/v1/process/structured', route => route.fulfill({ json: {
    ...financeReply, data: { source: 'historical_manual', historical: true, retrieved: 5, citations: [ref] },
  } }));
  await openChat(page, '/metrics');
  const picker = sourcePicker(page);
  await picker.selectOption('historical_manual');
  await ask(page, 'How are centers selected?', /archived.*2017-06-09/);
  await expect(page.getByLabel('Chat history').locator('pre')).toContainText(va + ' · Manual 26-3 (archived)');
  const warning = page.getByText(/Historical reference only/);
  await expect(warning).toBeInViewport({ ratio: 0.95 });
  await expect(page.getByRole('link', { name: /Page 19/ })).toHaveAttribute('href', url);
  await page.getByRole('button', { name: 'Close chatbot' }).click();
  await page.getByRole('button', { name: 'Open chatbot' }).click();
  await expect(warning).toBeInViewport({ ratio: 0.95 });
  await page.getByRole('button', { name: 'New Chat' }).click();
  await expect(picker).toHaveValue('');
});

test('an unavailable financial source after reload cannot silently switch to the loan assistant', async ({ page }) => {
  let available = true;
  let submissions = 0;
  await page.route(scopeUrl, route => route.fulfill({ json: available ? financialScopes : [] }));
  await page.route('**/api/v1/process/structured', route => {
    submissions++;
    return route.fulfill({ json: financeReply });
  });
  await openChat(page, '/metrics');
  const picker = sourcePicker(page);
  await picker.selectOption('regulation');
  await ask(page, 'Which records?', /Regulation X/);
  available = false;
  await page.reload();
  await page.getByRole('button', { name: 'Open chatbot' }).click();
  await expect(picker).toHaveValue('regulation', { timeout: 2000 });
  await expect(page.getByText(/source is unavailable/i)).toBeVisible();
  const input = page.getByPlaceholder(/Type your message/);
  await input.fill('What else?');
  await input.press('Enter');
  await expect(page.getByRole('button', { name: 'Send message' })).toBeDisabled();
  await picker.selectOption('');
  await expect(input).toHaveValue('');
  expect(submissions).toBe(1);
});

test('financial replies must match the selected authority, section and edition', async ({ page }) => {
  await page.route(scopeUrl, route => route.fulfill({ json: financialScopes }));
  const data = financeReply.data;
  const ref = data.citations[0];
  const comment = { ...ref, anchor: '40-a-Interp-1', url: ref.url.replace('b-2', '40-a-Interp-1') };
  let response = data;
  await page.route('**/api/v1/process/structured', route => route.fulfill({ json: { ...financeReply, data: response } }));
  await openChat(page, '/metrics');
  await sourcePicker(page).selectOption('regulation');
  for (const invalid of [
    { ...data, source: 'official_interpretation', citations: [comment] },
    { ...data, historical: true },
    { ...data, citations: [comment] },
    { ...data, citations: [{ ...ref, document_id: 'CFPB-1024.31' }] },
    { ...data, citations: [ref, { ...ref, edition: '2021-01-01' }] },
  ]) {
    response = invalid;
    await ask(page, 'Which records?', /Could not verify the financial citations/);
    await expect(page.getByLabel('Chat history').getByRole('link')).toHaveCount(0);
  }
  await sourcePicker(page).selectOption('official_interpretation');
  response = { ...data, source: 'official_interpretation', citations: [comment] };
  await ask(page, 'What does the commentary say?', /Official interpretations/);
  await expect(page.getByRole('link', { name: /40-a-Interp-1/ })).toHaveAttribute('href', comment.url);
});
