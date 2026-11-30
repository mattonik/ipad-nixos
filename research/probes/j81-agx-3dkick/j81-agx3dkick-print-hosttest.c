/* Host test of the printing cave (j81_agx3dkick_print.S built with -DJ81_AGX3DKICK_HOSTTEST). Mocked IOLog and RGX
 * page: checks the print order and arguments, the six values, that x0-x17/x29/x30/NZCV/sp come back unchanged, and that
 * the displaced `mov w9, #0x11` ran before the branch back. Mocked memory only: it says nothing about the real IOLog,
 * the kernel context the cave runs in, or what a read of a gated RGX register does. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>

uint64_t test_regs[24], test_entry_sp, test_saved_sp;
uint32_t iolog_n;
struct logrec { const char *fmt; uint64_t a[6]; } iolog_log[32];
extern void test_call(void *r0);
extern uint32_t j81_agx3dkick_start[], j81_agx3dkick_end[];

static uint8_t rgx[0x1000] __attribute__((aligned(16)));
static int fails;
static void check(const char *what, uint64_t got, uint64_t want)
{
	if (got != want) { printf("FAIL %s: %#llx, want %#llx\n", what, (unsigned long long)got, (unsigned long long)want); fails++; }
}
static void w32(unsigned off, uint32_t v) { memcpy(rgx + off, &v, 4); }

int main(void)
{
	memset(rgx, 0xee, sizeof(rgx));
	w32(0x000, 0x11111111); w32(0x004, 0x22222222); w32(0x008, 0x33333333); w32(0x00c, 0x44444444);
	w32(0x3c8, 0x55555555); w32(0x130, 0x66666666); w32(0x20, 0x20202020);
	test_call(rgx);

	check("iolog calls", iolog_n, 3 + 14);
	check("kick format", strcmp(iolog_log[1].fmt, "J81R kicked\n") == 0, 1);
	uint32_t kick; memcpy(&kick, rgx + 0xb00, 4);
	check("doorbell stored", kick, 0x11);
	check("pre0 format", strcmp(iolog_log[0].fmt, "J81R pre %u\n") == 0, 1);
	check("pre0 index", iolog_log[0].a[0], 0);
	check("par format", strcmp(iolog_log[2].fmt, "J81R r0 %lx par %lx\n") == 0, 1);
	check("par R0", iolog_log[2].a[0], (uint64_t)rgx);
	check("par value", iolog_log[2].a[1], 0xfeed);
	static const unsigned offs[7] = { 0x20, 0x130, 0x3c8, 0x8, 0xc, 0x4, 0x0 };
	static const uint32_t vals[7] = { 0x20202020, 0x66666666, 0x55555555, 0x33333333, 0x44444444, 0x22222222, 0x11111111 };
	for (unsigned k = 0; k < 7; k++) {
		struct logrec *rd = &iolog_log[3 + 2 * k], *v = &iolog_log[4 + 2 * k];
		check("rd format", strcmp(rd->fmt, "J81R rd %u +%x\n") == 0, 1);
		check("rd index", rd->a[0], k + 1);
		check("rd offset", rd->a[1], offs[k]);
		check("val format", strcmp(v->fmt, "J81R = %x\n") == 0, 1);
		check("val", v->a[0], vals[k]);
	}

	check("x0", test_regs[0], 0xa000);
	check("x1", test_regs[1], 0xa001);
	check("x2", test_regs[2], 0xa002);
	check("x3", test_regs[3], 0xa003);
	check("x4", test_regs[4], 0xa004);
	check("x5", test_regs[5], 0xa005);
	check("x6", test_regs[6], 0xa006);
	check("x7", test_regs[7], 0xa007);
	check("x8 R0", test_regs[8], (uint64_t)rgx);
	check("x9 displaced mov", test_regs[9], 0x11);
	for (int r = 10; r <= 17; r++)
		check("xr", test_regs[r], 0xa000 + ((r >= 10) ? (r - 10) + 0x10 : r));
	check("x29", test_regs[18], 0xa029);
	check("x30", test_regs[19], 0xa030);
	check("nzcv", test_regs[20], 0xa0000000);
	check("sp restored", test_regs[21], test_entry_sp);
	if (fails)
		return 1;
	printf("PASS: print order, six values, registers/NZCV/sp restored, displaced mov executed (%u cave words)\n",
	       (unsigned)(j81_agx3dkick_end - j81_agx3dkick_start));
	return 0;
}
