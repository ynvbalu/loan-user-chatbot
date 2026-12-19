import { defineConfig } from '@playwright/test';

const live = process.env.E2E_LIVE === '1';
const provider = process.env.E2E_PROVIDER || 'mistral';
if (!['openai', 'mistral'].includes(provider)) throw new Error('Invalid E2E_PROVIDER');
if (live && !process.env[provider.toUpperCase() + '_API_KEY']) {
  throw new Error('Live smoke test requires the selected provider key in the environment.');
}

const host = 'http://127.0.0.1';
const baseURL = host + ':13001';
const backend = host + ':18080';
const chatbot = host + ':18000';
const mac = process.platform === 'darwin';
const python = mac
  ? '../loan-user-agentic-python-service/.venv/bin/python'
  : '..\\loan-user-agentic-python-service\\.venv\\Scripts\\python.exe';

function service(name: string, url: string) {
  return {
    command: python + ' -B serve.py ' + name,
    url,
    reuseExistingServer: false,
    timeout: 180_000,
    env: {
      E2E_PROVIDER: provider, E2E_UI: baseURL, E2E_BACKEND: backend, E2E_CHAT: chatbot,
      OPENAI_API_KEY: live && name === 'chat' && provider === 'openai' ? process.env.OPENAI_API_KEY! : '',
      MISTRAL_API_KEY: live && name === 'chat' && provider === 'mistral' ? process.env.MISTRAL_API_KEY! : '',
    },
  };
}

export default defineConfig({
  testDir: './tests',
  testMatch: live ? 'live.spec.ts' : 'chatbot.spec.ts',
  workers: 1,
  retries: 0,
  timeout: 45_000,
  expect: { timeout: 10_000 },
  reporter: [['list'], ['html', { open: 'never' }]],
  use: {
    baseURL,
    channel: process.env.E2E_BROWSER || (mac ? 'chrome' : 'msedge'),
    trace: live ? 'off' : 'retain-on-failure',
    screenshot: live ? 'off' : 'only-on-failure',
  },
  webServer: [
    service('backend', backend + '/api/users/count'),
    service('chat', chatbot + '/health'),
    service('ui', baseURL),
  ],
});

export { backend, chatbot };
