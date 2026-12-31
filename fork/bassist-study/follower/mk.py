import os,sys
W=os.path.expanduser('~/Desktop/hxtra-worktrees/bassist-refine/tools/suboct/block/')
CH=dict(hi=[("s->same > (p > 14.5f ? 120 : 24))","s->same > 24)")],
        hi48=[("s->same > (p > 14.5f ? 120 : 24))","s->same > (p > 14.5f ? 48 : 24))")],
        wait=[("s->wait > 300 && (s->nw","s->wait > 200 && (s->nw"),("int late = s->wait > 300 &&","int late = s->wait > 200 &&")],
        stroke=[("s->q > 1.6f * s->sl","s->q > 1.4f * s->sl")], hidn=[("s->same > (p > 14.5f ? 120 : 24))","s->same > (p > 14.5f && p > s->t ? 120 : 24))")],
        hidn48=[("s->same > (p > 14.5f ? 120 : 24))","s->same > (p > 14.5f ? p > s->t ? 120 : 48 : 24))")],
        w150=[("s->wait > 300 && (s->nw","s->wait > 150 && (s->nw"),("int late = s->wait > 300 &&","int late = s->wait > 150 &&")],
        wdn=[("s->wait > 300 && (s->nw","s->wait > 200 && (s->nw"),("int late = s->wait > 300 &&","int late = s->wait > (rises ? 300 : 200) &&")],
        st15=[("s->q > 1.6f * s->sl","s->q > 1.5f * s->sl")],
        thr=[("e[q] > 0.6f * m","e[q] > 0.7f * m")], thr65=[("e[q] > 0.6f * m","e[q] > 0.65f * m")])
def make(name,parts):
    s=open(W+'reference.c').read()
    for p in parts:
        for a,b in CH[p]:
            assert s.count(a)==1,a; s=s.replace(a,b)
    open(name,'w').write(s)
for n,p in dict(c_hi=['hi'],c_hi48=['hi48'],c_wait=['wait'],c_stroke=['stroke'],c_thr=['thr'],c_thr65=['thr65'],c_all=['hi','wait','stroke','thr'],c_all48=['hi48','wait','stroke','thr'],
   c_nost=['hi','wait','thr'],c_nohi=['wait','stroke','thr'],c_hidn=['hidn'],c_hidn48=['hidn48'],c_w150=['w150'],c_wdn=['wdn'],c_st15=['st15'],c_wh=['wait','hidn'],c_wh48=['wait','hidn48'],c_whs=['wait','hidn','st15'],c_wht=['wait','hidn','thr65'],c_allt65=['hi','wait','stroke','thr65']).items(): make(n+'.c',p)
