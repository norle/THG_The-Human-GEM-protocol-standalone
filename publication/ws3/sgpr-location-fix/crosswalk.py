import pickle,collections,json,sys
S=sys.argv[1]
rows=pickle.load(open(S+'/legacy_rows.pkl','rb'))
res=pickle.load(open(S+'/replan.pkl','rb'))
A='runs/draft-v2-reference-replay/artifacts/'
model=json.load(open(A+'resolve-gprs/attempt-0001/beta2-resolved-gprs-model.json'))
cur={r['id']:r for r in model['reactions']}
mcomp={m['id']:m['compartment'] for m in model['metabolites']}
name2key={'cytosol':'c','extracellular':'e','nucleus':'n','endoplasmic reticulum':'r','mitochondria':'m','golgi apparatus':'g','peroxisome':'x','lysosome':'l'}
def pick(x):
    cg=set(x['gpr'].replace('(',' ').replace(')',' ').split())-{'and','or'}
    best=None
    for pid,pc,pg in x['parents']:
        if x['comps'][0] in pc: continue
        pgs=set(pg.replace('(',' ').replace(')',' ').split())-{'and','or'}
        if cg<=pgs: return pid
        best=best or pid
    return best
for variant in ['sgpr','modelgpr']:
    idx={}
    for rid,tc,act,reason in res[variant]:
        if tc: idx[(rid,tc)]=(act,reason)
    c=collections.Counter(); bycomp=collections.defaultdict(collections.Counter)
    for x in rows:
        d=x['comps'][0]; p=pick(x)
        if p is None: k='no parent outside dest'
        elif p not in cur: k='parent absent in current model'
        else:
            r=cur[p]
            if d in {mcomp[m] for m in r['metabolites']}: k='parent already in dest compartment'
            elif (p,d) in idx: k='current: '+idx[(p,d)][0]+'/'+idx[(p,d)][1]
            elif not r.get('gene_reaction_rule'): k='current parent has no GPR'
            else: k='no current location rule for dest'
        c[k]+=1; bycomp[d][k]+=1
    print('==',variant); 
    for k,v in c.most_common(): print(f'  {v:5d} {k}')
    for d in ['c','e','n','r','m','g','x','l']:
        print('   ',d, dict(bycomp[d].most_common(4)))
# gene-level reasons for modelgpr 'no rule'
comp=json.load(open(A+'resolve-compartment-evidence/attempt-0001/beta2-compartment-resolution-evidence.json'))['gene_locations']
glocs={k:{name2key.get(l.lower(),l.lower()) for l in (v.get('locations',[]) if isinstance(v,dict) else v)} for k,v in comp.items()}
idx={(rid,tc):(a,r) for rid,tc,a,r in res['modelgpr'] if tc}
c=collections.defaultdict(collections.Counter)
for x in rows:
    d=x['comps'][0]; p=pick(x)
    if not p or p not in cur or not cur[p].get('gene_reaction_rule') or (p,d) in idx: continue
    if d in {mcomp[m] for m in cur[p]['metabolites']}: continue
    genes=set(x['gpr'].replace('(',' ').replace(')',' ').split())-{'and','or'}
    pg=set(cur[p]['gene_reaction_rule'].replace('(',' ').replace(')',' ').split())-{'and','or'}
    if not genes & pg: k='legacy copy genes not in current parent GPR'
    elif any(d in glocs.get(gn,set()) for gn in genes&pg): k='gene has dest location but AND-intersection/other blocks'
    elif all(not glocs.get(gn) for gn in genes&pg): k='genes have no current location'
    else: k='genes located only elsewhere in current evidence'
    c[d][k]+=1
tot=collections.Counter()
for d,v in c.items():
    print(d,dict(v)); tot.update(v)
print(tot)
