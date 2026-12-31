import { isDay, MAX_FLAG_REPORTS, verifiedEdition, type Clause, type Edition, type PolicyResult } from './policy';
import sources from './policySources.json';

export const issues = {
  critical_missing: 'Confirm whether there is a critical exception.',
  critical_conflict: 'The critical status differs across entries.',
  count_missing: 'Supply the reported open count, including an explicit zero if there are no open items.',
  count_conflict: 'The reported open counts disagree.',
  status_conflict: 'The records disagree about the same flag.',
  closure_unverified: 'Confirm the closure date before the assessment.',
  count_mismatch: 'The count does not match the distinct open IDs. Check the list and total.',
};
type Row = { page: number; key: string; value: string; closed: string | null };
export type FlagReport = { file_reference: string; assessed: string; page_count: number; rows: Row[] };
type Assessment = {
  report: FlagReport;
  urgent: boolean; tier: 'High' | 'Standard' | 'Elevated' | null; problems: (keyof typeof issues)[];
  open_ids: string[]; closed_ids: string[]; disputed_ids: string[];
};
export type FlagResult = {
  extraction_id: string; validation_id: string; revision: number; hold_version: number;
  version: number; assessments: Assessment[]; edition: Edition; clauses: Clause[];
  referral: unknown;
  model_calls: number; transfer_cancelled: boolean; replayed: boolean;
};

function matches(actual: string[], expected: string[]) {
  return Array.isArray(actual) && actual.length === expected.length && expected.every((s, i) => actual[i] === s);
}

// A report can support a critical warning even when the tier policy is unavailable.
function reportDetails({ rows, page_count }: FlagReport) {
  if (!Array.isArray(rows) || rows.length < 1 || rows.length > 100) return false;
  const critical = new Set<string>(), counts = new Set<string>();
  const groups = new Map<string, Set<string>>();
  let page = 0;
  for (const row of rows) {
    if (!row || typeof row.key !== 'string' || typeof row.value !== 'string' ||
        row.key.trim() !== row.key || row.value.trim() !== row.value ||
        !Number.isInteger(row.page) || row.page < 1 || row.page > 20 || row.page < page || row.page > page + 1 ||
        (row.closed !== null && (row.value !== 'Closed' || !isDay(row.closed)))) return false;
    page = row.page;
    if (row.key === 'Critical') {
      if (!['Yes', 'No', 'Unknown'].includes(row.value)) return false;
      critical.add(row.value);
    } else if (row.key === 'Open count') {
      if (!/^(0|[1-9][0-9]?|100|Unknown)$/.test(row.value)) return false;
      counts.add(row.value);
    } else {
      if (row.key === 'CRITICAL' || !/^[A-Z0-9][A-Z0-9_-]{0,31}$/.test(row.key) ||
          !['Open', 'Closed'].includes(row.value)) return false;
      const statuses = groups.get(row.key) ?? new Set<string>();
      statuses.add(row.value === 'Open' ? 'Open' : row.closed ?? '');
      groups.set(row.key, statuses);
    }
  }
  if (page !== page_count) return false;
  return { critical, counts, groups };
}

export function validUnassessedReport(report: FlagReport | null, policy: PolicyResult, file: string) {
  const checklist = policy.checklist;
  if (!report || !checklist || report.file_reference !== file || !isDay(report.assessed) ||
      report.assessed < checklist.application_date || report.assessed > checklist.as_of) return false;
  const details = reportDetails(report);
  return !!details && details.critical.has('Yes') === policy.flag_urgent;
}

// Derive the treatment independently from the cited rows before displaying a tier or urgency.
function consistent(a: Assessment) {
  const details = reportDetails(a.report);
  if (!details) return false;
  const { critical, counts, groups } = details;
  const { assessed } = a.report;
  const problems = new Set<keyof typeof issues>();
  const urgent = critical.has('Yes');
  if (!critical.size || critical.has('Unknown')) problems.add('critical_missing');
  if (urgent && critical.has('No')) problems.add('critical_conflict');
  if (!counts.size || counts.has('Unknown')) problems.add('count_missing');
  counts.delete('Unknown');
  if (counts.size > 1) problems.add('count_conflict');
  const opened: string[] = [], closed: string[] = [], disputed: string[] = [];
  for (const id of [...groups.keys()].sort()) {
    const statuses = groups.get(id)!;
    const [value] = statuses;
    if (statuses.size > 1) {
      disputed.push(id);
      problems.add('status_conflict');
    } else if (value === 'Open') opened.push(id);
    else if (value && value < assessed) closed.push(id);
    else {
      disputed.push(id);
      problems.add('closure_unverified');
    }
  }
  if (!disputed.length && counts.size === 1 && !problems.has('count_missing') &&
      !counts.has(String(opened.length))) problems.add('count_mismatch');
  const tier = problems.size ? null : urgent || opened.length >= 2 ? 'High' : opened.length ? 'Elevated' : 'Standard';
  return a.urgent === urgent && a.tier === tier && matches(a.problems, [...problems]) &&
    matches(a.open_ids, opened) && matches(a.closed_ids, closed) && matches(a.disputed_ids, disputed);
}

export function readFlags(value: unknown, policy: PolicyResult, file: string, recovering: boolean) {
  const data = value as FlagResult;
  if (!data || !policy.checklist || data.extraction_id !== policy.extraction_id ||
      data.validation_id !== policy.validation_id || data.revision !== policy.revision ||
      data.hold_version !== policy.hold_version || !Array.isArray(data.assessments) ||
      data.version !== data.assessments.length || data.version < 1 || data.version > MAX_FLAG_REPORTS ||
      typeof data.replayed !== 'boolean' || typeof data.transfer_cancelled !== 'boolean' ||
      data.model_calls !== 0 || (data.replayed && data.transfer_cancelled) ||
      (recovering ? !data.replayed || data.version < policy.flag_version : data.version !== policy.flag_version + 1) ||
      !Array.isArray(data.clauses) || data.clauses.length !== 4) return;
  // Replacements append to this intake's history. A previously confirmed alert
  // must still agree with that report even when a newer report resolves it.
  if (policy.flag_version && data.assessments[policy.flag_version - 1]?.urgent !== policy.flag_urgent) return;
  let earliest = policy.checklist.application_date;
  const sections = ['1', '2', '5', '6'] as const;
  for (const assessment of data.assessments) {
    const day = assessment?.report?.assessed;
    const ref = verifiedEdition(data.edition, 'RISK-008', day);
    if (!ref || ref.version !== '1.0' || day < earliest || assessment.report.file_reference !== file ||
        !consistent(assessment)) return;
    if (!sections.every((section, i) => {
      const c = data.clauses[i];
      return c?.document_id === ref.document_id && c.version === ref.version && c.section === section &&
        c.heading === ref.sections[section] && c.page === ref.section_pages[section] &&
        c.quote === sources['RISK-008@1.0'][section];
    })) return;
    earliest = day;
  }
  return data;
}
