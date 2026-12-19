export const financialLabels = {
  regulation: 'CFPB · Regulation X',
  official_interpretation: 'CFPB · Official interpretations',
  historical_manual: 'VA · Manual 26-3 (archived)',
} as const;

export type FinancialSource = keyof typeof financialLabels;

export function isFinancialSource(value: unknown): value is FinancialSource {
  return typeof value === 'string' && Object.prototype.hasOwnProperty.call(financialLabels, value);
}

interface Extract {
  title: string;
  edition: string;
  anchor: string;
  page: number | null;
  quote: string;
  url: string;
}

export interface FinancialEvidence {
  source: FinancialSource;
  retrieved: number;
  citations: Extract[];
}

// A chat can be restored from tab storage. Never turn arbitrary text or saved URLs into links.
const archive = 'https://web.archive.org/web/20220707225024id_/https://www.benefits.va.gov/WARMS/docs/admin26/m26_03/Manual_26_3.pdf';

export function readFinancial(value: unknown): FinancialEvidence | undefined {
  if (!value || typeof value !== 'object') return;
  const { source, retrieved, citations } = value as Record<string, unknown>;
  if (!isFinancialSource(source) || !Array.isArray(citations) || !citations.length ||
      typeof retrieved !== 'number' || !Number.isInteger(retrieved) ||
      retrieved < citations.length || retrieved > 5) return;
  const result: Extract[] = [];
  for (const row of citations) {
    if (!row || typeof row !== 'object') return;
    const { title, edition, anchor, page, quote, url } = row;
    if (typeof title !== 'string' || !title.trim() || typeof edition !== 'string' ||
        !/^\d{4}-\d{2}-\d{2}$/.test(edition) || typeof anchor !== 'string' ||
        !/^[a-zA-Z0-9.-]+$/.test(anchor) || typeof quote !== 'string' || !quote.trim() ||
        quote.length > 4096 || typeof url !== 'string') return;
    if (source === 'historical_manual') {
      if (!Number.isSafeInteger(page) || page < 1 || url !== archive + '#page=' + page) return;
    } else if (page !== null || !/^https:\/\/www\.consumerfinance\.gov\/rules-policy\/regulations\/1024\/(30|31|40)\/#[a-zA-Z0-9-]+$/.test(url)
        || !url.endsWith('#' + anchor)) return;
    result.push({ title, edition, anchor, page, quote, url });
  }
  return { source, retrieved, citations: result };
}
