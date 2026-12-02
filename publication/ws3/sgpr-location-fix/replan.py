import json,collections,sys,pickle
sys.path.insert(0,'src')
import cobra
from thg_protocol.curation.beta2 import resolve_gpr_locations, generate_expansion_plan
from thg_protocol.workflow.beta2._stages import _target_names
from thg_protocol.workflow.ids import DeterministicIdRegistry
A='runs/draft-v2-reference-replay/artifacts/'
g=json.load(open(A+'resolve-gprs/attempt-0001/beta2-gprs.json'))['records']
comp=json.load(open(A+'resolve-compartment-evidence/attempt-0001/beta2-compartment-resolution-evidence.json'))
raw=comp['gene_locations']
locs={k:(v.get('locations',[]) if isinstance(v,dict) and v.get('status','direct')!='conflicting' else ([] if isinstance(v,dict) else v)) for k,v in raw.items()}
reg=json.load(open(A+'normalize-compartments/attempt-0001/compartment-registry.json'))
reg=reg.get('compartments',reg)
model=cobra.io.load_json_model(A+'resolve-gprs/attempt-0001/beta2-resolved-gprs-model.json')
saved=json.load(open(A+'infer-complex-and-isoenzyme-locations/attempt-0001/beta2-resolved-locations.json'))['rules']
def rules(use_model_gpr):
    out={}
    for rid,r in sorted(g.items()):
        genes=r.get('genes',[])
        l={x:locs[x] for x in genes if x in locs}
        eff=r['gpr'] if use_model_gpr else (r.get('candidate_sgpr') or r['gpr'])
        out[rid]=dict(resolve_gpr_locations(eff,l).rules)
    for item in comp.get('reaction_locations',[]):
        rid=str(item.get('reaction_id','')); t=_target_names(item)
        if item.get('status')=='resolved' and rid in out and t and not out[rid] and g.get(rid,{}).get('gpr'):
            out[rid]={x:g[rid]['gpr'] for x in t}
    return out
res={}
for name,flag in [('sgpr',False),('modelgpr',True)]:
    R=rules(flag)
    if name=='sgpr':
        diff=sum(1 for k in R if R[k]!=saved[k]['rules']); print('reproduce saved rules, mismatches:',diff)
    plan=generate_expansion_plan(model,R,registry=DeterministicIdRegistry(),compartments=reg,reuse_pools=True)
    c=collections.Counter((p['action'],p['reason']) for p in plan)
    cr=[p for p in plan if p['action']=='create']
    print(name,'reactions with rules',sum(1 for v in R.values() if v),'creates',len(cr), dict(c))
    print('  by compartment',collections.Counter(p['target_compartment'] for p in cr).most_common())
    res[name]=[(p['reaction_id'],p.get('target_compartment'),p['action'],p['reason']) for p in plan if 'location' in p]
pickle.dump(res,open(sys.argv[1],'wb'))
