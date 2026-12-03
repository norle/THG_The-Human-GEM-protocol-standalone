import sys,json,time
sys.path.insert(0,'src')
from runpy import run_path
run_path('publication/ws1/run_build.py')['pin_solver']()
import cobra
from thg_protocol.analysis.leakage import metabolite_leaks
from thg_protocol.validation import validate_model
P='runs/draft-v3-sgpr-fix-reference/artifacts/export-reference/attempt-0001/thg-reference.json'
mode,out=sys.argv[1],sys.argv[2]
m=cobra.io.load_json_model(P)
t=m.solver.configuration.tolerances
res={'mode':mode,'solver':m.solver.interface.__name__,'feas':t.feasibility,'opt':t.optimality,'tol':m.tolerance,'objective':str(m.objective.expression)[:120]}
s=time.time()
if mode=='direct':
    res['result']=metabolite_leaks(m)
else:
    r=validate_model(m,mode)
    res['result']=[c for c in r.get('checks',[]) if c.get('id')=='metabolite-leaks']
    res['validation_keys']=list(r)[:20]
res['seconds']=time.time()-s
json.dump(res,open(out,'w'),indent=1,default=str)
