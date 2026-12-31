"""humrule and levelrule with one voice's numbers: args voice, tools dir"""
import sys, runpy
voice, d = sys.argv[1], sys.argv[2]
sys.path.insert(0, d); sys.path.insert(0, d + '/learn')
import block_c as B
orig = B.params; B.params = lambda v, *a, **k: orig(voice, *a, **k)
for script, args in (('humrule.py', []), ('levelrule.py', ['judge'])):
    sys.argv = [d + '/learn/' + script] + args; runpy.run_path(sys.argv[0], run_name='__main__')
