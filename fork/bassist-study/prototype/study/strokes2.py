import sys,json,os; sys.path.insert(0,os.environ['SUBOCT_TOOLS'])
import numpy as np, study_pairs as P, suboct_exp as X
t=sys.argv[1]; x,_=P.load(t); y,tp=X.suboct(x,return_taps=True)
print(json.dumps({'take':t,'rows':[(n/6000.,k,float(r),float(g),float(tp_)) for n,k,r,g,tp_ in tp['strokes']]}))
