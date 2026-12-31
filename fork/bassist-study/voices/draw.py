"""draw.py tag - harmonics of the real notes (mean, and the middle half), of today's voice and of a fitted one, by register and time; SVG -> PNG."""
import sys, json, subprocess, numpy as np
import model as M, fit as F
K = M.K
def panel(x0, y0, w, h, title, series, lo=-50, hi=6, xs=None, xlab=None):
    xs = xs if xs is not None else K; X = lambda v: x0 + 40 + (w - 50) * (v - xs[0]) / (xs[-1] - xs[0]); Y = lambda d: y0 + 20 + (h - 40) * (hi - np.clip(d, lo, hi)) / (hi - lo)
    s = f'<text x="{x0+40}" y="{y0+14}" font-size="13">{title}</text><rect x="{x0+40}" y="{y0+20}" width="{w-50}" height="{h-40}" fill="none" stroke="#999"/>'
    for d in range(int(lo), int(hi) + 1, 10): s += f'<line x1="{x0+40}" x2="{x0+w-10}" y1="{Y(d)}" y2="{Y(d)}" stroke="#ddd"/><text x="{x0+8}" y="{Y(d)+4}" font-size="11">{d}</text>'
    for v in xs: s += f'<text x="{X(v)-4}" y="{y0+h-6}" font-size="11">{xlab[list(xs).index(v)] if xlab else int(v)}</text>'
    for col, pts, band in series:
        if band is not None:
            s += f'<polygon fill="{col}" opacity="0.15" points="' + ' '.join(f'{X(v):.0f},{Y(d):.0f}' for v, d in list(zip(xs, band[0])) + list(zip(xs, band[1]))[::-1]) + '"/>'
        s += f'<polyline fill="none" stroke="{col}" stroke-width="2" points="' + ' '.join(f'{X(v):.0f},{Y(d):.0f}' for v, d in zip(xs, pts)) + '"/>'
    return s
def centroid(H):
    p = 10 ** (np.array(H) / 10); return float((p * K).sum() / p.sum())
def draw(voice, P, Q, N, out):
    body = ''
    for row, (reg, name) in enumerate(((0, 'below 62 Hz'), (1, '62-118 Hz'))):
        for col, w in enumerate((0, 1, 3)):
            q = [n for n in N if int(n['f0'] >= 62) == reg and n['H'][w] is not None]
            if not q: continue
            R = np.array([np.array(n['H'][w][:10]) - max(n['H'][w][:3]) for n in q])
            def mm(P_): 
                A = np.array([M.model(P_, n, w) for n in q]); return np.mean([a - a[:3].max() for a in A], axis=0)
            body += panel(col * 380, row * 250, 380, 250, f'{name}, {int(M.WIN[w][0]*1000)}-{int(M.WIN[w][1]*1000)} ms ({len(q)} notes)', [('black', np.median(R, 0), (np.percentile(R, 25, 0), np.percentile(R, 75, 0))), ('#888', mm(P), None), ('#d33', mm(Q), None)])
    # brightness (centre of the harmonics, in harmonic numbers) over time
    for reg in (0, 1):
        q = [n for n in N if int(n['f0'] >= 62) == reg and all(h is not None for h in n['H'][:3])]
        ws = [w for w in range(4) if all(n['H'][w] is not None for n in q)]
        c = lambda f: [np.mean([centroid(f(n, w)) for n in q]) for w in ws]
        body += panel(reg * 380, 500, 380, 200, f'centre of harmonics, {"low" if not reg else "high"}', [('black', c(lambda n, w: n['H'][w][:10]), None), ('#888', c(lambda n, w: M.model(P, n, w)), None), ('#d33', c(lambda n, w: M.model(Q, n, w)), None)], lo=0, hi=6, xs=np.arange(len(ws)), xlab=['60', '200', '550', '1150'][:len(ws)])
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="1140" height="720" font-family="Helvetica"><rect width="100%" height="100%" fill="white"/><text x="780" y="560" font-size="14">{voice}: black real (median, middle half)</text><text x="780" y="580" font-size="14" fill="#888">grey the version heard</text><text x="780" y="600" font-size="14" fill="#d33">red new</text>{body}</svg>'
    open(out + '.svg', 'w').write(svg); subprocess.run(['sips', '-s', 'format', 'png', out + '.svg', '--out', out + '.png'], capture_output=True)
def load(voice, key='x'):
    o = json.load(open(M.R + '/fit.json'))[voice]; body = 0 if voice == 'moog' else 5
    P = M.params(voice, body); return P, F.unpack(P, np.array(o[key]))
if __name__ == '__main__':
    for v in ('precision', 'jazz', 'hofner', 'acoustic'):
        P, Q = load(v); draw(v, P, Q, M.notes(v), f'{M.R}/graphs/{v}-{sys.argv[1]}')
