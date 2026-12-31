The NAM A2 Lite kernel as HXtra has it (`tools/sharc/nam_multi_kernel.asm` at 34153d4), unchanged, for who prefers it to this version's
(`run_build.py --nam hxtra`, and the page's choice). Both give the same sound, bit for bit, in the simulator.

`nam_multi.py`, which lays out its memory and tables, is this version's: 300 words of a table that nothing reads are zero, and runs of
zeros take less of the file. The Bassist fits beside it for that.
