"""Sequential, single-sample comparison. Never rerun paid rows."""
from pathlib import Path

# Keep this historical script inert in the tracked archive.
if __name__ != "__main__":
    raise ImportError("Archived benchmark scripts cannot be imported.")
if not __debug__ or Path(__file__).resolve().parent.parts[-2:] != ("var", "policy-benchmark-20261215"):
    raise SystemExit("Archived benchmark. See the archive README before use.")

from uuid import uuid4
from collections import Counter
from time import perf_counter
from hashlib import sha256
import json, sys, logging, socket, re, warnings
logging.disable(logging.CRITICAL)
warnings.filterwarnings("ignore")
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parents[1]))
live=sys.argv[1:]==['--live']
assert live or len(sys.argv)==1
def denied(*a,**kw):
    raise RuntimeError("blocked")
if not live:
    connect=socket.socket.connect
    def loopback_only(s,addr):
        if addr[0] not in ('127.0.0.1','::1'): denied()
        return connect(s,addr)
    socket.socket.connect=loopback_only
from fastapi.testclient import TestClient
from langchain_openai import ChatOpenAI
from langchain_core.messages import AIMessage
from src.config import settings
from src.main import create_app
from src.core import backend_client, memory
from src.rag import search, hybrid_search, minilm, retriever, qdrant
from evaluation.compare_filters import score
raw=(D/'cases.json').read_bytes()
assert sha256(raw).hexdigest()=='6193f0a6ecdba1a338d03847408f0ff3129179ea5474264c44924788838e2b22'
cases=json.loads(raw)
modes=['semantic','keyword','hybrid','hybrid_reranked']
assert settings.LLM_PROVIDER.name.lower()=='mistral' and settings.LLM_MODEL=='mistral-small-latest'
assert settings.RAG_ENABLED and not settings.RAG_DYNAMIC_ROUTING and not settings.RAG_QUERY_REWRITE
assert settings.RAG_ANSWER_VERSION=='v2' and set(settings.RAG_SEARCH_STRATEGIES)==set(modes)
scope=search.prepare_scope('Check labels',None)
assert str(scope.when)=='2026-12-13'
norm=lambda t:' '.join(t.split())
def label(doc,sec,anchor):
    hits=[r for r in scope.chunks.values() if r['document_id']==doc and r['section']==sec and anchor in norm(r['text'])]
    assert len({(r['version'],r.get('page')) for r in hits})==1
    return dict(document_id=doc,version=hits[0]['version'],page=hits[0].get('page'),section=sec,anchor=anchor)
keys=[[label(*e) for e in c[-1]] for c in cases]
counts=Counter()
caps={'chat':60,'embedding':45,'vector':45}
def reserve(k):
    if not live or counts[k]>=caps[k] or row[k] or (k!='chat' and mode=='keyword'):
        row['blocked']=k
        raise RuntimeError('outside bounds')
    counts[k]+=1
    row[k]+=1
def backend(*a,**kw):
    row['blocked']='backend'
    denied()
backend_client.read=backend_client.write=backend
qdrant.QdrantStore.create=qdrant.QdrantStore.insert_missing=denied
orig_chat=ChatOpenAI.invoke
orig_embed=search.embed_batch
orig_vec=qdrant.QdrantStore.search
orig_rank=search.dense_rankings
orig_search=search.run
orig_gen=retriever.run
orig_answer=retriever._answer_from_passages
def chat(self,*a,**kw):
    if not live:
        row['stub']+=1
        return AIMessage(content='{"claims":[]}')
    assert self.max_retries==0 and self.model_name==settings.LLM_MODEL and 'response_format' in kw
    reserve('chat')
    return orig_chat(self,*a,**kw)
def embed(client,key,inputs):
    assert inputs==[question]
    reserve('embedding')
    batch=orig_embed(client,key,inputs)
    row['embed_tokens']=batch.prompt_tokens
    return batch
def vector(*a,**kw):
    reserve('vector')
    return orig_vec(*a,**kw)
def dense(q,s,groups,*a,**kw):
    if live:
        results,tokens=orig_rank(q,s,groups,*a,**kw)
    else:
        chunk=next(h for h in s.chunks.values() if h['document_id']=='LOAD-010' and h['section']=='1')
        results,tokens={k:[dict(rank=1,score=.91,**search.passage(chunk))] for k in groups},2
    row['dense']=len(results['search'])
    return results,tokens
def count_fn(module,attr):
    fn=getattr(module,attr)
    def wrapper(*a,**kw):
        t=perf_counter()
        result=fn(*a,**kw)
        row[attr]=len(result)
        row[attr+'_ms']=round(1000*(perf_counter()-t),2)
        return result
    setattr(module,attr,wrapper)
for module,fn in [(hybrid_search,'bm25'),(hybrid_search,'fuse'),(minilm,'rerank')]:
    count_fn(module,fn)
def lookup(q,*a,**kw):
    assert q==question and kw['strategy']==mode and not row.get('searched')
    row['searched']=True
    t=perf_counter()
    result=orig_search(q,*a,**kw)
    row['search_ms']=round((perf_counter()-t)*1000,2)
    assert result['strategy']==mode and str(result['as_of'])=='2026-12-13'
    row['eligible']=result['eligible']
    hits=result['results']
    row['top']=[{k:h[k] for k in ('rank','document_id','section','page','heading','chunk_id')} for h in hits]
    row.update(score(hits,refs))
    return result
def examine(q,date,hits,*a,**kw):
    r=orig_answer(q,date,hits,*a,**kw)
    row['after_floor']=len(hits)
    row['sent_ranks']=score(hits[:r.get('passages_sent',0)],refs)['ranks']
    return r
def generate(*a,**kw):
    r=orig_gen(*a,**kw)
    for k in ['reason','failure_detail','passages_sent','chat_tokens','method']:
        if k in r: row[k]=r[k]
    if r['status']=='answered':
        answer=r['answer']
        assert not re.search(r'(?:[a-zA-Z0-9_-]{38,}|@|https?://)',answer)
        row['answer']=answer
    return r
ChatOpenAI.invoke=chat
search.embed_batch=embed
qdrant.QdrantStore.search=vector
search.dense_rankings=dense
search.run=lookup
retriever._answer_from_passages=examine
retriever.run=generate
def check_cite(c):
    chunk=scope.chunks.get(c['chunk_id'])
    selected=next((h for h in row['top'] if h['chunk_id']==c['chunk_id']),None)
    valid=bool(chunk and selected and all(chunk[k]==c[k] for k in ('document_id','section','version','page'))
               and norm(c['quote']) in norm(chunk['text']))
    return {'ref':c['reference'],'rank':selected['rank'] if selected else None,'valid':valid,
            'doc':c['document_id'],'sec':c['section'],'page':c['page'],
            'quote':norm(c['quote']) if valid else ''}
def run(i,m,q):
    global row,mode,question,refs
    mode=m
    question=q
    refs=keys[i-1] if i else []
    row=dict(i=i,mode=m,stub=0,chat=0,embedding=0,vector=0,cites=[])
    sid=uuid4()
    try:
        r=client.post('/api/v1/process/structured',json=dict(text=q,session_id=str(sid),request_id=str(uuid4()),search_strategy=m))
        row['http']=r.status_code
        if r.status_code==200:
            body=r.json()
            row['status']=body['status']
            row['tool']=body.get('tool_used')
            row['metadata']=body['metadata']
            row['cites']=[check_cite(c) for c in (body.get('data') or {}).get('citations',[])]
            row['pending']=memory.conversation(sid).pending is not None
            if body['status']=='SUCCESS':
                assert row['answer'] in body['message'] and row['cites']
            else: row.pop('answer',None)
    except Exception as exc:
        row['failure']=type(exc).__name__
    return row
with TestClient(create_app(metrics_path=None),raise_server_exceptions=False) as client:
    if not live:
        checks=[]
        for i,m,q in [(1,m,cases[0][1]) for m in modes]+[(0,m,'Which rules apply now?') for m in modes]+[
              (0,'keyword','What does the policy LOAN-POL-999 specify?'),
              (0,'keyword','What interest rate does the policy quote for a 30-year fixed home loan?')]:
            r=run(i,m,q)
            print(i,m,*[r.get(k) for k in ('http','tool','status','reason','failure_detail','stub','rerank','failure','blocked','pending','eligible')],flush=True)
            checks.append(dict(r,question=q))
        assert all(r.get('http')==200 and r['tool']=='search_loan_policies' and r['status']=='NEEDS_INPUT' and not r['pending'] and not r.get('blocked') and not r['cites'] for r in checks)
        assert all(r.get('searched') and r['stub']==1 for r in checks[:4]) and checks[3].get('rerank')
        assert all(not r.get('searched') and not r['stub'] for r in checks[4:8])
        assert not checks[8]['stub'] and checks[9]['stub']==1
        (D/'controls.json').write_text(json.dumps(checks[4:]),encoding='utf8')
    else:
        assert (D/'controls.json').exists()
        with (D/'live.jsonl').open('x',encoding='utf8') as f:
            for i,c in enumerate(cases,1):
                for j in range(4):
                    r=run(i,modes[(i-1+j)%4],c[1])
                    f.write(json.dumps(r)+'\n')
                    f.flush()
                    print(i,r['mode'],r.get('status'),r.get('reason'),r.get('found'),r.get('required'),dict(counts),flush=True)
                    if r.get('blocked') or r.get('pending') or r.get('status')=='TIMEOUT':
                        raise SystemExit('safety stop')
print('Finished',dict(counts))
