/* Host test of the v6 doorbell-print cave: mocked IOLog and RGX page. Checks the doorbell store, one print with the format and
 * the cntpct/x20/x21/x22 arguments, and that registers/NZCV/sp come back unchanged. */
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
int main(void)
{
	memset(rgx, 0xee, sizeof(rgx));
	test_call(rgx);
	uint32_t kick; memcpy(&kick, rgx + 0xb00, 4);
	check("doorbell stored", kick, 0x11);
	check("iolog calls", iolog_n, 1);
	check("format", strcmp(iolog_log[0].fmt, "J81R k t=%lx a=%lx b=%lx c=%lx\n") == 0, 1);
	check("counter plausible", iolog_log[0].a[0] != 0, 1);
	check("x20", iolog_log[0].a[1], 0x2020);
	check("x21", iolog_log[0].a[2], 0x2121);
	check("x22", iolog_log[0].a[3], 0x2222);
	check("x0", test_regs[0], 0xa000);
	check("x8 R0", test_regs[8], (uint64_t)rgx);
	check("x9 displaced mov", test_regs[9], 0x11);
	for (int r = 10; r <= 17; r++) check("xr", test_regs[r], 0xa000 + (r - 10) + 0x10);
	check("x29", test_regs[18], 0xa029);
	check("x30", test_regs[19], 0xa030);
	check("nzcv", test_regs[20], 0xa0000000);
	check("sp restored", test_regs[21], test_entry_sp);
	if (fails) return 1;
	printf("PASS: doorbell stored once, one print with counter and x20-x22, registers/NZCV/sp restored (%u cave words)\n", (unsigned)(j81_agx3dkick_end - j81_agx3dkick_start));
	return 0;
}
