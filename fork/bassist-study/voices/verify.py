"""the block in C against the model the fit used, and the onset: new against 767 in harmonics 4-10"""
import numpy as np, subprocess, pj, model as M
for v in ('precision', 'jazz'):
    Q = M.params(v, 5); 
