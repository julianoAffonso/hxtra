"""Does the level stage hold on to what was louder before? strum at -24 four times on a fresh block; then one at -12 and three at -24."""
import sys, os
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'comp.py')).read()
a = src.index("at, x, n = {}, [], 0"); b = src.index("def K(c, pid")
src = src[:a] + '''at, x, n = {}, [], 0
w0 = wav(D + 't2.wav'); w0 = w0 * (0.35 / abs(w0).max()); w0 = w0[:7 * FS]
for i, g in enumerate([-24]*4 + [-12] + [-24]*3 + [-18]*2 + [-30]*2):
    w = w0 * 10 ** (g / 20); at['%d: %d' % (i, g)] = (n, len(w)); x += [w]; n += len(w)
x = np.concatenate(x)
''' + src[b:]
src = src.replace("D + 'comp/'", "D + 'level2/'").replace("KINDS = [", "KINDS = [('bassist', B(1))]\n_ = [", 1)
exec(compile(src, 'level2', 'exec'), {'__file__': os.path.abspath(__file__), '__name__': '__main__'})
