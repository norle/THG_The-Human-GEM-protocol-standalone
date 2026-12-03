import sys,json,time,importlib.util
sys.path.insert(0,'src')
from runpy import run_path
run_path('publication/ws1/run_build.py')['pin_solver']()
import cobra
spec=importlib.util.spec_from_file_location('leakage_old','runs/leakage_old.py'); old=importlib.util.module_from_spec(spec); spec.loader.exec_module(old)
m=cobra.io.load_json_model('runs/draft-v3-sgpr-fix-reference/artifacts/export-reference/attempt-0001/thg-reference.json')
s=time.time(); r=old.metabolite_leaks(m)
json.dump({'result':r,'seconds':time.time()-s},open('runs/leak-old-direct.json','w'),indent=1)
