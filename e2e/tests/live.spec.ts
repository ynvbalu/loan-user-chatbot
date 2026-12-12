import { test } from '@playwright/test';
import { ask, openChat } from './chat';

test('live provider answers read-only questions about seeded data', async ({ page }) => {
  test.setTimeout(90_000);
  await openChat(page);
  await ask(page, 'How many users are there?', /\b(4|four)\b/i);
  await ask(page, 'Is Alex out of office?', /out of (the )?office|\bOOO\b/i);
  await ask(page, 'How many loans does he have?', /\b(2|two)\b/i);
});
