import json,collections,sys
S=sys.argv[1]
m=json.load(open(S+'/fixed_beta2.json')); r=json.load(open(S+'/fixed_beta2_result.json'))
rx={x['id']:x for x in m['reactions']}
use=collections.Counter(k for x in m['reactions'] for k in x['metabolites'])
fc=set(r['flux_capable'])
t=collections.defaultdict(lambda:[0,0])
tc=collections.defaultdict(lambda:[0,0,0])
for i in r['retained']:
    mets=rx[i]['metabolites']
    gen=[k for k in mets if k.startswith('THG_')]
    dead=any(use[k]==1 for k in mets)
    key='all native pools' if not gen else ('generated pool used only here' if dead else 'generated pools, shared')
    t[key][0]+=1; t[key][1]+= i in fc
    c=i.split('_')[2]; tc[c][0]+=1; tc[c][1]+= i in fc; tc[c][2]+= (not gen)
for k,(n,f) in t.items(): print(f'{k}: {f}/{n} flux-capable ({100*f/n:.0f}%)')
print('compartment: retained, flux-capable, all-native')
for c,(n,f,a) in sorted(tc.items(),key=lambda x:-x[1][0]): print(c,n,f,a)
