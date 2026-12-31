"""humrule and levelrule with the Hofner's numbers in place of the Precision's: arg 'today' or 'B'"""
import sys, subprocess, common as C
tag = sys.argv[1]; d = C.OLD if tag == 'today' else C.NEW
sys.path.insert(0, d); sys.path.insert(0, d + '/learn')
import block_c as B, runpy
orig = B.params; B.params = lambda voice, *a, **k: orig('hofner', *a, **k)
for script, args in (('humrule.py', []), ('levelrule.py', ['judge'])):
    sys.argv = [d + '/learn/' + script] + args; runpy.run_path(sys.argv[0], run_name='__main__')
