"""Build a self-contained report from the locked input set and the single live sample. No provider calls."""
from pathlib import Path

# Keep this historical script inert in the tracked archive.
if __name__ != "__main__":
    raise ImportError("Archived benchmark scripts cannot be imported.")
if not __debug__ or Path(__file__).resolve().parent.parts[-2:] != ("var", "policy-benchmark-20261215"):
    raise SystemExit("Archived benchmark. See the archive README before use.")

from collections import Counter
from statistics import mean,median
from hashlib import sha256
import csv,sys,json,html,re
D=Path(__file__).resolve().parent
raw=(D/'cases.json').read_bytes()
assert sha256(raw).hexdigest()=='6193f0a6ecdba1a338d03847408f0ff3129179ea5474264c44924788838e2b22'
cases=json.loads(raw)
rows=[json.loads(s) for s in (D/'live.jsonl').read_bytes().splitlines()]
controls=json.loads((D/'controls.json').read_bytes())
assert len(controls)==6 and all(c['status']=='NEEDS_INPUT' and not c['cites'] and not c.get('blocked') for c in controls)
assert [r['stub'] for r in controls]==[0,0,0,0,0,1]
assert all(not r.get('searched') for r in controls[:4]) and controls[4]['reason']=='missing_policy'
names={'semantic':'Semantic','keyword':'Keyword','hybrid':'Hybrid','hybrid_reranked':'Hybrid + reranking'}
modes=list(names)
abbreviations=dict(zip(modes,'SKHR'))
grades=['AAAA','ACCC','APAP','OAAO','ACCC','CACC','AAAA','ACCM','AAAA','AAAA','ACAC','CCCC','AAAA','ACMC','CCCC']
categories={'C':'Complete','P':'Partial','A':'Withheld','M':'Misleading','O':'Off topic'}
notes=[
'Only reranking found the operations lead row. Even with the row at rank 4, the model returned no claims.',
'The limit appeared in all four rankings. Semantic search lost the answer on a quotation check.',
'Two replies gave the correct ceiling but used the 24 + 6 example. Neither decided whether 26 + 4 fits. All four searches missed the inclusive boundary rule.',
'Two replies discussed the 18-loan example. Neither evaluated 19 + 3 or gave the required escalation. All four missed the corrective action.',
'Three replies identified the source availability condition. The semantic reply failed the quotation check.',
'Other passages covered the same facts. Three answers were complete even though no strategy retrieved both predefined passages. The scoring labels stayed fixed.',
'All four found the next-message rule. Three produced no claims. The fourth failed numeric validation.',
'The five-minute rule was clear in three answers. Reranking added a clock time without the example’s start time, making a relative deadline look absolute.',
'Every strategy found the authority table at rank 1. The numeric check rejected each proposed answer. It does not identify which number caused rejection.',
'All four found the risk tier but missed the authority policy. The application withheld all four answers before calling the chat model.',
'Keyword and reranked search correctly classified a repeated flag as elevated. All four retrieved the labeled example.',
'All four answers correctly counted the day. One secondary citation came from a full-day hold example.',
'All four found the checklist at rank 1. Proposed replies contained reference-like text that the application reserves for its own citations.',
'Keyword and reranking found both required passages. Hybrid supplied a date from one example as the general review target.',
'All four identified the coordinator and the synthetic replacement. The same required passage was first in every ranking.'
]
weak={(8,'R',2):'The time only applies to a particular example. The reply omitted its start time.',
      (12,'K',2):'This example concerns a full-day hold. It does not establish the half-day rule on its own.',
      (14,'H',2):'December 7 belongs to a specific sample intake. It is not a general turnaround time.',
      (14,'R',3):'The quoted date does not establish the general counting rule. The SLA table and its introduction do.'}
reasons={'empty_claims':'No claims returned','unsupported_number':'Number missing from support','quote_mismatch':'Quotation mismatch','inline_reference':'Reserved reference text','missing_policy':'Required policy missing'}
explain={'empty_claims':'The model supplied no claims for the application to verify.','unsupported_number':'A proposed statement contained a number absent from the cited support.','quote_mismatch':'The proposed quotation did not match the source.','inline_reference':'The proposed text included a reference pattern reserved for the application.','missing_policy':'A named policy was missing from the evidence. The application skipped generation.'}
assert len(rows)==60 and len({(r['i'],r['mode']) for r in rows})==60
assert len(cases)==len(grades)==len(notes)==15
assert all(r['http']==200 and r['tool']=='search_loan_policies' and not r['pending'] and not r['stub'] and 'failure' not in r and 'blocked' not in r for r in rows)
assert all(r['embedding']==r['vector']==int(r['mode']!='keyword') and r['eligible']==157 and len(r['top'])==5 for r in rows)
assert all(r['chat']==r['metadata']['model_calls'] and r['metadata']['cost_status'] in ('estimated','no_calls') and r['metadata']['usage_status'] in ('complete','no_calls') for r in rows)
assert all(r['ranks']==r['sent_ranks'] and r['passages_sent']==5 for r in rows if r['chat'])
assert all(c['valid'] for r in rows for c in r['cites'])
for r in rows:
    i,m=r['i'],r['mode']
    r['grade']=grades[i-1][modes.index(m)]
    r['why']=r.get('failure_detail',r.get('reason',''))
    assert (r['grade']=='A')==(r['status']=='NEEDS_INPUT')==(r['why'] in reasons)
    assert (r['status']=='SUCCESS')==bool(r.get('answer'))==bool(r['cites'])
    assert r['required']==len(cases[i-1][-1])
    for c in r['cites']:
        c['note']=weak.get((i,abbreviations[m],c['ref']))
assert sum(bool(c['note']) for r in rows for c in r['cites'])==len(weak)
assert sum(r['chat'] for r in rows)==56
stats={}
for m in modes:
    group=sorted([r for r in rows if r['mode']==m],key=lambda r:r['i'])
    assert len(group)==15
    elapsed=[r['metadata']['latency_ms'] for r in group]
    cites=[c for r in group for c in r['cites']]
    stats[m]=dict(grade=Counter(r['grade'] for r in group),recall=mean(r['recall_at_5'] for r in group),
       hits=sum(r['found'] for r in group),full=sum(r['recall_at_5']==1 for r in group),
       withheld_full=sum(r['recall_at_5']==1 and r['grade']=='A' for r in group),
       returned=sum(bool(r['cites']) for r in group),supported=sum(not c['note'] for c in cites),n=len(cites),
       median=median(elapsed),p95=max(elapsed),retrieval=median(r['search_ms'] for r in group),
       rerank=median(r.get('rerank_ms',0) for r in group),generation=median(r['metadata']['model_latency_ms'] for r in group if r['chat']),
       tokens=sum(r['metadata']['total_tokens'] for r in group),embed=sum(r.get('embed_tokens',0) for r in group),
       cost=sum(r['metadata']['estimated_cost_usd'] for r in group))
print('Mode | complete/partial/off-topic/misleading/withheld | recall | support | med ms | p95 ms | search ms | generation ms | rerank ms | token cost')
for m,x in stats.items():
    print(m, [x['grade'][g] for g in 'CPOMA'],round(x['recall']*100,1),x['supported'],x['n'],*[round(x[k]) for k in ('median','p95','retrieval','generation','rerank')],x['tokens'],x['embed'],round(x['cost'],8))
assert sum(a['grade']['C'] for a in stats.values())==23
assert sum(a['withheld_full'] for a in stats.values())==18
with (D/'results.csv').open('w',encoding='utf-8-sig',newline='') as f:
    out=csv.writer(f)
    out.writerow(['case','category','question','expected_answer','strategy','grade','reason','label_ranks','recall_at_5','citations','supported','search_ms','reranking_ms','model_ms','server_ms','chat_tokens','embedding_tokens','chat_estimate_usd'])
    for r in sorted(rows,key=lambda x:(x['i'],modes.index(x['mode']))):
        a=r['metadata']
        out.writerow([r['i'],*cases[r['i']-1][:3],r['mode'],categories[r['grade']],r['why'],'|'.join(str(x or 'miss') for x in r['ranks']),round(r['recall_at_5'],3),len(r['cites']),sum(not c['note'] for c in r['cites']),r['search_ms'],r.get('rerank_ms',''),a['model_latency_ms'],a['latency_ms'],a['total_tokens'],r.get('embed_tokens',0),round(a['estimated_cost_usd'],8)])
esc=html.escape
def pct(s): return f'{s:.1%}'
def seconds(ms): return f'{ms/1000:.2f} s'
parts=[(D/'layout.html').read_text(encoding='utf8')]
add=parts.append
for m,x in stats.items():
    best='best' if m==modes[-1] else ''
    fast='best' if m=='keyword' else ''
    add(f"""<tr><th scope="row">{names[m]}</th><td><div class="meter {best}"><div class="track"><span style="width:{pct(x['recall'])}"></span></div><b>{pct(x['recall'])}</b></div></td>
    <td>{x['returned']}/15</td><td><b>{x['grade']['C']}/15</b></td><td>{x['supported']}/{x['n']}</td><td class="{fast}">{seconds(x['median'])}</td><td>{seconds(x['p95'])}</td></tr>""")
add("""</tbody></table></div>
<div class="three"><article><b>23 of 60 complete</b>29 requests produced an answer. Two were partial, two answered a different scenario and two included a misleading detail.</article>
<article><b>18 missed opportunities</b>Search found every labeled passage on 39 requests. The chatbot still withheld 18 of those answers.</article>
<article><b>61 of 65 supported</b>All 65 quotes traced to the retrieved source. Four citations needed more context to support the claim as written.</article></div>
<div class="jump"><a href="#examples">Compare replies</a><a href="#reasons">Why answers were withheld</a><a href="#usage">Time and cost</a><a href="#scope">Controls and scoring</a><a download href="results.csv">Download CSV</a></div>
</section>
<section id="examples"><div class="line"><h2>Inspect the chatbot replies</h2><span id="count" class="stat" aria-live="polite">15 questions</span></div>
<p class="small">Open a question to see the expected answer, actual replies, citations and top five results. Each cell shows the grade and how many labeled passages search found.</p>
<div class="tools"><input id="find" aria-label="Search questions or policies" placeholder="Find a question or policy ID" type="search">
<select id="filter" aria-label="Filter results"><option value="all">All outcomes</option>
<option value="withheld">All four withheld</option><option value="missed">All labels found, answer withheld</option>
<option value="risk">Misleading or off topic</option><option value="support">Citation concerns</option>
<option value="clean">All four complete</option></select><button id="toggle">Expand visible</button></div>
<div class="cols grid"><span>Question</span><span>Semantic</span><span>Keyword</span><span>Hybrid</span><span>Hybrid + reranking</span></div>""")
def locator(t):
    return esc(t['document_id'])+' · §'+esc(t['section'])+(f" · p. {t['page']}" if t['page'] else '')
for i,(kind,q,expected,labels) in enumerate(cases,1):
    group=sorted([r for r in rows if r['i']==i],key=lambda r:modes.index(r['mode']))
    filters=['all']
    if all(r['grade']=='A' for r in group): filters.append('withheld')
    if all(r['grade']=='C' for r in group): filters.append('clean')
    if any(r['grade'] in 'MO' for r in group): filters.append('risk')
    if any(r['grade']=='A' and r['recall_at_5']==1 for r in group): filters.append('missed')
    if any(c['note'] for r in group for c in r['cites']): filters.append('support')
    keywords=' '.join([kind,q,expected,*[e[0] for e in labels]]).lower()
    add(f"""<details class="case" id="q{i}" data-filter="{' '.join(filters)}" data-find="{esc(keywords)}">
    <summary class="grid"><span class="q"><b>{i:02} &nbsp; {esc(kind)}</b>{esc(q)}</span>""")
    for r in group:
        g=r['grade']
        add(f"""<span class="tag {g}"><i>{names[r['mode']]}</i>{categories[g]}<em>{r['found']}/{r['required']} found</em></span>""")
    add(f"""</summary><div class="inside"><div class="expect"><strong>Expected answer</strong><p>{esc(expected)}</p>
    <small>Required evidence &nbsp; {" &nbsp; + &nbsp; ".join(esc(doc)+' §'+esc(sec) for doc,sec,_ in labels)}</small></div>
    <div>{esc(notes[i-1])}</div><div class="compare">""")
    for r in group:
        x=r['metadata']
        g=r['grade']
        add(f"""<article class="response"><div class="line"><h4>{names[r['mode']]}</h4><span class="tag {g}">{categories[g]}</span></div>""")
        if r.get('answer'): add('<p>'+esc(r['answer'])+'</p>')
        else: add('<p><b>'+esc(reasons[r['why']])+'</b><br>'+esc(explain[r['why']])+'</p>')
        if any(c['note'] for c in r['cites']): add('<p class="warn">One citation needs more context. See the source review below.</p>')
        add(f"""<small>{seconds(x['latency_ms'])} total · {seconds(r['search_ms'])} search · {x['total_tokens']:,} chat tokens · {r.get('embed_tokens',0)} embedding tokens</small>""")
        if r['cites']:
            add(f"""<details><summary>Source review ({len(r['cites'])})</summary>""")
            for c in r['cites']:
                t=r['top'][c['rank']-1]
                add(f"""<div class="source"><b>[{c['ref']}] {locator(t)}</b> · {esc(t['heading'])}<blockquote>{esc(c['quote'])}</blockquote>""")
                if c.get('note'): add('<p class="warn">'+esc(c['note'])+'</p>')
                add('</div>')
            add('</details>')
        add(f"""<details><summary>Search results · {r['found']}/{r['required']} labels found</summary>""")
        desc=[]
        if 'dense' in r: desc.append(f"{r['dense']} vector candidates")
        if 'bm25' in r: desc.append(f"{r['bm25']} keyword candidates")
        if 'fuse' in r: desc.append(f"{r['fuse']} fused")
        if 'rerank' in r: desc.append(f"{r['rerank']} reranked")
        desc.append(f"{r['passages_sent']} sent to Mistral")
        add('<p class="small">'+' · '.join(desc)+'</p><ol>')
        for t in r['top']:
            match=' <b class="best">✓ label</b>' if t['rank'] in r['ranks'] else ''
            add(f"<li>{locator(t)} · {esc(t['heading'])}{match}</li>")
        add('</ol><b>Required passages</b><ul>')
        for (doc,sec,anchor),rank in zip(labels,r['ranks']):
            label=f'Rank {rank}' if rank else 'Missed'
            add(f'<li>{label} · {esc(doc)} §{esc(sec)}<br>“{esc(anchor)}”</li>')
        add('</ul></details></article>')
    add('</div></div></details>')
add("""</section>
<section class="box" id="reasons"><h2>Why 31 answers were withheld</h2>
<p class="small">Every question in the live set was answerable from the full library. The chatbot correctly blocked unverified output even when the question itself had an answer.</p>
<div class="scroll"><table aria-label="Withheld answers"><thead><tr><th>Reason recorded by the API</th><th>Semantic</th><th>Keyword</th><th>Hybrid</th><th>Hybrid + reranking</th><th>Total</th><th>All labels found</th></tr></thead><tbody>""")
for reason,title in reasons.items():
    group=[r for r in rows if r['why']==reason]
    add(f'<tr><th scope="row">{esc(title)}</th>'+''.join(f'<td>{sum(r["mode"]==m for r in group)}</td>' for m in modes)+f'<td><b>{len(group)}</b></td><td>{sum(r["recall_at_5"]==1 for r in group)}</td></tr>')
add("""</tbody></table></div>
<h3>What to investigate next</h3><p>Start with questions 7, 9 and 13. All four strategies found every labeled passage, yet none returned an answer. Reuse those passages to test claim generation, numeric support and reference formatting. Keep the citation safeguards in place. For question 10, investigate coverage across both required policies.</p></section>
<section class="box" id="usage"><h2>Time, usage and estimated cost</h2>
<p class="small">Search includes local loading, scoring, and any embedding and vector requests. Reranking is included in search. Model time covers only requests that reached chat generation.</p>
<div class="scroll"><table aria-label="Timing and usage"><thead><tr><th>Strategy</th><th>Search median</th><th>Rerank median</th><th>Chat median</th><th>Chat tokens</th><th>Embedding tokens</th><th>Chat estimate</th></tr></thead><tbody>""")
for m,x in stats.items():
    add(f"""<tr><th scope="row">{names[m]}</th><td>{seconds(x['retrieval'])}</td><td>{seconds(x['rerank']) if x['rerank'] else '—'}</td><td>{seconds(x['generation'])}</td><td>{x['tokens']:,}</td><td>{x['embed']:,}</td><td>${x['cost']:.6f}</td></tr>""")
add("""</tbody></table></div>
<p><strong>56 Mistral chat calls · 45 embeddings · 45 read-only Qdrant searches</strong></p>
<p class="small">75,122 chat tokens and 1,134 embedding tokens. The application estimated $0.00978 for chat generation only. Embeddings, database use and local CPU time are excluded. The full cost is unknown. Each strategy used 14 chat calls. Keyword retrieval ran locally.</p></section>
<section class="box methods" id="scope"><h2>Scope and checks</h2>
<h3>Separate offline controls</h3>
<ul><li><b>Ambiguity · 4/4.</b> “Which rules apply now?” requested clarification before retrieval in all four modes.</li>
<li><b>Missing policy · passed.</b> Local keyword search withheld a response to a request for LOAN-POL-999 before generation.</li>
<li><b>Undocumented interest rate · simulated.</b> When a stub returned no claims for a 30-year rate, the API withheld the answer. Live model refusal remains untested.</li>
<li><b>Two automated checks passed.</b> Simulated tests verified historical edition filtering and a user-count lookup that bypassed document search.</li></ul>
<h3>How to read the scores</h3>
<p><b>Retrieval.</b> Twenty passage labels were fixed before the run. For each question we counted how many expected passages appeared in the first five results, matching document, edition, section, page and text. We averaged those fractions over 15 questions. Equivalent material elsewhere can answer a question without earning a label, as in question 6.</p>
<p><b>Answer quality.</b> A manual review compared each returned answer with the requested facts. Complete means the reply answered every part without a material error. Partial gives some requested information. Off topic substitutes another scenario. Misleading includes an incorrect generalization. Withheld means no verified answer reached the caller. The excerpts above omit the standard policy banner and footer.</p>
<p><b>Citations.</b> Each reference was checked against the retrieved passage, including document, edition, section, page and normalized quote. The support review separately checked whether the cited evidence justified the claim in context. A correct answer can have a weak citation. This single review found 61/65 supported pairs (93.8%), below the 95% goal.</p>
<p><b>Method.</b> Each question ran once per strategy in rotated order through the structured FastAPI endpoint in process. All 60 used the policy tool. Each search used the same 157 eligible public training passages dated 13 December 2026. All 300 top-five entries were in scope. Dynamic routing and rewriting were off. Answers used mistral-small-latest with prompt v2. Hybrid combined BM25 and vector rankings. Reranking used local MiniLM.</p>
<p><b>Limits.</b> Timings measure the server and include first use. With 15 observations, nearest-rank p95 is the slowest request. The browser and network to the app are excluded. No retries, Spring requests, pending transfers or database writes. This small current-edition sample cannot establish general routing accuracy or historical performance. Keep the default unchanged pending further evaluation.</p></section>
<footer class="line"><span>W2.10.5 &nbsp; / &nbsp; Preliminary evidence for W2.10.6 &nbsp; · &nbsp; Synthetic training data</span><a href="#top">Back to scores ↑</a></footer></main>
<script>
const cards=Array.from(document.querySelectorAll('.case')),find=document.getElementById('find'),filter=document.getElementById('filter'),toggle=document.getElementById('toggle');
function visible(){return cards.filter(c=>!c.hidden)}
function refresh(){const v=visible();toggle.disabled=!v.length;toggle.textContent=v.length&&v.every(c=>c.open)?'Collapse visible':'Expand visible';document.getElementById('count').textContent=v.length+' of '+cards.length+' questions'}
function apply(){for(const c of cards)c.hidden=!(c.dataset.filter.split(' ').includes(filter.value)&&c.dataset.find.includes(find.value.trim().toLowerCase()));refresh()}
toggle.addEventListener('click',()=>{const v=visible(),open=!v.every(c=>c.open);for(const c of v)c.open=open;refresh()});
for(const card of cards)card.addEventListener('toggle',refresh);
filter.addEventListener('change',apply);find.addEventListener('input',apply);apply();
</script></body></html>""")
(D/'report.html').write_text(''.join(parts),encoding='utf8')
print((D/'report.html').as_uri())
