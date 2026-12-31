"""The new Bassist on the unit (1.4 with the level stage, from RAM): the same input as comp.py, twice, two voices. Nothing is saved."""
import sys, os
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'comp.py')).read()
src = src.replace("D + 'comp/'", "D + 'level/'").replace("KINDS = [", "KINDS = [('bassist', B(1)), ('bassist-jazz', K(1, 383, (0, 1)))]\n_ = [", 1)
exec(compile(src, 'level', 'exec'), {'__file__': os.path.abspath(__file__), '__name__': '__main__'})
