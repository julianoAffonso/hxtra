import os,re
s=open(os.path.expanduser('~/Desktop/hxtra-worktrees/bassist-refine/tools/suboct/block/reference.c')).read()
s=s.replace("unsigned long bass_size(void)","float *TR;\nvoid bass_trace(float *t){TR=t;}\nunsigned long bass_size(void)")
s=s.replace("  if (dbg) { dbg[0] = f;",
"""  if (TR) { float *T = TR; T[0]=s->t; T[1]=s->moved; T[2]=s->free_; T[3]=s->hc; T[4]=s->note; T[5]=s->cb; T[6]=s->cand; T[7]=s->same; T[8]=s->go; T[9]=s->wait; T[10]=s->lost; T[11]=s->held;
    T[12]=stroke; T[13]=shut; T[14]=hold; T[15]=s->hc>=0?semis(s,s->hc):0; T[16]=s->sel; T[17]=s->y*s->hz*mute; for(k=0;k<NB;k++){T[18+k]=s->db[k];T[26+k]=s->pl[k];T[34+k]=semis(s,k);} TR+=42; }
  if (dbg) { dbg[0] = f;""")
open('diag.c','w').write(s)
