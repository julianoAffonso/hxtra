/* The Bassist block in C, sample by sample: the reference tools/bassist/kernel.py's steps are written from, and tests/test_bassist.py plays the
   DSP kernel against. 48 kHz in and out, everything else at 6 kHz (one step per 8 samples), decisions once a millisecond. P is what
   tables.py params() gives. Single precision, no look-ahead, fixed memory (struct S). */
#include <math.h>
#include <string.h>
#define NB 8
#define NH 10
#define HIST 21                      /* band levels every 5 ms: 100 ms back */
#define FD 6000.0f
#define LOUD 256.0f                   /* +48 dBFS below 180 Hz: no music. Such a sample, or one that is no number, would stay in the filters: silence and a fresh start */
#define LOUD 256.0f                   /* +48 dBFS below 180 Hz: no music. Such a sample, or one that is no number, would stay in the filters: silence and a fresh start */
#define PI 3.14159265f
#define DAMP 72                      /* a stringed voice: 12 ms of the old note damped before the new one after a stroke, */
#define DAMP_LATE 66                 /* 11 ms with no stroke (longer let more hum through) */
#ifdef LEVEL                           /* the level stage (HX_BASSIST_LEVEL): soft playing comes out nearly as loud. Without LEVEL none of it is there */
#define P0 0.0145f                     /* the stroke peak under which the block fades without the stage: at and above it, no gain */
#define BETA 0.06f                     /* dB of level the block sees per dB of input under P0 */
#define BIN 25                         /* 20 ms units: 0.5 s */
#define GMAX 32.0f                     /* +30 dB */
#define RISE 1.3f                      /* something was played: a 20 ms peak this much over the one before */
#define STILLN 9                       /* 20 ms units: 180 ms with neither a jump nor a fall is no note */
#define FIRST 18                       /* 20 ms units: from nothing, the first stroke is believed this much later (hum has stood still by then) */
#define JUMP 1.3f                      /* a jump: this much over where the level has stood */
#define DIE 0.08f                      /* a fall: this share under it (0.7 dB; a struck string does that in 240 ms) */
#define FL 3e-4f                       /* no stroke under -70 dBFS: hiss under a soft player is not taken for strokes before it is learnt */
#define NPK 1.6f                       /* the comparator opens this much over the idle noise's own peak */
#define NCAP 0.02f                     /* the noise term's ceiling, -34 dBFS */
#define NREL 0.25f                     /* and never above this share of the recent peak */
#define NMAX 0.006f                    /* before the noise is known (two seconds), a stroke over twice this is believed */
#define NQ 4e-4f                       /* what is louder than this on average (-68 dBFS) is never taken for noise: a soft, even strum is flat too */
#define FLAT 2.2f                      /* largest over smallest 100 ms average of a second that is still noise */
#endif
typedef struct { float b0, b1, b2, a1, a2; } Q;
typedef struct {                     /* constants and knobs */
  Q in[4], hp55, eq[3], out[3];
  float gain[NB], pr[NB], pi[NB];                  /* of these only gain[0] is used: 1 = a stringed voice (a new note is a fretted one), 0 = the Moog */
  float gr[NB][2], gi[NB][2], qr[NB][2], qi[NB][2];
  float cen[NB];                                   /* band centres, semitones over 55 Hz */
  float lo[NH], dh[NH], sn[NH], dc[NH], ds[NH];    /* harmonics: level, register, stroke, dispersion */
  float touch, comp, fill, body, two, detune, top; /* top: highest note played, semitones; above it the bass is silent */
  float ft[4], fv[4];                              /* the fall: times, dB */
  float die;                                       /* the highs dying: dB per harmonic above the second, reached 1.2 s after the stroke */
} P;
typedef struct {
  float si[4][2], s55[2], seq[3][2], so[3][2];
  float zr[NB][2], zi[NB][2], lr[NB], li[NB], br[NB], bi[NB], a[NB], as[NB], w[NB], db[NB], hist[HIST][NB]; int pl[NB];
  float ce, q, sl, ce2, ev, e1, e2, dk, fl, pk, ref, cur, hs, f1, f2, r1, n1, n2, g[NH];
  float u, v, y, hl, hp, hy, hz, j1, j2, s1, s2, o1, o2, ph, off, t, nw, top, pt, last, dBtop, y0;
  int n, left, age, re, cb, cand, cnt, note, loud, hc, sel, nb, hi, hm;
  float tune;                                      /* a stringed voice: the guitar's tuning against A440, semitones */
  float d1;                                        /* how far the highs have died */
  int moved, closed, free_, same, near_, held, wait, lost, go, ju, gone, fr, first;
#ifdef LEVEL
  float w20, w20p, wn, wsum, wmin, wmax, nf, pkr, G; int c20, c100, cw, isopen, known, flat; float p1, smax, prev, now, half; int sage, rose, st, shut; float sref;
#endif
} S;
unsigned long bass_size(void) { return sizeof(S); }
unsigned long bass_psize(void) { return sizeof(P); }
static inline float bq(const Q *c, float *s, float x) { float y = c->b0 * x + s[0]; s[0] = c->b1 * x - c->a1 * y + s[1]; s[1] = c->b2 * x - c->a2 * y; return y; }
static inline float K(float ms) { return 1.0f - expf(-1000.0f / (ms * FD)); }      /* a constant in the block */
static inline float follow(float e, float v, float up, float dn) { return e + (v > e ? up : dn) * (v - e); }
static inline float dB(float x) { return 20.0f * log10f(x); }
static inline float lin(float d) { return powf(10.0f, d * 0.05f); }
static inline float mx(float a, float b) { return a > b ? a : b; }
static inline float mn(float a, float b) { return a < b ? a : b; }
static float level(float *e, float x, float amount) {                                /* compress: the gain */
  *e = follow(*e, fabsf(x), K(2), K(250)); float g = powf(mx(*e, 1e-5f) / 0.12f, -amount), c = mn(*e / 0.004f, 1.0f); return g * c * c;
}
#ifdef LEVEL
/* the recent stroke peak (pkr, and the slower slow) and the idle noise's own peak (nf), from the input before any gain */
static void track(S *s, float ar) {
  s->w20 = mx(s->w20, ar); s->wn += ar * (1.0f / 600);
  s->p1 = follow(s->p1, ar, K(1), K(80)); s->smax = mx(s->smax, s->p1);
  if (++s->c100 == 600) { s->wmin = s->cw == 0 ? s->wn : mn(s->wmin, s->wn); s->wmax = s->cw == 0 ? s->wn : mx(s->wmax, s->wn); s->wsum = s->cw == 0 ? s->wn : s->wsum + s->wn; s->wn = 0; s->c100 = 0;
    if (++s->cw == 10) { s->cw = 0; int flat = s->wmax < FLAT * s->wmin && s->wsum < 10.0f * NQ;    /* every second: is it noise */
      /* the noise's peak falls at once and, over two flat seconds, rises a quarter a second at most */
      if (flat && s->smax < s->nf) s->nf = s->smax; else if (flat && s->flat) s->nf = s->nf > 0 ? mn(s->smax, 1.25f * s->nf) : s->smax; else if (s->smax < s->nf) s->nf = s->smax;
      /* two flat seconds, and the "strokes" not clearly above what they hold: they were that noise. Forget them */
      if (flat && s->flat && s->pkr < 2.0f * NPK * s->nf) s->pkr = s->prev = s->now = 0;
      s->smax = 0; s->flat = flat; if (s->known < 2) s->known++; } }
  if (++s->c20 < 120) return;
  float m = s->w20; s->w20 = 0; s->c20 = 0;
  /* a struck string jumps, then dies away. Mains hum, and hum under a knob turned up, do neither: they stand still */
  if (m > JUMP * s->sref || m < (1.0f - DIE) * s->sref) { s->sref = m; s->st = 0; }
  else { s->sref = mx(s->sref, m); s->st++; }
  /* the recent peak: of the last three halves of BIN in which something was played, and at once of a louder one */
  int heard = (s->known == 2 || m > 2.0f * NMAX) && m > NPK * s->nf && m > FL;
  if (heard && m > RISE * s->w20p) { if (!s->rose && s->pkr == 0 && s->sage < BIN - FIRST) s->sage = BIN - FIRST; s->rose = 1; }
  s->w20p = m; s->half = mx(s->half, m);
  if (s->st >= STILLN) s->rose = 0, s->half = 0;                    /* standing still: not played */
  if (s->rose && s->pkr > 0 && s->half > s->pkr) s->pkr = s->half;    /* from nothing, only once the half is over and it was no hum */
  if (++s->sage >= BIN) { if (s->rose) { float older = s->prev; s->prev = s->now; s->now = s->half; s->pkr = mx(older, mx(s->prev, s->now)); } s->half = 0; s->rose = s->sage = 0; }
}
#endif

static inline float semis(const S *s, int k) {                                       /* what band k reads */
  float f = atan2f(s->bi[k], s->br[k]) * (FD / (2 * PI)); return 12.0f * log2f(mn(mx(f, 70.0f), 400.0f) / 55.0f);
}
static int louder(const S *s, int k) { float l = k > 0 ? s->a[k - 1] : -1, r = k < NB - 1 ? s->a[k + 1] : -1; return l > r ? k - 1 : k + 1; }

static void choose(S *s, const P *p, const float *am, float age_ms) {                /* once a millisecond: root, hold_note, plucks */
  float e[NB], m = 0, big = -99; int k, q = 0, up, b = 0;
  for (k = 0; k < NB; k++) { s->a[k] = am[k]; s->db[k] = dB(am[k] + 1e-5f); big = mx(big, s->db[k]); e[k] = am[k] * (k == s->cb ? 1.3f : 1.0f); m = mx(m, e[k]); }
  if (s->first) { for (k = 0; k < NB * HIST; k++) s->hist[k / NB][k % NB] = s->db[k % NB]; s->first = 0; }
  while (q < NB - 1 && !(e[q] > 0.6f * m)) q++;
  if (!(m > 0)) q = 0;
  while (q + 1 < NB && e[q + 1] > e[q]) q++;
  up = q; float w = semis(s, q) - 7.0f, d = 99;
  if (w > 6.0f) { for (k = 0; k < NB; k++) if (fabsf(p->cen[k] - w) < d) { d = fabsf(p->cen[k] - w); b = k; }
    if (b < q && fabsf(semis(s, b) - w) < 0.4f && s->db[b] > s->db[q] - 10.0f) q = b; }
  s->cnt = q == s->cand ? s->cnt + 1 : 0; s->cand = q; if (s->cnt >= 5) s->cb = q;
  s->note = s->cb; s->loud = q == s->cb ? up : s->cb;
  if (s->hc < 0) s->hc = s->note;
  if (s->note != s->hc) { float lo = s->db[s->note]; for (k = 1; k <= 16; k++) lo = mn(lo, s->hist[(s->hi + HIST - k) % HIST][s->note]);
    if (age_ms < 80 || s->db[s->note] - lo > 2.0f || s->db[s->note] - s->db[s->hc] > 6.0f) s->hc = s->note; }
  s->sel = s->hc == s->note ? s->loud : s->hc; s->nb = louder(s, s->sel);
  s->dBtop = mx(big, s->dBtop - 0.02f);
  for (k = 0; k < NB; k++) s->pl[k] = s->db[k] - s->hist[(s->hi + HIST - 9) % HIST][k] > 9.0f && s->db[k] > s->dBtop - 8.0f ? 150 : s->pl[k] - 1;
  if (s->hm == 0) { memcpy(s->hist[s->hi], s->db, sizeof s->db); s->hi = (s->hi + 1) % HIST; }
  s->hm = (s->hm + 1) % 5;
}

static float turn(S *s, int fret, float age_new, float *shut, float *hold, float *lone) {       /* turn; returns `jump` */
  const float MS = FD / 1000; int c = s->hc, stroke = age_new; float p = semis(s, c), age, jump = 0; *shut = *hold = *lone = 0;
  int same = fabsf(p - semis(s, louder(s, c))) < 0.5f; float grown = s->db[c] - s->hist[s->hi][c], lev = s->db[c]; int fresh = s->pl[c] > 0;
  if (stroke) { s->re = 0; s->wait = s->same = s->near_ = 0; s->moved = s->closed = s->free_ = 0; }
  s->same = same ? s->same + 1 : 0; age = s->re / MS;
  if (!s->moved && !s->free_) { *hold = 1; if (age >= 10.5f) { s->near_ = fabsf(p - s->t) <= 0.6f ? s->near_ + 1 : 0; s->closed |= s->near_ == 0; s->free_ = s->near_ >= 30; if (s->closed) *shut = 1; } }
  if (s->go) { if (s->go > 18) *shut = 1; if (--s->go == 0) s->t = fret ? floorf(p - s->tune + 0.5f) + s->tune : s->nw; }   /* fretted: the old note is damped, then the new one's fret */
  else if (!s->moved) { if ((age >= 25 && s->same > (p > 14.5f ? 120 : 24)) || age >= 90) { s->moved = 1; s->wait = s->held = s->lost = 0; s->top = -99; if (fabsf(p - s->t) >= 0.6f) { s->nw = p; s->go = fret && !s->closed ? DAMP : 18; s->ju = 18; } } }        /* already damped: no wait */
  else if (fabsf(p - s->t) < 0.6f) { if (!fret) s->t += (p - s->t) * (s->held < 600 ? 0.004f : same ? 0.0008f : 0); else if (s->held == 600 && same) s->tune += 0.5f * (p - s->tune - floorf(p - s->tune + 0.5f));   /* a fretted note stands still; 100 ms into it the frets are moved to the guitar's */ s->wait = s->lost = 0; s->held++; s->top = mx(s->top, lev); }
  else {
    if (s->wait == 0 || fabsf(p - s->nw) > 0.5f) { s->nw = p; s->wait = 0; }
    s->wait++; s->lost++; s->nw += (p - s->nw) * 0.1f; int sung = s->held > 480, rises = s->nw > s->t; *lone = sung;
    int plucked = fresh && s->wait > 300 && (s->nw < s->t || s->lost > 600);
    int late = s->wait > 300 && (s->held < 480 || s->lost < 660) && (s->held < 360 || (grown > (rises ? 2.0f : sung ? 2.0f : -99.0f) && lev > s->top - (rises ? 6.0f : 12.0f)));
    if ((plucked || late) && mn(fabsf(s->nw - s->t - 12), fabsf(s->nw - s->t - 19)) > 0.8f) { s->held = s->lost = 0; s->top = -99; s->go = fret ? DAMP_LATE : 18; s->ju = 18; s->wait = 0; }
  }
  /* fretted, 50 to 150 ms after a stroke: the fret was chosen while the reading still moved, and it now says another, steadily: step to it */
  if (fret && s->moved && !s->go && s->re > 300 && s->re < 900 && fabsf(p - s->t) > 0.75f && s->same > 30) { s->go = DAMP_LATE; s->ju = 18; }
  /* above what the block plays (240 Hz on the guitar), read in the note's band or loudly in the top one: silence, not a wrong note. A low
     string ringing under a melody keeps the bass: the reading is its own and its band the louder */
  if (p > 25.5f || (semis(s, NB - 1) > 25.5f && s->db[NB - 1] > s->db[c] - 9.0f)) *shut = 1;
  if (s->ju) { jump = 1; s->ju--; }
  s->re++; return jump;
}

void bass_run(S *s, const P *p, const float *x, float *y, float *d, int n) { extern void bass_step(S *, const P *, const float *, float *, float *); for (int i = 0; i < n; i++) bass_step(s, p, x + 8 * i, y + 8 * i, d ? d + 4 * i : 0); }
void bass_init(S *s) { memset(s, 0, sizeof *s); s->age = 1000000; s->hc = -1; s->first = 1; s->t = s->nw = 10; s->top = -99; s->dBtop = -99; s->moved = s->free_ = 1; s->held = 1 << 28; s->hy = 1; s->hp = -99; s->fr = 6000; s->re = 0; s->cb = 0; s->pt = 1e9f; }

/* one step: eight samples in, eight out (eight samples late: the interpolation) */
void bass_step(S *s, const P *p, const float *x, float *out, float *dbg) {
  int k, i, h; float raw = 0;
  for (i = 0; i < 8; i++) { float v = x[i]; for (k = 0; k < 4; k++) v = bq(&p->in[k], s->si[k], v); if (i == 0) raw = v; }      /* the first of the eight is kept */
  raw = bq(&p->hp55, s->s55, raw);
#ifdef LEVEL
  track(s, fabsf(raw));
  float nz = mn(NPK * s->nf, NCAP);
  if (s->pkr > 0) nz = mn(nz, NREL * s->pkr);
  float want = s->pkr > 0 && s->pkr < P0 ? mn(GMAX, powf(P0 / s->pkr, 1.0f - BETA)) : 1;
  if (s->G == 0) s->G = 1; s->G += (want - s->G) * (want > s->G ? K(100) : K(5)); if (want == 1 && s->G < 1.01f) s->G = 1;
  s->isopen = s->p1 > nz ? 1 : (s->isopen && s->p1 > 0.72f * nz);
  raw *= s->G;
#endif
  float ar = fabsf(raw);
  /* the stroke */
  float u = raw * level(&s->ce, raw, p->comp), au = fabsf(u); s->q = follow(s->q, au, K(1), K(25)); s->sl = follow(s->sl, s->q, K(25), K(60)); int stroke = 0;
  if (s->left < 78 && s->q > 1.6f * s->sl && s->q > 0.01f) { s->left = 156; if (s->age > 300) { s->age = 0; stroke = 1; } }
  if (s->left) s->left--;
  if (s->age < 100000000) s->age++;
  float sec = s->age / FD, ms = sec * 1000;
  int restart = s->age == 61;
  /* the bank, its levels, its pitches */
  float am[NB];
  for (k = 0; k < NB; k++) { float r = raw, j = 0;
    for (i = 0; i < 2; i++) { float a = p->gr[k][i] * r - p->gi[k][i] * j + p->qr[k][i] * s->zr[k][i] - p->qi[k][i] * s->zi[k][i], b = p->gr[k][i] * j + p->gi[k][i] * r + p->qr[k][i] * s->zi[k][i] + p->qi[k][i] * s->zr[k][i]; s->zr[k][i] = r = a; s->zi[k][i] = j = b; }
    r *= 2; j *= 2; if (restart) s->br[k] = s->bi[k] = 0;
    float cr = r * s->lr[k] + j * s->li[k], ci = j * s->lr[k] - r * s->li[k]; if (s->n == 0) cr = ci = 0;
    s->br[k] += K(10) * (cr - s->br[k]); s->bi[k] += K(10) * (ci - s->bi[k]); s->lr[k] = r; s->li[k] = j; am[k] = s->as[k] += K(4) * (sqrtf(r * r + j * j) - s->as[k]);
  }
  if (s->n % 6 == 0) choose(s, p, am, ms);
  /* the level: the chosen band and its louder neighbour; the input's own until they have filled */
  float zr = 0, zi = 0; for (k = 0; k < NB; k++) { s->w[k] += K(5) * ((k == s->sel || k == s->nb) - s->w[k]); zr += s->w[k] * s->lr[k]; zi += s->w[k] * s->li[k]; }
  float zc = sqrtf(zr * zr + zi * zi), A = zc * level(&s->ce2, zc, p->comp);
#ifdef LEVEL
  if (nz > 3e-5f && !s->isopen && s->G > 1) A = 0;                                             /* brought up and nothing above the noise: shut */
  /* brought up and nothing but what stands still: shut, and muted. It holds on after the gain has gone back to 1 (the hum forgotten): the block
     has taken it for a note and would go on playing it */
  s->shut = s->st >= STILLN && (s->G > 1 || s->shut);
  if (s->shut) A = 0;
#endif
  s->ev = follow(s->ev, au, K(1), K(60)); s->e1 += K(1.2f) * (s->ev - s->e1); s->e2 += K(1.2f) * (s->e1 - s->e2); s->dk += K(1.2f) * (expf(-mx(sec - 0.05f, 0) * 20.0f) - s->dk);
  s->fl += K(1.2f) * (mx(s->e2 * p->fill * s->dk - A, 0) - s->fl); A += s->fl;
  /* the note */
  float shut, hold, lone, jump = turn(s, p->gain[0] > 0, stroke, &shut, &hold, &lone), f = 55.0f * exp2f(s->t / 12);
  s->ph += PI * f / FD; if (s->ph > PI) s->ph -= 2 * PI;
  s->off += PI * f * p->detune / FD; if (s->off > PI) s->off -= 2 * PI;
  /* steady */
  s->fr = hold > 0 ? 0 : s->fr < 100000 ? s->fr + 1 : s->fr; int nw = s->fr < 300; float c = hold > 0 || nw ? K(2) : K(15); s->u += c * (A - s->u); s->v += c * (s->u - s->v);
  if (hold > 0) s->y += (mn(s->v, s->y) - s->y) * K(2);
  else { s->gone = lone > 0 ? s->gone + 1 : 0; float D = 1 - K(250); if (s->gone > 180) s->y = mn(s->y * D, mx(s->v, s->y * D)); else s->y += (s->v - s->y) * (s->v > s->y ? nw ? K(2) : s->v > 1.584893f * s->y ? K(16) : K(1500) : 1); }
  /* how hard, how long ago */
  s->pk = follow(s->pk, ar, K(1), K(80));
  if (s->age == 180 && s->n) { s->ref = s->ref == 0 ? s->pk : s->ref + 0.25f * (s->pk - s->ref); s->cur = mn(1, mx(-1, dB((s->pk + 1e-6f) / (s->ref + 1e-6f)) / 8)); }
  s->hs += K(10) * (s->cur - s->hs);
  float fa = p->fv[3]; for (k = 2; k >= 0; k--) if (sec < p->ft[k + 1]) fa = p->fv[k] + (p->fv[k + 1] - p->fv[k]) * (sec - p->ft[k]) / (p->ft[k + 1] - p->ft[k]);
  s->f1 += K(3) * (fa - s->f1); s->f2 += K(3) * (s->f1 - s->f2); s->n1 += K(3) * (expf(-sec / 0.120f) - s->n1); s->n2 += K(3) * (s->n1 - s->n2);
  s->d1 += K(120) * (mn(sec / 1.2f, 1) - s->d1);
  s->r1 += K(3) * (mn(1, mx(0, (f / 2 - 41) / 41)) - s->r1); float r = 0.24f + 0.4f * s->r1;
  /* the hand */
  s->hl = follow(s->hl, ar, K(1), K(12)); float l = dB(s->hl + 1e-5f); s->hp = mx(l, s->hp - 40 / FD);
  float gh = lin(mx(-60, -3 * mx(0, s->hp - l - 8 - 30 * mn(1, mx(0, ms / 100 - 1))))); s->hy += (gh - s->hy) * (gh < s->hy ? K(3) : K(8)); s->hz += K(1) * (s->hy - s->hz);
  if (s->t > p->top) shut = 1;
#ifdef LEVEL
  if (s->shut) shut = 1;
#endif
  s->j1 += K(0.75f) * (jump - s->j1); s->j2 += K(0.75f) * (s->j1 - s->j2); s->s1 += K(1.5f) * (shut - s->s1); s->s2 += K(1.5f) * (s->s1 - s->s2); s->o1 += K(2) * (shut - s->o1); s->o2 += K(2) * (s->o1 - s->o2);
  float mute = (1 - 0.7f * s->j2) * (1 - 0.95f * mx(s->s2, s->o2));
  /* ten harmonics: two of their gains renewed at each step, so each every 0.8 ms */
  for (i = 0; i < 2; i++) { h = (s->n * 2 + i) % NH; s->g[h] = lin(p->lo[h] + p->dh[h] * r + (h < 2 ? 0 : p->sn[h] * s->n2 + p->touch * s->hs - p->die * (h - 1) * s->d1)); }
  float cr = cosf(s->ph), ci = sinf(s->ph), wr = cr, wi = ci, y = 0, er = 0, ei = 0, vr = 0, vi = 0;
  if (p->two > 0) { er = vr = cosf(s->ph + s->off); ei = vi = sinf(s->ph + s->off); }
  for (h = 0; h < NH; h++) { float o = wr * p->dc[h] - wi * p->ds[h];
    if (p->two > 0) { if (h) o += p->two * (vr * p->dc[h] - vi * p->ds[h]); float q = vr * er - vi * ei; vi = vr * ei + vi * er; vr = q; }
    y += s->g[h] * o; float q = wr * cr - wi * ci; wi = wr * ci + wi * cr; wr = q; }
  y *= s->y * s->hz * mute * p->body * lin(s->f2);
  for (k = 0; k < 3; k++) y = bq(&p->eq[k], s->seq[k], y);                          /* body and box, at 6 kHz */
  for (i = 0; i < 8; i++) { float v = s->y0 + (y - s->y0) * i * 0.125f; for (k = 0; k < 3; k++) v = bq(&p->out[k], s->so[k], v); out[i] = v; }
  s->y0 = y; s->n = s->n >= 59999 ? 30000 : s->n + 1;
  if (dbg) { dbg[0] = f; dbg[1] = sec; dbg[2] = s->y * s->hz; dbg[3] = mute; }
}
