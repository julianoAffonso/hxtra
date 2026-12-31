import sys
from ev import *
if __name__=="__main__":
    srcs=sys.argv[1:]; recs=TUNE
    import subprocess
    sos=[]
    for s in srcs:
        so=H+'/'+os.path.basename(s)[:-2]+'.so'; subprocess.run(['clang','-O2','-ffp-contract=off','-shared','-o',so,s],check=True); sos.append(so)
    K=keys(TUNE,True)
    with Pool(4) as p:
        R=[[r for o in p.starmap(rows_so,[(k,so) for k in K],chunksize=1) for r in o] for so in sos]
    for s,r in zip(srcs,R): print(f"{os.path.basename(s):14s}",stats(r,R[0]))
