// The same four calculations as rust/src/bin/languages.rs. Build with -O3 and -DSIDE='"name"'.
#include <algorithm>
#include <cmath>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <vector>
#define W 4800
#define H 2700
#define NP 200000
#define NV 2000
#define ND 5000000
static uint64_t s = 88172645463325252ULL;
static double rnd(void) {
  s ^= s << 13;
  s ^= s >> 7;
  s ^= s << 17;
  return (double)(s >> 11) / 9007199254740992.0;
}
static double now(void) {
  struct timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return t.tv_sec * 1e3 + t.tv_nsec / 1e6;
}
static void slope(const float *z, float *o) {
  for (size_t y = 1; y < H - 1; y++)
    for (size_t x = 1; x < W - 1; x++) {
      const float *a = z + (y - 1) * W + x, *b = z + y * W + x, *c = z + (y + 1) * W + x;
      float gx = ((a[1] + 2 * b[1] + c[1]) - (a[-1] + 2 * b[-1] + c[-1])) / 240.0f;
      float gy = ((c[-1] + 2 * c[0] + c[1]) - (a[-1] + 2 * a[0] + a[1])) / 240.0f;
      o[y * W + x] = sqrtf(gx * gx + gy * gy);
    }
}
static int inside(const double *px, const double *py, size_t n, double x, double y) {
  int in = 0;
  for (size_t i = 0, j = n - 1; i < n; j = i++)
    if ((py[i] > y) != (py[j] > y) && x < (px[j] - px[i]) * (y - py[i]) / (py[j] - py[i]) + px[i])
      in = !in;
  return in;
}
static double hav(double a, double b, double c, double d) {
  double r = M_PI / 180, p = sin((c - a) * r / 2), q = sin((d - b) * r / 2);
  return 2 * 6371008.8 * asin(sqrt(p * p + cos(a * r) * cos(c * r) * q * q));
}
static int cmp(const void *a, const void *b) {
  double x = *(const double *)a, y = *(const double *)b;
  return (x > y) - (x < y);
}

// Times `body` seven times and prints one row, like python/common.py and rust/src/lib.rs.
#define RUN(name, setup, body, chk)                                                                \
  {                                                                                                \
    double t[7];                                                                                   \
    for (int k = 0; k < 7; k++) {                                                                  \
      setup;                                                                                       \
      double t0 = now();                                                                           \
      body;                                                                                        \
      t[k] = (now() - t0) / 1e3;                                                                   \
    }                                                                                              \
    qsort(t, 7, 8, cmp);                                                                           \
    printf("%s\t%s\t1\t%.6f\t%.6f\t%.6f\t7\t%.6f\n", name, SIDE, t[3], t[0], t[6],      \
           (double)(chk));                                                                         \
  }

int main(void) {
  float *z = (float *)malloc(4L * W * H), *o = (float *)calloc(W * H, 4);
  for (size_t i = 0; i < (size_t)W * H; i++)
    z[i] = (float)(rnd() * 100);
  double *vx = (double *)malloc(8 * NV), *vy = (double *)malloc(8 * NV);
  for (int i = 0; i < NV; i++) {
    double a = 2 * M_PI * i / NV, r = 50 + 40 * rnd();
    vx[i] = r * cos(a);
    vy[i] = r * sin(a);
  }
  double *x = (double *)malloc(8L * ND), *y = (double *)malloc(8L * ND),
         *u = (double *)malloc(8L * ND), *v = (double *)malloc(8L * ND),
         *w = (double *)malloc(8L * ND);
  for (size_t i = 0; i < ND; i++) {
    x[i] = rnd() * 180 - 90;
    y[i] = rnd() * 360 - 180;
    u[i] = rnd() * 180 - 90;
    v[i] = rnd() * 360 - 180;
  }
  double sum = 0;
  long cnt = 0;
  RUN("slope", , slope(z, o), ({
        double q = 0;
        for (size_t i = 0; i < (size_t)W * H; i++)
          q += o[i];
        q;
      }))
  RUN("point_in_polygon", cnt = 0,
      for (int i = 0; i < NP; i++) cnt += inside(vx, vy, NV, x[i], y[i] / 2), cnt)
  RUN("haversine", sum = 0, for (size_t i = 0; i < ND; i++) sum += hav(x[i], y[i], u[i], v[i]), sum)
  RUN("sort", for (size_t i = 0; i < ND; i++) w[i] = x[i], std::sort(w, w + ND), w[ND / 2])
  return 0;
}
