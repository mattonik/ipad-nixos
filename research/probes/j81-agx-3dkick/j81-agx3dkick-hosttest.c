/* Host test of the stage 1 cave (j81_agx3dkick_shell.S built with -DJ81_AGX3DKICK_HOSTTEST). Fake RGX page, lane,
 * ring and channel objects at the kext's offsets; checks every register of the documented layout, the ring index
 * wrap, the null-block path and that x19-x23 reach the "panic" unchanged. Mocked memory only: it says nothing about
 * the real kernel objects, MMIO side effects or the panic report format. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>

uint64_t test_regs[24];
extern void test_call(void *r0, void *lane, void *channel);
extern uint32_t j81_agx3dkick_start[], j81_agx3dkick_end[];

static uint8_t rgx[0x1000] __attribute__((aligned(16)));
static uint8_t lane[0x300] __attribute__((aligned(16)));
static uint8_t ring_ctl[0x20] __attribute__((aligned(16)));
static uint8_t ring[256 * 20] __attribute__((aligned(16)));
static uint8_t channel[0x200] __attribute__((aligned(16)));
static uint8_t block[0x300] __attribute__((aligned(16)));

static void w32(uint8_t *b, unsigned off, uint32_t v) { memcpy(b + off, &v, 4); }
static void w64(uint8_t *b, unsigned off, uint64_t v) { memcpy(b + off, &v, 8); }

static int fails;
static void check(const char *what, uint64_t got, uint64_t want)
{
	if (got != want) {
		printf("FAIL %s: %#llx, want %#llx\n", what, (unsigned long long)got, (unsigned long long)want);
		fails++;
	}
}

static void setup(unsigned producer, int with_block)
{
	memset(rgx, 0xee, sizeof(rgx));			/* anything the cave must not report */
	w32(rgx, 0x000, 0x0aa2a2aa); w32(rgx, 0x004, 0x8a2a8000);
	w32(rgx, 0x008, 0x00600000); w32(rgx, 0x00c, 0x00000000);
	w32(rgx, 0x3c8, 0x0000007f); w32(rgx, 0x130, 0x00004000);
	memset(ring, 0, sizeof(ring));
	w32(ring_ctl, 0x10, producer);
	unsigned idx = (producer - 1) & 0xff;
	w32(ring, idx * 20 + 0, 1); w32(ring, idx * 20 + 4, 0xc0144000); w32(ring, idx * 20 + 8, 0x2222);
	w64(lane, 0x2d8, (uint64_t)ring_ctl); w64(lane, 0x2e0, (uint64_t)ring);
	w64(channel, 0x120, with_block ? (uint64_t)block : 0);
	w32(block, 0x140, 0x140140); w32(block, 0x200, 0xc0144300); w32(block, 0x204, 0xc0144400);
	w32(block, 0x208, 0x208208); w32(block, 0x20c, 0x20c20c);
}

static void common(unsigned producer)
{
	check("x0 CLK_CTRL lo", test_regs[0], 0x0aa2a2aa);
	check("x1 CLK_CTRL hi", test_regs[1], 0x8a2a8000);
	check("x2 CLK_STATUS lo", test_regs[2], 0x00600000);
	check("x3 CLK_STATUS hi", test_regs[3], 0);
	check("x4 SIDEKICK_IDLE", test_regs[4], 0x7f);
	check("x5 EVENT_STATUS", test_regs[5], 0x4000);
	check("x7 entry word 1", test_regs[7], 0xc0144000);
	check("x8 R0", test_regs[8], (uint64_t)rgx);
	check("x9 entry index", test_regs[9], (producer - 1) & 0xff);
	check("x10 entry word 0", test_regs[10], 1);
	check("x11 entry word 2", test_regs[11], 0x2222);
	check("x17 marker", test_regs[17], 0x3d00);
	check("x19 lane", test_regs[19], (uint64_t)lane);
	check("x20", test_regs[20], 0x2020);
	check("x21", test_regs[21], 0x2121);
	check("x22", test_regs[22], 0x2222);
	check("x23 channel", test_regs[23], (uint64_t)channel);
}

int main(void)
{
	setup(5, 1);
	test_call(rgx, lane, channel);
	common(5);
	check("x6 block", test_regs[6], (uint64_t)block);
	check("x12 block+0x140", test_regs[12], 0x140140);
	check("x13 block+0x200", test_regs[13], 0xc0144300);
	check("x14 block+0x204", test_regs[14], 0xc0144400);
	check("x15 block+0x208", test_regs[15], 0x208208);
	check("x16 block+0x20c", test_regs[16], 0x20c20c);

	setup(0, 1);				/* producer wrapped to 0: the entry just written is index 255 */
	test_call(rgx, lane, channel);
	common(0);

	setup(7, 0);				/* no block: the five block words stay 0, nothing is dereferenced */
	test_call(rgx, lane, channel);
	common(7);
	check("x6 null block", test_regs[6], 0);
	for (int i = 12; i <= 16; i++)
		check("null-block word", test_regs[i], 0);

	if (fails)
		return 1;
	printf("PASS: register layout, ring wrap, null block and x19-x23 preserved (%u cave words)\n",
	       (unsigned)(j81_agx3dkick_end - j81_agx3dkick_start));
	return 0;
}
