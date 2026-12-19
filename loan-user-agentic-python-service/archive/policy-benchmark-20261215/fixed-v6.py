from pathlib import Path

# Keep this historical script inert in the tracked archive.
if __name__ != "__main__":
    raise ImportError("Archived benchmark scripts cannot be imported.")
if not __debug__ or Path(__file__).resolve().parent.parts[-2:] != ("var", "policy-benchmark-20261215"):
    raise SystemExit("Archived benchmark. See the archive README before use.")

from hashlib import sha256
from time import perf_counter
import json,logging,sys,re,warnings
logging.disable(logging.CRITICAL)
warnings.filterwarnings("ignore")
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parents[1]))
live=sys.argv[1:]==['--live']
assert live or len(sys.argv)==1
if not live:
    import socket
    def deny(*args): raise RuntimeError('offline')
    socket.socket.connect=deny
from langchain_core.messages import AIMessage
from src.config import settings
from src.rag import search, retriever, chat
from src.core.context import budget
from src.core.prompt_loader import load_rag_prompt
assert settings.LLM_PROVIDER.name=='MISTRAL' and settings.LLM_MODEL=='mistral-small-latest'
assert settings.RAG_ENABLED and settings.RAG_ANSWER_VERSION=='v6'
raw=(D/'cases.json').read_bytes()
old=(D/'live.jsonl').read_bytes()
assert sha256(raw).hexdigest()=='6193f0a6ecdba1a338d03847408f0ff3129179ea5474264c44924788838e2b22'
assert sha256(old).hexdigest()=='4558f0de32941007af5e9de3150fa69ec3b1b63abe0c0cc8bbbae3dd723e8f1c'
cases=json.loads(raw)
rows={r['i']:r for r in map(json.loads,old.splitlines()) if r['mode']=='hybrid_reranked'}
ids=[1,2,5,6,7,8,9,11,12,13,14,15]
scope=search.prepare_scope('Training questions','2026-12-13')
assert len(scope.chunks)==157
selected=[]
for i in ids:
    row=rows[i]
    question=cases[i-1][1]
    refs=row['top']
    assert len(set(r['chunk_id'] for r in refs))==len(refs)==row['passages_sent']==5
    assert row['recall_at_5']==1 or i==6
    hits=[search.passage(scope.chunks[r['chunk_id']]) for r in refs]
    assert all(r['rank']==j and all(r[k]==h[k] for k in ('section','document_id','heading','page')) for j,(r,h) in enumerate(zip(refs,hits),1))
    selected.append((i,question,hits))
calls=0
sent=set()
def signature(messages):
    return sha256(json.dumps([m.content for m in messages]).encode()).hexdigest()
class Check:
    def invoke(self,msgs,**opts):
        global calls
        data=json.loads(msgs[1].content)
        assert msgs[0].content==load_rag_prompt('v6').format(as_of=scope.when)
        assert data['question']==question and len(data['evidence'])==5 and opts=={'response_format':{'type':'json_object'}}
        assert [h['document_id'] for h in hits]==[p['document_id'] for p in data['evidence']]
        assert all('path' not in r and 'chunk_id' not in r for r in data['evidence'])
        if not live:
            fingerprints[str(i)]=signature(msgs)
            return AIMessage(content='{"outcome":"insufficient","claims":[]}')
        assert signature(msgs)==fingerprints[str(i)] and i not in sent and calls<12
        sent.add(i)
        calls+=1
        return model.invoke(msgs,**opts)
if not live:
    fingerprints={}
    for i,question,hits in selected:
        r=retriever._answer_from_passages(question,scope.when,hits,'v6',Check(),budget)
        assert r['passages_sent']==5 and r['failure_detail']=='insufficient_evidence',i
    (D/'v6-preflight.json').write_text(json.dumps(fingerprints),encoding='utf8')
    print('Preflight passed:',len(fingerprints),'questions, 60 ordered sources, 0 external requests')
else:
    fingerprints=json.loads((D/'v6-preflight.json').read_bytes())
    model,_=chat.client()
    assert model.max_retries==0 and model.model_name==settings.LLM_MODEL
    with (D/'v6.jsonl').open('x',encoding='utf8') as dest:
        for i,question,hits in selected:
            t=perf_counter()
            try:
                r=retriever._answer_from_passages(question,scope.when,hits,'v6',Check(),budget)
                item=dict(i=i,status=r['status'],reason=r.get('failure_detail',r.get('reason')),ms=round((perf_counter()-t)*1000),tokens=r.get('chat_tokens'),passages=r['passages_sent'])
                if r['status']=='answered':
                    assert r['citations'] and not re.search(r'(?:[a-zA-Z0-9_-]{38,}|@|https?://)',r['answer'])
                    item['answer']=r['answer']
                    item['citations']=[]
                    for c in r['citations']:
                        h=hits[int(c['source'][1:])-1]
                        assert all(h[k]==c[k] for k in ('document_id','version','section','page','chunk_id')) and c['quote'] in h['text']
                        item['citations'].append({k:c[k] for k in ('document_id','section','reference','quote')})
            except Exception as exc:
                item=dict(i=i,status='failed',reason=type(exc).__name__)
            dest.write(json.dumps(item)+'\n')
            dest.flush()
            print(i,item['status'],item['reason'],calls,flush=True)
            if item['status']=='failed': break
    print('Live requests:',calls)
