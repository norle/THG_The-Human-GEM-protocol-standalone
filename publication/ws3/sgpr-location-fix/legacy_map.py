import cobra,collections,re,json,pickle,sys
S=sys.argv[1]
b1=cobra.io.read_sbml_model(S+'/legacy/b1.xml'); b2=cobra.io.read_sbml_model(S+'/legacy/b2.xml')
ids=set(r.id for r in b2.reactions)-set(r.id for r in b1.reactions)
print(len(ids), sorted(ids)[:8])
def stem(m):
    mid=m.id
    return re.sub(r'[a-z]+$','',mid) if mid.startswith('MAM') else mid
def key(r): return tuple(sorted((stem(m),round(c,6)) for m,c in r.metabolites.items()))
idx=collections.defaultdict(list)
for r in b1.reactions: idx[key(r)].append(r)
rows=[]
for rid in sorted(ids):
    r=b2.reactions.get_by_id(rid)
    comps={m.compartment for m in r.metabolites}
    parents=idx.get(key(r),[])
    rows.append(dict(id=rid,comps=sorted(comps),parents=[(p.id,sorted({m.compartment for m in p.metabolites}),p.gene_reaction_rule) for p in parents],gpr=r.gene_reaction_rule,name=r.name))
print(collections.Counter(len(x['parents']) for x in rows))
print(collections.Counter(tuple(x['comps']) for x in rows).most_common(15))
for x in rows[:5]: print(x)
pickle.dump(rows,open(S+'/legacy_rows.pkl','wb'))
# genes namespace
print([g.id for g in list(b2.genes)[:5]])
print('parent gpr == copy gpr', sum(1 for x in rows if x['parents'] and x['parents'][0][2]==x['gpr']))
