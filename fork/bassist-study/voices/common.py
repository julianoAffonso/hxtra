import sys, os, glob, numpy as np
from scipy.io import wavfile
from scipy.signal import sosfilt, resample_poly, tf2sos
R = os.path.expanduser('~/Desktop/hxtra/local/bassist-voices')
NEW = os.path.expanduser('~/Desktop/hxtra-worktrees/bassist-hofner/tools/suboct'); OLD = os.environ.get('OLD_DIR') or os.path.expanduser('~/Desktop/hxtra-worktrees/bassist-refine/tools/suboct')
V_ = ('precision', 'jazz', 'hofner', 'acoustic', 'moog')
def load_block(d):
    """voices.py and block_c.py of one worktree, under their own names"""
    for m in ('voices', 'block_c'): sys.modules.pop(m, None)
    sys.path.insert(0, d); os.environ['BASS_C'] = d + '/block/follow.c'
    import block_c as B
    sys.path.remove(d); sys.modules.pop('voices'); sys.modules.pop('block_c'); return B
def lufs_fn():
    src = open(OLD + '/chain_tour.py').read(); g = dict(np=np, sosfilt=sosfilt, tf2sos=tf2sos, FS=48000)
    exec(src[src.index('_PRE ='):src.index('r = lambda')], g); return g['lufs']
def wav(p):
    fs, x = wavfile.read(p); x = x / (32768.0 if x.dtype == np.int16 else 2147483648.0 if x.dtype == np.int32 else 1.0)
    if x.ndim > 1: x = x.mean(1)
    return resample_poly(x, 48000, fs) if fs != 48000 else x.astype(float)
