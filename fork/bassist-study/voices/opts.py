"""the three tables as blocks, at equal loudness; checks"""
import os, sys, json, numpy as np, common as C
O_ = json.load(open(os.path.expanduser('~/Desktop/hxtra/local/bassist-hofner/opts.json')))
CH = dict(A=dict(bright=2.0, fall=[(0.0, 0.0), (0.1, -1.5), (0.25, -4.0), (0.6, -6.0)]),
          B=dict(bright=3.0, fall=[(0.0, 0.0), (0.1, -1.0), (0.25, -3.0), (0.6, -5.0)]))        # a short hollow bass dies sooner: by its description, not measured
def block(tag):
    B = C.load_block(C.OLD if tag == 'today' else C.NEW)
    if tag != 'today':
        t = dict(O_[tag], **CH[tag]); t['body'] = O_[tag].get('body_set', t['body']); B.V.VOICE['hofner'] = t; B.VOICE['hofner'] = t
    return B
