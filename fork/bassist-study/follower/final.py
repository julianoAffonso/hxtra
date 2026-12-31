from ev import *
import subprocess
B_=W+'/block/'
if __name__=="__main__":
    so=[]
    for n in ('reference','next'):
        p=H+'/final_%s.so'%n; subprocess.run(['clang','-O2','-ffp-contract=off','-shared','-o',p,B_+n+'.c'],check=True); so.append(p)
    with Pool(4) as pool:
        for name,recs in (('TUNE',TUNE),('HELD',HELD),('ALL',TUNE+HELD)):
            for ext in (False,True):
                K=keys(recs,ext)
                if not ext: K=[k for k in K]
                R=[[r for o in pool.starmap(rows_so,[(k,s) for k in K],chunksize=1) for r in o] for s in so]
                for lab,r in zip(('reference','next'),R): print(f"{name:4s} {'ext' if ext else 'ref-set':7s} {lab:9s}",stats(r,R[0]))
