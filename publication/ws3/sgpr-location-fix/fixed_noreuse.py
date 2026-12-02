import json,collections,sys,time,re
sys.path.insert(0,'src')
from runpy import run_path
run_path('publication/ws1/run_build.py')['pin_solver']()
import cobra
from cobra.flux_analysis import find_blocked_reactions
from thg_protocol.curation.beta2 import resolve_gpr_locations, generate_expansion_plan, apply_expansion_plan, energy_gate_expansion
from thg_protocol.workflow.beta2._stages import _target_names
from thg_protocol.workflow.ids import DeterministicIdRegistry
S=sys.argv[1]; A='runs/draft-v2-reference-replay/artifacts/'
g=json.load(open(A+'resolve-gprs/attempt-0001/beta2-gprs.json'))['records']
comp=json.load(open(A+'resolve-compartment-evidence/attempt-0001/beta2-compartment-resolution-evidence.json'))
raw=comp['gene_locations']
locs={k:(v.get('locations',[]) if isinstance(v,dict) and v.get('status','direct')!='conflicting' else ([] if isinstance(v,dict) else v)) for k,v in raw.items()}
reg=json.load(open(A+'normalize-compartments/attempt-0001/compartment-registry.json')); reg=reg.get('compartments',reg)
parent=cobra.io.load_json_model(A+'resolve-gprs/attempt-0001/beta2-resolved-gprs-model.json')
def toks(s): return set(re.findall(r'[A-Za-z0-9_.\-]+',s))-{'and','or'}
R={}; used=collections.Counter()
for rid,r in sorted(g.items()):
    genes=r.get('genes',[]); l={x:locs[x] for x in genes if x in locs}
    cs=r.get('candidate_sgpr') or ''
    eff = cs if cs and toks(cs) <= set(genes) else r['gpr']
    used['sgpr' if eff==cs and cs else 'gpr']+=1
    R[rid]=dict(resolve_gpr_locations(eff,l).rules)
for item in comp.get('reaction_locations',[]):
    rid=str(item.get('reaction_id','')); t=_target_names(item)
    if item.get('status')=='resolved' and rid in R and t and not R[rid] and g.get(rid,{}).get('gpr'):
        R[rid]={x:g[rid]['gpr'] for x in t}
print('effective rule source',used,flush=True)
plans=generate_expansion_plan(parent,R,registry=DeterministicIdRegistry(),compartments=reg,reuse_pools=False)
cr=[p for p in plans if p['action']=='create']
print('creates',len(cr),collections.Counter(p['target_compartment'] for p in cr).most_common(),flush=True)
t=time.time()
model,ledger=apply_expansion_plan(parent,plans)
gate=energy_gate_expansion(model,ledger)
rej=gate['rejected']; print('energy gate rejected',len(rej),'in',round(time.time()-t),'s',flush=True)
ids=[p['new_reaction_id'] for p in cr if p['new_reaction_id'] not in rej and p['new_reaction_id'] in model.reactions]
cobra.io.save_json_model(model,S+'/fixed_noreuse.json')
t=time.time()
blocked=set(find_blocked_reactions(model,reaction_list=model.reactions.get_by_any(ids),processes=1))
fc=[i for i in ids if i not in blocked]
comp_of={p['new_reaction_id']:p['target_compartment'] for p in cr}
print('retained',len(ids),'flux-capable',len(fc),'in',round(time.time()-t),'s')
print('flux-capable by compartment',collections.Counter(comp_of[i] for i in fc).most_common())
json.dump({'creates':len(cr),'rejected':sorted(rej),'retained':ids,'flux_capable':fc},open(S+'/fixed_noreuse_result.json','w'))
