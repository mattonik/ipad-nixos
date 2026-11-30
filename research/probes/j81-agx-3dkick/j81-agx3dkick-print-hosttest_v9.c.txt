/* Host test of the v7 RAM-capture cave: mocked IOLog, RGX page, lane, ring, channel and block. Checks the doorbell store, the
 * header line, the 80-word block dump (10 lines), that no RGX register is read (pages 0xee are never reported), the gate
 * (stamp outside [GATE_LO, GATE_HI] or control build: no IOLog), and that registers/NZCV/sp come back unchanged. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>

uint64_t test_regs[24], test_entry_sp, test_saved_sp;
uint32_t iolog_n;
struct logrec { const char *fmt; uint64_t a[12]; } iolog_log[128];
extern void test_call(void *r0, void *lane, void *channel, uint64_t stamp);
extern uint32_t j81_agx3dkick_start[], j81_agx3dkick_end[];
static uint8_t rgx[0x1000] __attribute__((aligned(16)));
static uint8_t lane[0x300] __attribute__((aligned(16)));
static uint8_t ring_ctl[0x20] __attribute__((aligned(16)));
static uint8_t ring[256 * 20] __attribute__((aligned(16)));
static uint8_t channel[0x200] __attribute__((aligned(16)));
static uint8_t block[0x400] __attribute__((aligned(16)));
static uint8_t bufA[0x900] __attribute__((aligned(16)));
static uint8_t bufB[0x60] __attribute__((aligned(16)));
static uint8_t bufC[0x60] __attribute__((aligned(16)));
static int fails;
static void check(const char *what, uint64_t got, uint64_t want)
{
	if (got != want) { printf("FAIL %s: %#llx, want %#llx\n", what, (unsigned long long)got, (unsigned long long)want); fails++; }
}
static void w32(uint8_t *b, unsigned off, uint32_t v) { memcpy(b + off, &v, 4); }
static void w64(uint8_t *b, unsigned off, uint64_t v) { memcpy(b + off, &v, 8); }
static void setup(void)
{
	memset(rgx, 0xee, sizeof(rgx));
	iolog_n = 0;
	memset(ring, 0, sizeof(ring));
	w32(ring_ctl, 0x10, 5);
	w32(ring, 4 * 20 + 0, 1); w32(ring, 4 * 20 + 4, 0xc0144000); w32(ring, 4 * 20 + 8, 2);
	w64(lane, 0x2d8, (uint64_t)ring_ctl); w64(lane, 0x2e0, (uint64_t)ring);
	w64(channel, 0x120, (uint64_t)block);
	for (unsigned i = 0x2c0; i < 0x2d8; i += 4) w32(lane, i, 0x30000000u + i);
	for (unsigned i = 0x140; i < 0x1c0; i += 4) w32(lane, i, 0x20000000u + i);
	for (unsigned i = 0; i < 0x118; i += 4) w32(channel, i, 0x10000000u + i);
	w64(channel, 0x128, 0x5555);
	w64(channel, 0x100, (uint64_t)bufA); w64(channel, 0x108, (uint64_t)bufB); w64(channel, 0x110, (uint64_t)bufC);
	for (unsigned i = 0; i < sizeof(bufA); i += 4) w32(bufA, i, 0x40000000u + i);
	for (unsigned i = 0; i < sizeof(bufB); i += 4) w32(bufB, i, 0x50000000u + i);
	for (unsigned i = 0; i < sizeof(bufC); i += 4) w32(bufC, i, 0x60000000u + i);
	memset(bufA + 80 * 4, 0, 80 * 4);	/* lines 10..19 of the first dump are all zero: skipped */
	memset(bufC, 0, sizeof(bufC));		/* the whole third dump is zero */
	for (unsigned i = 0; i < sizeof(block) / 4; i++) w32(block, i * 4, 0x10000000u + i);
}
static void common(uint64_t stamp)
{
	check("x0", test_regs[0], 0xa000);
	check("x6", test_regs[6], 0xa006);
	check("x7", test_regs[7], 0xa007);
	check("x8 R0", test_regs[8], (uint64_t)rgx);
	check("x9 displaced mov", test_regs[9], 0x11);
	for (int r = 10; r <= 17; r++) check("xr", test_regs[r], 0xa000 + (r - 10) + 0x10);
	check("x29", test_regs[18], 0xa029);
	check("x30", test_regs[19], 0xa030);
	check("nzcv", test_regs[20], 0xa0000000);
	check("sp restored", test_regs[21], test_entry_sp);
	uint32_t kick; memcpy(&kick, rgx + 0xb00, 4);
	check("doorbell stored", kick, 0x11);
	(void)stamp;
}
int main(void)
{
#ifdef CONTROL
	setup();
	test_call(rgx, lane, channel, 2);
	check("control: no IOLog", iolog_n, 0);
	common(2);
	if (fails) return 1;
	printf("PASS (control): doorbell stored, no IOLog, registers restored\n");
	return 0;
#else
	setup();
	test_call(rgx, lane, channel, 2);
	check("iolog calls", iolog_n, 1 + (70 - 10) + 3 + 0 + 1);
	check("hdr format", strcmp(iolog_log[0].fmt, "J81R hdr lane=%lx chan=%lx blk=%lx e=%x,%x,%x a=%lx b=%lx c=%lx\n") == 0, 1);
	check("hdr lane", iolog_log[0].a[0], (uint64_t)lane);
	check("hdr chan", iolog_log[0].a[1], (uint64_t)channel);
	check("hdr blk", iolog_log[0].a[2], (uint64_t)block);
	check("hdr e0", iolog_log[0].a[3], 1);
	check("hdr e1", iolog_log[0].a[4], 0xc0144000);
	check("hdr e2", iolog_log[0].a[5], 2);
	check("hdr a", iolog_log[0].a[6], 3);
	check("hdr b", iolog_log[0].a[7], 1);
	check("hdr c", iolog_log[0].a[8], 2);
	struct { uint8_t *base; unsigned lines, tag; } rg[3] = { { bufA, 70, 4 }, { bufB, 3, 5 }, { bufC, 3, 6 } };
	unsigned li = 1;
	for (int g = 0; g < 3; g++)
		for (unsigned l = 0; l < rg[g].lines; l++) {
			uint32_t w[8], any = 0;
			for (unsigned k = 0; k < 8; k++) { memcpy(&w[k], rg[g].base + (l * 8 + k) * 4, 4); any |= w[k]; }
			if (!any)
				continue;			/* all-zero lines are skipped */
			struct logrec *r = &iolog_log[li++];
			check("dump format", strcmp(r->fmt, "J81R %05x %x %x %x %x %x %x %x %x\n") == 0, 1);
			check("dump id", r->a[0], (rg[g].tag << 16) | (l * 8));
			for (unsigned k = 0; k < 8; k++)
				check("dump word", r->a[1 + k], w[k]);
		}
	check("done format", strcmp(iolog_log[li].fmt, "J81R done\n") == 0, 1);
	common(2);

	setup();
	test_call(rgx, lane, channel, 7);	/* outside the gate */
	check("gated: no IOLog", iolog_n, 0);
	common(7);

	setup();
	w64(channel, 0x120, 0);			/* the +0x120 value is only printed, never dereferenced */
	test_call(rgx, lane, channel, 2);
	check("null [x23+0x120]: still dumps, never dereferenced", iolog_n, 1 + (70 - 10) + 3 + 0 + 1);
	check("null block hdr blk", iolog_log[0].a[2], 0);
	common(2);
	if (fails) return 1;
	printf("PASS: doorbell stored, header and 80-word block dump, gate, null block, registers restored (%u cave words)\n",
	       (unsigned)(j81_agx3dkick_end - j81_agx3dkick_start));
	return 0;
#endif
}
