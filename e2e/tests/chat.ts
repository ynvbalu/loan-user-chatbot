import { expect, type Page } from '@playwright/test';

export async function openChat(page: Page, path = '/') {
  await page.goto(path);
  await page.getByRole('button', { name: 'Open chatbot' }).click();
  await expect(page.getByPlaceholder(/Type your message/)).toBeVisible();
}

export async function ask(page: Page, question: string, expected: RegExp) {
  const answers = page.getByLabel('Chat history').locator('pre');
  const before = await answers.count();
  await page.getByPlaceholder(/Type your message/).fill(question);
  await page.getByRole('button', { name: 'Send message' }).click();
  await expect(answers).toHaveCount(before + 1, { timeout: 30_000 });
  await expect(answers.last()).toHaveText(expected);
}
