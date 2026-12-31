import sys; sys.path.insert(0,'PATH_TO/prototype')
import numpy as np, study_lib as L, glob
for p in sorted(glob.glob(L.STUDY+'/data/iowa-db/*.wav')):
    y=L.read(p); sp=L.Library._spans(y); print(p.split('/')[-1], round(len(y)/48000,1), len(sp), [round(a/48000,1) for a,b in sp])
lib=L.Library(); print(sorted(set(m for m,d in lib.notes)), len(lib.notes))
