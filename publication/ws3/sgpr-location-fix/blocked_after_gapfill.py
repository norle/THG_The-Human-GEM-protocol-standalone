import json, re, collections, sys
A='runs/draft-v3-sgpr-fix-reference/artifacts/'
m=json.load(open(A+'apply-gapfill/attempt-0001/gapfilled-candidate.json'))
v=json.load(open(A+'validate-gapfill/attempt-0001/validation-report.json'))
rep=json.load(open(A+'generate-gapfill-plan/attempt-0001/gapfill-report.json'))
blocked_after=set(v['after']['blocked_reactions']); blocked_before=set(v['before']['blocked_reactions'])
mets={x['id']:x for x in m['metabolites']}
excl=set(rep['parameters']['excluded_metabolites'])
def mnx(mid):
    a=mets[mid].get('annotation',{}).get('metanetx.chemical')
    return a if isinstance(a,str) else (a[0] if a else None)
def base(mid):
    g=re.match(r'THG_(mam\d+)([a-z]+)_([a-z]+)_',mid)
    if g: return g.group(1).upper()
    return re.match(r'(MAM\d+)',mid).group(1) if mid.startswith('MAM') else mid
gen=lambda mid: mid.startswith('THG_')
# generated pools: compartment, base; count same base+compartment pools
pools=collections.defaultdict(list)
for mid,x in mets.items(): pools[(base(mid),x['compartment'])].append(mid)
dup=sum(1 for k,l in pools.items() if len(l)>1)
print('metabolites',len(mets),'generated',sum(gen(x) for x in mets))
print('(base,compartment) with >1 pool:',dup, ' pools involved:',sum(len(l) for l in pools.values() if len(l)>1))
copies=[r for r in m['reactions'] if r['id'].startswith('THG_mar')]
print('copies',len(copies),'flux-capable before',sum(r['id'] not in blocked_before for r in copies),'after',sum(r['id'] not in blocked_after for r in copies))
# usage of metabolites
use=collections.Counter(); 
for r in m['reactions']:
    for x in r['metabolites']: use[x]+=1
cls=collections.Counter(); comp_cls=collections.defaultdict(collections.Counter)
for r in copies:
    if r['id'] not in blocked_after: continue
    gp=[x for x in r['metabolites'] if gen(x)]
    reasons=[]
    if any(mnx(x) in excl for x in gp): reasons.append('currency-generated-pool')
    if any(len(pools[(base(x),mets[x]['compartment'])])>1 for x in gp): reasons.append('duplicate-pool-same-compartment')
    if any(use[x]==1 for x in gp): reasons.append('orphan-generated-pool')
    if not gp: reasons.append('native-only')
    key=reasons[0] if reasons else 'other-generated'
    cls[key]+=1
    for k in reasons: comp_cls['any:'+k][mets[gp[0]]['compartment'] if gp else '?']+=1
    comp_cls['first'][key]+=0
print('blocked copies after gapfill, first matching reason:'); 
for k,n in cls.most_common(): print(' ',k,n)
allr=collections.Counter()
for r in copies:
    if r['id'] not in blocked_after: continue
    gp=[x for x in r['metabolites'] if gen(x)]
    allr['has currency gen pool']+=any(mnx(x) in excl for x in gp)
    allr['has dup pool']+=any(len(pools[(base(x),mets[x]['compartment'])])>1 for x in gp)
    allr['has orphan gen pool']+=any(use[x]==1 for x in gp)
    allr['only non-currency gen pools']+= bool(gp) and not any(mnx(x) in excl for x in gp)
print('overlapping flags among blocked copies:',dict(allr))
# currency generated pools by mnx
cc=collections.Counter(mnx(x) for x in mets if gen(x) and mnx(x) in excl)
print('currency generated pools:',sum(cc.values()), cc.most_common(10))
# coverage stats
cov=[json.loads(l) for l in open(A+'compute-gapfill-coverage/attempt-0001/ptr-coverage.jsonl')]
print('coverage line keys',list(cov[0]))
print('--- duplicate pool kinds')
kinds=collections.Counter(); ex=[]
for k,l in pools.items():
    if len(l)<2: continue
    nat=[x for x in l if not gen(x)]
    kinds['with native' if nat else 'generated only']+=1
    sig={(mets[x].get('formula'),mets[x].get('charge'),mets[x]['name']) for x in l}
    kinds['identical formula/charge/name' if len(sig)==1 else 'differ']+=1
    if nat and len(ex)<4: ex.append([(x,mets[x].get('formula'),mets[x].get('charge'),mets[x]['name']) for x in l])
print(kinds); 
for e in ex: print(e)
