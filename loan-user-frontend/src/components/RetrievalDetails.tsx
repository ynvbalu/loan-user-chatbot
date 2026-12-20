import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import ManageSearchIcon from '@mui/icons-material/ManageSearch';
import { financialLabels } from '../services/financial';
import { strategyLabels, type Retrieval } from '../services/retrieval';
import './RetrievalDetails.css';

function elapsed(ms: number) {
  if (ms > 0 && ms < 1) return '<1 ms';
  return ms < 1000 ? Math.round(ms) + ' ms' : (ms / 1000).toFixed(2) + ' s';
}

export default function RetrievalDetails({ details }: { details: Retrieval }) {
  const { strategy, scope, passages } = details;
  const cited = passages.filter(row => row.cited).length;
  const sent = passages.filter(row => row.sent).length;
  return (
    <details className="retrieval" onToggle={event => {
      if (event.currentTarget.open) event.currentTarget.scrollIntoView({ block: 'start' });
    }}>
      <summary>
        <ManageSearchIcon fontSize="small" />
        <span>View retrieval details</span>
        <ExpandMoreIcon className="retrieval-chevron" fontSize="small" />
      </summary>
      <section aria-label="Retrieval details">
        <div className="retrieval-overview">
          <strong>{strategyLabels[strategy]}</strong>
          <div>{scope === 'policy' ? 'Training policies' : financialLabels[scope]} · {details.as_of}</div>
          <dl>
            {[[details.candidates, 'Candidates'], [passages.length, 'Selected'],
              [sent, 'Sent'], [cited, 'Cited']].map(([value, label]) => (
              <div key={label}><dt>{label}</dt><dd>{value}</dd></div>
            ))}
          </dl>
          <div className="retrieval-times">
            <span>Retrieval <b>{elapsed(details.retrieval_ms)}</b></span>
            <span>Server total <b>{elapsed(details.total_ms)}</b></span>
          </div>
        </div>
        <div className="retrieval-method">
          <div>{details.embedding_model ? details.embedding_model + ' · ' + details.vector_store
            : 'Local BM25 · No embedding or vector search'}</div>
          <div>Corpus revision <code title={details.revision}>{details.revision.slice(0, 12)}</code></div>
        </div>
        {strategy === 'hybrid_reranked' && passages.length > 0 &&
          <div className="retrieval-order">Combined rank → Final rank after MiniLM</div>}
        {!passages.length && <div className="retrieval-order">No passages matched.</div>}
        <ol aria-label="Selected passages">
          {passages.map(row => (
            <li key={row.rank}>
              <div className="retrieval-row">
                <span className="retrieval-rank" aria-label={row.previous_rank === null
                  ? 'Rank ' + row.rank : 'Rank ' + row.previous_rank + ' to ' + row.rank}>
                  {row.previous_rank !== null && <span>{row.previous_rank} → </span>}{row.rank}
                </span>
                <strong>{row.document_id}</strong>
                <span className={row.cited ? 'retrieval-cited' : 'retrieval-unused'}>
                  {row.cited ? 'Cited' : 'Not cited'}
                </span>
              </div>
              <div className="retrieval-location">
                {scope === 'policy' ? 'v' + row.version + ' · Section ' : row.version + ' · § '}
                {row.section}{row.page !== null && ' · Page ' + row.page}
                {' · '}{row.sent ? 'Sent to model' : 'Not sent to model'}
              </div>
              <p>{row.excerpt}</p>
            </li>
          ))}
        </ol>
      </section>
    </details>
  );
}
