const agencies = {
  CFPB: 'Consumer Financial Protection Bureau (CFPB)',
  VA: 'U.S. Department of Veterans Affairs (VA)',
} as const;

const documents = {
  regulation: { agency: 'CFPB', title: 'Regulation X' },
  official_interpretation: { agency: 'CFPB', title: 'Official interpretations' },
  historical_manual: { agency: 'VA', title: 'Manual 26-3 (archived)' },
} as const;

export type FinancialSource = keyof typeof documents;

export function financialAgency(source: FinancialSource) {
  return agencies[documents[source].agency];
}

export function financialLabel(source: FinancialSource, compact = false) {
  const { agency, title } = documents[source];
  return (compact ? agency : agencies[agency]) + ' · ' + title;
}

export function isFinancialSource(value: unknown): value is FinancialSource {
  return typeof value === 'string' && Object.prototype.hasOwnProperty.call(documents, value);
}

interface Extract {
  document_id: string;
  title: string;
  edition: string;
  anchor: string;
  page: number | null;
  quote: string;
  url: string;
}

export interface FinancialEvidence {
  source: FinancialSource;
  historical: boolean;
  retrieved: number;
  citations: Extract[];
}

export function financialHeading(evidence: FinancialEvidence) {
  return financialLabel(evidence.source) + ' · ' + evidence.citations[0].edition + ' edition';
}

// A chat can be restored from tab storage. Never turn arbitrary text or saved URLs into links.
const archive = 'https://web.archive.org/web/20220707225024id_/https://www.benefits.va.gov/WARMS/docs/admin26/m26_03/Manual_26_3.pdf';

export function readFinancial(value: unknown): FinancialEvidence | undefined {
  if (!value || typeof value !== 'object') return;
  const { source, historical, retrieved, citations } = value as Record<string, unknown>;
  if (!isFinancialSource(source) || historical !== (source === 'historical_manual') ||
      !Array.isArray(citations) || !citations.length ||
      typeof retrieved !== 'number' || !Number.isInteger(retrieved) ||
      retrieved < citations.length || retrieved > 5) return;
  const result: Extract[] = [];
  for (const row of citations) {
    if (!row || typeof row !== 'object') return;
    const { document_id, title, edition, anchor, page, quote, url } = row;
    if (typeof title !== 'string' || !title.trim() || typeof edition !== 'string' ||
        !/^\d{4}-\d{2}-\d{2}$/.test(edition) || typeof anchor !== 'string' ||
        !/^[a-zA-Z0-9.-]+$/.test(anchor) || typeof quote !== 'string' || !quote.trim() ||
        quote.length > 4096 || typeof url !== 'string') return;
    if (result.length && result[0].edition !== edition) return;
    if (historical) {
      if (document_id !== 'VA-26-3' || !Number.isSafeInteger(page) || page < 1 ||
          url !== archive + '#page=' + page) return;
    } else {
      const section = typeof document_id === 'string' && /^CFPB-1024\.(30|31|40)$/.exec(document_id);
      if (!section || page !== null || !/^[a-zA-Z0-9-]+$/.test(anchor) ||
          anchor.includes('-Interp-') !== (source === 'official_interpretation') ||
          (source === 'official_interpretation' && !anchor.startsWith(section[1] + '-')) ||
          url !== 'https://www.consumerfinance.gov/rules-policy/regulations/1024/' + section[1] + '/#' + anchor) return;
    }
    result.push({ document_id, title, edition, anchor, page, quote, url });
  }
  return { source, historical, retrieved, citations: result };
}
