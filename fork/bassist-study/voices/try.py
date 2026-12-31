import os, numpy as np, fit as F, model as M
Q, P, x0, x, N = F.fit('acoustic', float(os.environ.get('LAM', .5)))
un = [n for n in N if n['unseen']]; print(os.environ.get('TAG'), round(M.distance(Q, un)[0], 2), M.distance(Q, un)[2], np.round(x[:20]).astype(int).tolist())
