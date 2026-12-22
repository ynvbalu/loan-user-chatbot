export type Limits = { max_bytes: number; max_pages: number };

// A remote chat deployment must not inherit the local PDF picker.
export function localApplicationEndpoint(base: string, origin: string): string | undefined {
  try {
    const url = new URL(base, origin);
    if (!['http:', 'https:'].includes(url.protocol) ||
        !['localhost', '127.0.0.1', '[::1]'].includes(url.hostname) ||
        url.username || url.password || url.search || url.hash) return;
    url.pathname = url.pathname.replace(/\/$/, '') + '/review/application';
    return url.href;
  } catch {
    return;
  }
}

export function readLimits(value: unknown): Limits | undefined {
  if (!value || typeof value !== 'object') return;
  const { max_bytes, max_pages } = value as Limits;
  if (Number.isSafeInteger(max_bytes) && max_bytes > 0 && max_bytes <= 5 * 1024 * 1024 &&
      Number.isSafeInteger(max_pages) && max_pages > 0 && max_pages <= 20) {
    return { max_bytes, max_pages };
  }
}

type Check = {
  outcome: 'valid' | 'invalid_pdf' | 'encrypted' | 'too_many_pages' | 'no_text';
  pages: number | null;
  unreadable_pages: number[];
};

export function readApplication(value: unknown, requestId: string, size: number, limits: Limits, recovery: boolean) {
  if (!value || typeof value !== 'object') return;
  const result = value as Record<string, unknown>;
  if (result.request_id !== requestId || result.byte_count !== size || result.replayed !== recovery ||
      typeof result.transfer_cancelled !== 'boolean' || !result.check || typeof result.check !== 'object') return;
  const { outcome, pages, unreadable_pages } = result.check as Check;
  if (!Array.isArray(unreadable_pages)) return;
  if (outcome === 'valid' || outcome === 'no_text') {
    if (pages === null || !Number.isInteger(pages) || pages < 1 || pages > limits.max_pages ||
        (outcome === 'no_text') !== (unreadable_pages.length > 0) ||
        unreadable_pages.some((p, i) => !Number.isInteger(p) || p < 1 || p > pages ||
          (i > 0 && p <= unreadable_pages[i - 1]))) return;
  } else if (!['invalid_pdf', 'encrypted', 'too_many_pages'].includes(outcome) ||
             pages !== null || unreadable_pages.length) return;
  return { requestId, outcome, pages, unreadable_pages, cancelled: result.transfer_cancelled };
}
