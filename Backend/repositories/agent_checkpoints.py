"""Private, JSON-only LangGraph checkpointer, fenced in the same Firestore transaction as its M5 job."""
import hashlib,json
from langgraph.checkpoint.base import BaseCheckpointSaver,CheckpointTuple,WRITES_IDX_MAP
from Backend.repositories.saved_trips import now,digest
from Backend.repositories.agent_jobs import ROLES
from Agents.tool_runtime import AgentStopped

def encode(value):
    data=json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
    if len(data)>850000:raise ValueError('Checkpoint too large.')
    return {'payload':data,'sha256':hashlib.sha256(data).hexdigest()}

def decode(value):
    data=value['payload']
    if hashlib.sha256(data).hexdigest()!=value['sha256']:raise ValueError('Checkpoint integrity failed.')
    return json.loads(data)

class FirestoreAgentSaver(BaseCheckpointSaver):
    """This adapter supports our sequential JSON-valued graph, not arbitrary subgraphs/pickle objects."""
    def __init__(self,repo,id,nonce,generation=1):
        super().__init__();self.repo=repo;self.id=id;self.nonce=nonce;self.generation=generation
        self.job=repo.ref(id);self.rows=self.job.collection('agent_checkpoints')

    def scope(self,config):
        c=config['configurable']
        if c.get('thread_id')!=self.id or c.get('checkpoint_ns','')!='':raise ValueError('Invalid checkpoint scope.')
        return c

    def fenced(self,tx):
        d=self.job.get(transaction=tx).to_dict()
        if not self.repo.owned_lease(d,self.nonce) or d.get('checkpoint_generation',1)!=self.generation:raise AgentStopped('AGENT_LEASE_ENDED')
        return d

    def get_tuple(self,config):
        c=self.scope(config);self.repo.control(self.id,self.nonce)
        job=self.job.get(timeout=5).to_dict();id=c.get('checkpoint_id') or job.get('latest_checkpoint')
        if not id:return None
        row=self.rows.document(id).get(timeout=5).to_dict()
        if not row or row['generation']!=self.generation:return None
        pending=[]
        for write in self.rows.document(id).collection('writes').stream(timeout=10):
            w=write.to_dict();pending.append((w['task_id'],w['index'],w['channel'],decode(w)))
        cfg={'configurable':{'thread_id':self.id,'checkpoint_ns':'','checkpoint_id':id}}
        parent={'configurable':{'thread_id':self.id,'checkpoint_ns':'','checkpoint_id':row['parent_id']}} if row.get('parent_id') else None
        return CheckpointTuple(config=cfg,checkpoint=decode(row),metadata=row['metadata'],parent_config=parent,pending_writes=[(t,c,v) for t,i,c,v in sorted(pending,key=lambda w:(w[0],w[1]))])

    def put(self,config,checkpoint,metadata,new_versions):
        c=self.scope(config);id=checkpoint['id'];row={**encode(checkpoint),'metadata':json.loads(json.dumps(metadata)),
            'generation':self.generation,'parent_id':c.get('checkpoint_id'),'at':now()}
        completed=[a['role'] for a in checkpoint.get('channel_values',{}).get('agents',[])]
        def commit(tx):
            d=self.fenced(tx);events=d.get('progress',[])
            newly=[role for role in ROLES if role in completed and role not in d.get('completed_agents',[])]
            for role in newly:events=[*events,{'agent':role,'status':'completed','at':now().isoformat()}][-80:]
            tx.set(self.rows.document(id),row)
            tx.update(self.job,{'latest_checkpoint':id,'checkpoint_at':now(),'completed_agents':[r for r in ROLES if r in completed],'progress':events})
        self.repo.transaction(commit)
        return {'configurable':{'thread_id':self.id,'checkpoint_ns':'','checkpoint_id':id}}

    def put_writes(self,config,writes,task_id,task_path=''):
        c=self.scope(config);ref=self.rows.document(c['checkpoint_id']).collection('writes')
        items=[]
        for index,(channel,value) in enumerate(writes):
            if channel=='__error__':value='AGENT_STEP_INTERRUPTED'
            slot=WRITES_IDX_MAP.get(channel,index)
            items.append((ref.document(digest([task_id,slot])),slot,{'task_id':task_id,'index':slot,'channel':channel,'task_path':task_path,**encode(value)}))
        def commit(tx):
            self.fenced(tx)
            old=[r.get(transaction=tx).exists for r,_,_ in items]
            for (r,slot,data),exists in zip(items,old):
                if not exists or slot<0:tx.set(r,data)
        self.repo.transaction(commit)

    def list(self,config,*,filter=None,before=None,limit=None):
        self.scope(config)
        ids=sorted((d.id for d in self.rows.stream(timeout=10)),reverse=True)
        count=0
        for id in ids:
            if before and id>=before['configurable']['checkpoint_id']:continue
            value=self.get_tuple({'configurable':{'thread_id':self.id,'checkpoint_ns':'','checkpoint_id':id}})
            if not value or (filter and any(value.metadata.get(k)!=v for k,v in filter.items())):continue
            yield value;count+=1
            if limit is not None and count>=limit:return
