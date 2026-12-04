// SPDX-License-Identifier: GPL-2.0-only OR MIT
/*
 * touchcube (2026-12-04): the touch-driven cube for the J81 KMS demo. Freestanding (no libc), with FPU use allowed (the GPU runner is built
 * without it). It reads every /dev/input/event* node without blocking: the touchscreen (ABS_MT_* slot protocol) turns one finger's drag into a
 * rotation with inertia and two fingers' pinch into a zoom; the Home button (KEY_HOMEPAGE) quits. Every 4 ms it writes the cube's 36-vertex
 * table (the same 1152-byte layout as j81_cube.py's frame(): x, y, z, u, v + 3 pad floats per vertex, NDC with the perspective divide done here)
 * and a u32 quit flag to LIVE (default /tmp/cube.vtx), which `a8-gpu-drm kms FILE N LIVE` reads before every frame.
 * usage: touchcube [LIVE]
 */
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef long long s64;
typedef unsigned long long u64;

static long sys6(long n, long a, long b, long c, long d, long e, long f)
{
	register long x8 __asm__("x8") = n;
	register long x0 __asm__("x0") = a;
	register long x1 __asm__("x1") = b;
	register long x2 __asm__("x2") = c;
	register long x3 __asm__("x3") = d;
	register long x4 __asm__("x4") = e;
	register long x5 __asm__("x5") = f;

	__asm__ volatile("svc 0" : "+r"(x0) : "r"(x8), "r"(x1), "r"(x2), "r"(x3), "r"(x4), "r"(x5) : "memory");
	return x0;
}
#define SYS_openat 56
#define SYS_close 57
#define SYS_read 63
#define SYS_write 64
#define SYS_pwrite64 68
#define SYS_nanosleep 101
#define SYS_exit_group 94
#define AT_FDCWD (-100)
#define O_RDWR 2
#define O_NONBLOCK 04000
#define O_CREAT 0100
#define O_TRUNC 01000

static void puts_(const char *s)
{
	long n = 0;

	while (s[n])
		n++;
	sys6(SYS_write, 1, (long)s, n, 0, 0, 0);
}

static float fsin(float x)
{
	const float pi = 3.14159265f, tp = 6.28318531f;

	x -= tp * (float)(int)(x / tp);
	if (x > pi)
		x -= tp;
	if (x < -pi)
		x += tp;
	/* fold to [-pi/2, pi/2] */
	if (x > pi / 2)
		x = pi - x;
	if (x < -pi / 2)
		x = -pi - x;
	{
		float x2 = x * x;

		return x * (1.0f - x2 / 6.0f * (1.0f - x2 / 20.0f * (1.0f - x2 / 42.0f * (1.0f - x2 / 72.0f))));
	}
}
static float fsqrt_(float x)
{
	float r;

	__asm__("fsqrt %s0, %s1" : "=w"(r) : "w"(x));
	return r;
}
static float fcos(float x) { return fsin(x + 1.57079633f); }

struct ev { s64 sec, usec; u16 type, code; int value; };

static const float FACES[6][3][3] = {
	{ { 1, 0, 0 }, { 0, 1, 0 }, { 0, 0, 1 } }, { { -1, 0, 0 }, { 0, 0, 1 }, { 0, 1, 0 } },
	{ { 0, 1, 0 }, { 0, 0, 1 }, { 1, 0, 0 } }, { { 0, -1, 0 }, { 1, 0, 0 }, { 0, 0, 1 } },
	{ { 0, 0, 1 }, { 1, 0, 0 }, { 0, 1, 0 } }, { { 0, 0, -1 }, { 0, 1, 0 }, { 1, 0, 0 } },
};

static void make_table(float *out, float ay, float ax, float s)
{
	const float W = 1536.0f, H = 2048.0f, sx = W / 2, sy = H / 2, F = 1.55f * sx;
	float cay = fcos(ay), say = fsin(ay), cax = fcos(ax), sax = fsin(ax);
	int f, t, k = 0;
	static const int quad_idx[6] = { 0, 1, 2, 0, 2, 3 };
	static const int qu[4] = { 0, 1, 1, 0 }, qv[4] = { 0, 0, 1, 1 };

	for (f = 0; f < 6; f++)
		for (t = 0; t < 6; t++) {
			int q = quad_idx[t], i;
			float p[3], u = (float)qu[q], v = (float)qv[q], x, y, z, Z, zn;

			for (i = 0; i < 3; i++)
				p[i] = s * (FACES[f][0][i] + (2 * u - 1) * FACES[f][1][i] + (2 * v - 1) * FACES[f][2][i]);
			x = p[0] * cay + p[2] * say;
			z = -p[0] * say + p[2] * cay;
			y = p[1] * cax - z * sax;
			z = p[1] * sax + z * cax;
			Z = z + 4.0f;
			zn = (Z - 2.2f) / 3.6f;
			if (zn < 0.02f)
				zn = 0.02f;
			if (zn > 0.98f)
				zn = 0.98f;
			out[8 * k + 0] = F * x / Z / sx;
			out[8 * k + 1] = F * y / Z / sy;
			out[8 * k + 2] = zn;
			out[8 * k + 3] = u;
			out[8 * k + 4] = v;
			out[8 * k + 5] = out[8 * k + 6] = out[8 * k + 7] = 0.0f;
			k++;
		}
}

#define MAXEV 8
int main_(int argc, char **argv)
{
	const char *live = argc > 1 ? argv[1] : "/tmp/cube.vtx";
	static const char *const names[MAXEV] = { "/dev/input/event0", "/dev/input/event1", "/dev/input/event2", "/dev/input/event3",
						  "/dev/input/event4", "/dev/input/event5", "/dev/input/event6", "/dev/input/event7" };
	int evfd[MAXEV], i, lf, nopen = 0, slot = 0, quit = 0;
	int act[2] = { 0, 0 }, px[2] = { 0, 0 }, py[2] = { 0, 0 }, lx[2] = { 0, 0 }, ly[2] = { 0, 0 };
	float ay = 0.0f, ax = 0.4f, vy = 0.35f, vx = 0.0f, scale = 0.8f, lastdist = 0.0f;
	static float tab[290];	/* 1152 bytes of table + the u32 quit flag */
	const float k_rot = 0.0055f, dt = 0.004f;
	struct { long s, ns; } nap = { 0, 4000000 };

	for (i = 0; i < MAXEV; i++) {
		evfd[i] = (int)sys6(SYS_openat, AT_FDCWD, (long)names[i], O_RDWR | O_NONBLOCK, 0, 0, 0);
		if (evfd[i] >= 0)
			nopen++;
	}
	lf = (int)sys6(SYS_openat, AT_FDCWD, (long)live, O_RDWR | O_CREAT | O_TRUNC, 0644, 0, 0);
	if (lf < 0 || !nopen) {
		puts_("touchcube: cannot open the live file or any input node\n");
		return 1;
	}
	puts_("touchcube: running; Home button quits\n");
	while (!quit) {
		int moved = 0, nfing, a;
		float drag_dx = 0.0f, drag_dy = 0.0f;

		for (i = 0; i < MAXEV; i++) {
			struct ev e;

			if (evfd[i] < 0)
				continue;
			while (sys6(SYS_read, evfd[i], (long)&e, sizeof(e), 0, 0, 0) == (long)sizeof(e)) {
				if (e.type == 3) {		/* EV_ABS */
					if (e.code == 0x2f)
						slot = e.value > 1 ? 1 : e.value < 0 ? 0 : e.value;
					else if (e.code == 0x39)
						act[slot] = e.value >= 0 ? (lx[slot] = ly[slot] = -1, 1) : 0;
					else if (e.code == 0x35)
						px[slot] = e.value;
					else if (e.code == 0x36)
						py[slot] = e.value;
				} else if (e.type == 1 && e.code == 172 && e.value == 1) {	/* KEY_HOMEPAGE */
					quit = 1;
				} else if (e.type == 0 && e.code == 0) {			/* SYN_REPORT */
					moved = 1;
				}
			}
		}
		nfing = act[0] + act[1];
		if (nfing == 1 && !moved) {
			vx *= 0.97f;	/* a resting finger holds the cube still */
			vy *= 0.97f;
		} else if (nfing == 1) {
			a = act[0] ? 0 : 1;
			if (lx[a] >= 0) {
				drag_dx = (float)(px[a] - lx[a]);
				drag_dy = (float)(py[a] - ly[a]);
			}
			lx[a] = px[a];
			ly[a] = py[a];
			ay -= drag_dx * k_rot;
			ax += drag_dy * k_rot;
			/* inertia follows the finger's speed (the reports come at about 100 Hz) */
			vy = 0.7f * vy + 0.3f * (-drag_dx * k_rot / 0.01f);
			vx = 0.7f * vx + 0.3f * (drag_dy * k_rot / 0.01f);
			lastdist = 0.0f;
		} else if (nfing == 2) {
			float dx = (float)(px[0] - px[1]), dy = (float)(py[0] - py[1]), d = fsqrt_(dx * dx + dy * dy);

			if (moved && lastdist > 20.0f && d > 20.0f) {
				scale *= d / lastdist;
				if (scale < 0.3f)
					scale = 0.3f;
				if (scale > 1.25f)
					scale = 1.25f;
			}
			if (moved)
				lastdist = d;
			vx = vy = 0.0f;
		} else {
			/* free spin: inertia decays towards a slow drift */
			ay += vy * dt;
			ax += vx * dt;
			vx *= 0.995f;
			vy = 0.995f * vy + 0.005f * 0.35f;
			lastdist = 0.0f;
		}
		make_table(tab, ay, ax, scale);
		((u32 *)tab)[288] = quit ? 1 : 0;
		sys6(SYS_pwrite64, lf, (long)tab, 1152 + 4, 0, 0, 0);
		sys6(SYS_nanosleep, (long)&nap, 0, 0, 0, 0, 0);
	}
	puts_("touchcube: Home pressed, quitting\n");
	return 0;
}

void _start_c(long *sp)
{
	int argc = (int)sp[0];
	char **argv = (char **)(sp + 1);

	sys6(SYS_exit_group, main_(argc, argv), 0, 0, 0, 0, 0);
	for (;;)
		;
}
__asm__(".global _start\n_start:\n mov x0, sp\n bl _start_c\n");
