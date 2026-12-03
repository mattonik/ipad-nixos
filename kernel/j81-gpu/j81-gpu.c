// SPDX-License-Identifier: GPL-2.0-only
/*
 * J81 (iPad Air 2, A8X) GPU bring-up driver, step 1: power the GPU, open its bus, read its identity. TEST ONLY.
 *
 * Everything the research runs did with userspace tools plus a one-shot module is done here, in order, each step
 * triggered separately through sysfs so a supervisor can watchdog-feed between steps:
 *
 *   precheck   reads only: dwi on (0xff), GFX off, PLL/MCC/MiscACG/TVM words at their expected Linux values
 *   pmgr       guarded stores (old value checked, readback checked): PLL1 +8 (optional), PLL4 +8, MCC bank bit 31
 *              (5 words), MiscACG, SoC TVM
 *   activate   one runtime-PM get on the GFX power domain (held until reboot)
 *   batch      66 bridge stores, GPC state 1 request + poll, page-5 sample, then the identity reads
 *              (CORE_REVISION +0x20, CORE_ID +0x18, +0x24), all in one irq-off kernel batch
 *
 * After `batch`, `peek` reads allow-listed registers of the first RGX page (step 2: read-only survey), and `meta` reads
 * allow-listed registers of the META firmware processor through its slave port (step 3a: MSLVCTRL0 address select + MSLVDATAX,
 * the sequence of the upstream PowerVR driver pvr_meta_cr_read32; bounded polls, no unbounded wait).
 *
 * Evidence: research/2026-11-22-j81-dwi-always-on-result.md (identical sequence from userspace tools),
 * research/2026-11-22-j81-ablation-a1-id-result.md (PLL1 not needed for the identity reads).
 * Requires dwi kept on (DT apple,always-on on ps_dwi, patch 0125). A hang resets the iPad via the supervisor's watchdog.
 *
 * Mappings are non-posted (ioremap_np) like Apple's and the earlier modules, all made at load before any access.
 */
#include <linux/atomic.h>
#include <linux/delay.h>
#include <linux/dma-mapping.h>
#include <linux/device.h>
#include <linux/io.h>
#include <linux/irqflags.h>
#include <linux/mm.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>
#include <linux/pm_domain.h>
#include <linux/pm_runtime.h>
#include <linux/slab.h>
#include <linux/string.h>
#include <linux/timekeeping.h>
#include <linux/vmalloc.h>

#include "gfx-bridge-plan.h"
#include "fb_breadcrumb.h"

#define GFX_NODE "/soc/power-management@20e000000/power-controller@20320"
#define PMGR_BASE 0x20e000000ULL
#define PMGR_SIZE 0x40000
#define GPC_BASE 0x201e00000ULL
#define GPC_SIZE 0x21000	/* request 13: was 0x11000, which never mapped +0x20000 (every override access hit stray memory) */
#define GPC_STATE 0x1000
#define GPC_MASK 0x10000
#define CORE_BASE 0x201000000ULL
#define CORE_SIZE 0x4000
#define BRIDGE_SIZE 0x81000
#define POLL_LIMIT 1000
#define POLL_DELAY_US 10

/* PMGR word offsets (from 0x20e000000). */
#define PM_PLL1 0x1008
#define PM_PLL4 0x4008
#define PM_PAGE5_4 0x5004
#define PM_DWI 0x20120
#define PM_GFX_PS 0x20320
#define PM_VM 0x23000
#define PM_GFX_VID 0x2300c
#define PM_TVM 0x2d000
#define PM_TVM_STATUS 0x2d100
#define PM_MISCACG 0x32000

static const struct { u32 off, old; } mcc_words[5] = {
	{ 0x22000, 0x00000000 }, { 0x22090, 0x09070300 }, { 0x220a0, 0x09040300 },
	{ 0x220b0, 0x09060300 }, { 0x22130, 0x09040300 },
};
#define MCC_BANK_BIT BIT(31)
#define MCC_CMP_MASK 0xbfffffffU /* bit 30 may change by itself */

static const u64 bridge_base[2] = { 0x201f00000ULL, 0x201f80000ULL };

/* Registers `peek` may read: first page of the RGX core (offsets from CORE_BASE), names from the upstream PowerVR headers. */
static const struct { u32 off; const char *name; } peek_list[] = {
	{ 0x0000, "CLK_CTRL_lo" }, { 0x0004, "CLK_CTRL_hi" }, { 0x0008, "CLK_STATUS_lo" }, { 0x000c, "CLK_STATUS_hi" },
	{ 0x0018, "CORE_ID" }, { 0x0020, "CORE_REVISION" }, { 0x0028, "DESIGNER_REV_FIELD1" },
	{ 0x0030, "DESIGNER_REV_FIELD2" }, { 0x0040, "CHANGESET_NUMBER" },
	{ 0x0100, "SOFT_RESET_lo" }, { 0x0104, "SOFT_RESET_hi" }, { 0x0130, "EVENT_STATUS_lo" },
	{ 0x0160, "TIMER_lo" }, { 0x03c8, "SIDEKICK_IDLE_lo" }, { 0x08f8, "MARS_IDLE_lo" },
	{ 0x0a10, "META_SP_MSLVCTRL0" }, { 0x0a18, "META_SP_MSLVCTRL1" },
	/* Post-research reads (packet 5/7 result): stock boot registers; read-only. */
	{ 0x0ac8, "META_SP_MSLVIRQSTATUS" }, { 0x0bf8, "META_BOOT_lo" }, { 0x0bfc, "META_BOOT_hi" },
	{ 0x1200, "BIF_CAT_BASE0_lo" }, { 0x1204, "BIF_CAT_BASE0_hi" }, { 0x1288, "BIF_FAULT_1288" },
	{ 0x1290, "BIF_IRQ_1290" }, { 0x12a8, "BIF_CTRL" }, { 0x12b0, "BIF_FAULT_STATUS_12b0" },
	{ 0x1340, "REG_1340" },
	{ 0x3800, "SLC_CTRL_MISC_lo" }, { 0x3804, "SLC_CTRL_MISC_hi" }, { 0x3808, "SLC_REG_3808" },
	{ 0x3898, "SLC_IDLE" },
};

/* META register addresses `meta` may read (META address space; names from the upstream PowerVR headers). */
static const struct { u32 addr; const char *name; } meta_list[] = {
	{ 0x04831000, "META_CORE_ID" }, { 0x04800000, "T0ENABLE" }, { 0x04800010, "T0STATUS" },
	{ 0x04801000, "T1ENABLE" }, { 0x04801010, "T1STATUS" }, { 0x048000b0, "TXCLKCTRL" },
	{ 0x048000e8, "T0PRIVEXT" }, { 0x04830030, "SYSC_JTAG_THREAD" }, { 0x04830018, "MMCU_DCACHE_CTRL" },
	{ 0x04830020, "MMCU_ICACHE_CTRL" }, { 0x04850000, "MMCU_SEG0_BASE" }, { 0x04850004, "MMCU_SEG0_LIMIT" },
	{ 0x04850008, "MMCU_SEG0_OUTA0" }, { 0x0485000c, "MMCU_SEG0_OUTA1" },
	{ 0x04850010, "MMCU_SEG1_BASE" }, { 0x04850014, "MMCU_SEG1_LIMIT" }, { 0x04850018, "MMCU_SEG1_OUTA0" },
	{ 0x0485001c, "MMCU_SEG1_OUTA1" }, { 0x04850020, "MMCU_SEG2_BASE" }, { 0x04850024, "MMCU_SEG2_LIMIT" },
	{ 0x04850028, "MMCU_SEG2_OUTA0" }, { 0x0485002c, "MMCU_SEG2_OUTA1" }, { 0x04850030, "MMCU_SEG3_BASE" },
	{ 0x04850034, "MMCU_SEG3_LIMIT" }, { 0x04850038, "MMCU_SEG3_OUTA0" }, { 0x0485003c, "MMCU_SEG3_OUTA1" },
};
#define MSLVCTRL0 0x0a10
#define MSLVCTRL1 0x0a18
#define MSLVDATAX 0x0a00
#define MSLV_READY_IDLE 0x05000000U /* READY (24) | GBLPORT_IDLE (26) */

static char *mode_unused;
module_param_named(mode, mode_unused, charp, 0000);
static int skip_pll1;
module_param(skip_pll1, int, 0000);
static int skip_pll4;
module_param(skip_pll4, int, 0000);

enum { ST_NEW, ST_PRECHECKED, ST_PMGR_DONE, ST_ACTIVE, ST_IDENTIFIED, ST_FAILED };
static const char * const st_name[] = { "new", "prechecked", "pmgr-done", "active", "identified", "failed" };

static struct device *consumer;
static void __iomem *pmgr, *gpc_regs, *core_regs, *bridge_regs[2];
static DEFINE_MUTEX(lock);
static int state;
static char reason[96] = "-";
static struct {
	u32 core, id, hi, gpc_raw, page5, vid, gfx_ps;
	u64 bridge_ns, bridge_to_gpc_ns, poll_to_core_ns, core_read_ns;
	unsigned int polls;
	bool batch_done;
} res;
static u32 peek_off, peek_val;
static bool peek_valid;
static u32 meta_addr, meta_val, meta_ctrl1;
static struct { bool w1_done, w2a_done; u32 w1_before, w1_after; u64 w2a_set, w2a_clear; u32 w2a_core; } wr;
static atomic_t w1_attempted = ATOMIC_INIT(0), w2a_attempted = ATOMIC_INIT(0);
static bool meta_valid;
static atomic_t batch_attempted = ATOMIC_INIT(0), activate_attempted = ATOMIC_INIT(0), pmgr_attempted = ATOMIC_INIT(0);

static int fail(int err, const char *msg)
{
	strscpy(reason, msg, sizeof(reason));
	state = ST_FAILED;
	return err;
}

#define PR(off) readl(pmgr + (off))

static int store_check(u32 off, u32 old, u32 val, u32 cmp_mask)
{
	u32 cur = PR(off);

	if (cur != old)
		return -EBUSY;
	writel(val, pmgr + off);
	mb();
	usleep_range(500, 1500);
	cur = PR(off);
	return (cur & cmp_mask) == (val & cmp_mask) ? 0 : -EIO;
}

static int step_precheck(void)
{
	unsigned int i;

	if (state != ST_NEW)
		return -EBUSY;
	if (PR(PM_DWI) != 0xff)
		return fail(-ENODEV, "dwi-not-on");
	if (PR(PM_GFX_PS) != 0x300)
		return fail(-EBUSY, "gfx-not-off");
	if (PR(PM_PLL1) != 0x80480348 || PR(PM_PLL4) != 0x88480348)
		return fail(-EBUSY, "pll-words-unexpected");
	for (i = 0; i < 5; i++)
		if (PR(mcc_words[i].off) != mcc_words[i].old)
			return fail(-EBUSY, "mcc-words-unexpected");
	if (PR(PM_MISCACG) != 0 || PR(PM_TVM) != 0 || (PR(PM_VM) & 0xf00))
		return fail(-EBUSY, "miscacg-tvm-vm-unexpected");
	state = ST_PRECHECKED;
	strscpy(reason, "-", sizeof(reason));
	return 0;
}

static int step_pmgr(void)
{
	unsigned int i, t;
	int err;

	if (state != ST_PRECHECKED)
		return -EBUSY;
	if (atomic_cmpxchg(&pmgr_attempted, 0, 1))
		return -EBUSY;
	if (!skip_pll1 && (err = store_check(PM_PLL1, 0x80480348, 0x40480348, ~0U)))
		return fail(err, "pll1-store");
	if (!skip_pll4 && (err = store_check(PM_PLL4, 0x88480348, 0x48480348, ~0U)))
		return fail(err, "pll4-store");
	for (i = 0; i < 5; i++)
		if ((err = store_check(mcc_words[i].off, mcc_words[i].old, mcc_words[i].old | MCC_BANK_BIT, MCC_CMP_MASK)))
			return fail(err, "mcc-store");
	if ((err = store_check(PM_MISCACG, 0, 1, ~0U)))
		return fail(err, "miscacg-store");
	if ((err = store_check(PM_TVM, 0, 1, ~0U)))
		return fail(err, "tvm-store");
	for (t = 0; t < 100 && PR(PM_TVM_STATUS) != 1; t++)
		udelay(10);
	if (PR(PM_TVM_STATUS) != 1)
		return fail(-EIO, "tvm-status");
	if (PR(PM_DWI) != 0xff)
		return fail(-ENODEV, "dwi-lost");
	state = ST_PMGR_DONE;
	return 0;
}

static int step_activate(void)
{
	int ret;

	if (state != ST_PMGR_DONE)
		return -EBUSY;
	if (atomic_cmpxchg(&activate_attempted, 0, 1))
		return -EBUSY;
	ret = pm_runtime_get_sync(consumer);
	if (ret < 0)
		return fail(ret, "runtime-get");
	res.gfx_ps = PR(PM_GFX_PS);
	res.vid = PR(PM_GFX_VID);
	if (res.gfx_ps != 0x3ff)
		return fail(-EIO, "gfx-ps-not-active");
	state = ST_ACTIVE;
	return 0;
}

static int step_batch(void)
{
	u64 t_bridge0, t_bridge1, t_prewrite, t_poll = 0, t_core0, t_core1;
	u32 st = 0, first = 0, core, id, hi;
	unsigned long flags;
	unsigned int i, t;
	bool ok = false;

	if (state != ST_ACTIVE)
		return -EBUSY;
	if (atomic_cmpxchg(&batch_attempted, 0, 1))
		return -EBUSY;
	if (readl(gpc_regs + GPC_STATE) != 0)
		return fail(-EBUSY, "gpc-state-not-zero");

	local_irq_save(flags);
	fb_crumb_mark(1);
	t_bridge0 = ktime_get_raw_fast_ns();
	for (t = 0; t < 2; t++)
		for (i = 0; i < 33; i++) {
			writel(bridge_plan[t][i][1], bridge_regs[t] + bridge_plan[t][i][0]);
			mb();
		}
	t_bridge1 = ktime_get_raw_fast_ns();
	fb_crumb_mark(2);
	writel(0xffff0000, gpc_regs + GPC_MASK);
	mb();
	writel(0x40000000, gpc_regs);
	mb();
	t_prewrite = ktime_get_raw_fast_ns();
	writel(0x11, gpc_regs + GPC_STATE);
	mb();
	fb_crumb_mark(3);
	for (i = 0; i < POLL_LIMIT; i++) {
		t_poll = ktime_get_raw_fast_ns();
		st = readl(gpc_regs + GPC_STATE);
		if (!(st & 0x10)) {
			if ((st & 0x1f) == 1) {
				fb_crumb_mark(4);
				first = readl(pmgr + PM_PAGE5_4);
				ok = true;
			}
			i++;
			break;
		}
		udelay(POLL_DELAY_US);
	}
	res.gpc_raw = st;
	res.polls = i;
	res.page5 = first;
	if (!ok || !(first & 0x40000000)) {
		local_irq_restore(flags);
		return fail(-EIO, ok ? "page5-bit30-clear" : "gpc-poll-failed");
	}
	fb_crumb_mark(5);
	t_core0 = ktime_get_raw_fast_ns();
	core = readl(core_regs + 0x20);
	t_core1 = ktime_get_raw_fast_ns();
	fb_crumb_mark(6);
	id = readl(core_regs + 0x18);
	fb_crumb_mark(7);
	hi = readl(core_regs + 0x24);
	fb_crumb_mark(8);
	local_irq_restore(flags);

	res.core = core; res.id = id; res.hi = hi;
	res.bridge_ns = t_bridge1 - t_bridge0;
	res.bridge_to_gpc_ns = t_prewrite - t_bridge1;
	res.poll_to_core_ns = t_core0 - t_poll;
	res.core_read_ns = t_core1 - t_core0;
	res.batch_done = true;
	state = ST_IDENTIFIED;
	return 0;
}

/*
 * W1: first GPU register write. META_BOOT (0xbf8, 64-bit; low word) is rewritten with the value just read (expected 0), then
 * read back. Tests that a direct RGX store does not fault; it cannot show that a store changes state (same value).
 */
static int step_w1(void)
{
	u32 before, after;

	if (state != ST_IDENTIFIED)
		return -EBUSY;
	if (atomic_cmpxchg(&w1_attempted, 0, 1))
		return -EBUSY;
	before = readl(core_regs + 0xbf8);
	if (before != 0 || readl(core_regs + 0xbfc) != 0)
		return fail(-EBUSY, "w1-meta-boot-not-zero");
	writel(before, core_regs + 0xbf8);
	mb();
	after = readl(core_regs + 0xbf8);
	wr.w1_before = before;
	wr.w1_after = after;
	wr.w1_done = true;
	if (after != before)
		return fail(-EIO, "w1-readback-differs");
	return 0;
}

/*
 * W2a: first stage of the stock SOFT_RESET staging (research packet 5/7): 64-bit store 0x00e7fffffffffc1d to SOFT_RESET (0x100),
 * read it back, then store 0 and read back again, and re-read CORE_REVISION. Stock does the same writes on J81 (through the
 * Fender mailbox when its global bit is set, which is unresolved: a readback that is not the value written means direct
 * stores do not land). Interrupts are off for the whole window; only SOFT_RESET itself is read while blocks are in reset.
 */
/* boot 27 (research request 8): Apple's GFX-on sets AUTO_PM_EN (PS bit 28) after the state reaches target; Linux's genpd leaves it clear. One store, one load; result in hs.x[0]/x[1]. */
static bool autopm_done;
static bool h_nowr;	/* boot 29 (request 9): h-steps without W1/W2a, i.e. no host RGX write before the stream (batch's identity read still happens) */
static u32 pa_x[2];
static int step_pa(void)
{
	u32 before, after;

	if (state != ST_IDENTIFIED || autopm_done)
		return -EBUSY;
	before = readl(pmgr + PM_GFX_PS);
	if (before != 0x3ff)
		return fail(-EIO, "pa-ps-not-3ff");
	autopm_done = true;
	writel(before | 0x10000000, pmgr + PM_GFX_PS);	/* 27b: read-modify-write, keeps status bits 8-9 (27 wrote 0x1000000f: no effect) */
	mb();
	udelay(100);
	after = readl(pmgr + PM_GFX_PS);
	if (!(after & 0x10000000) && !(after & 0x300)) {	/* 27c: Apple order: bit 28 in a SECOND store once target reached and bits 8-9 are clear */
		writel(after | 0x10000000, pmgr + PM_GFX_PS);
		mb();
		udelay(100);
		after = readl(pmgr + PM_GFX_PS);
	}
	pa_x[0] = before;
	pa_x[1] = after;
	if (!(after & 0x10000000))
		return fail(-EIO, "pa-bit28-not-set");
	return 0;
}

static int step_hn(void)
{
	if (state != ST_IDENTIFIED || h_nowr || wr.w1_done || wr.w2a_done)
		return -EBUSY;
	h_nowr = true;
	return 0;
}

static int step_w2a(void)
{
	unsigned long flags;
	u64 set, clear;
	u32 core;

	if (state != ST_IDENTIFIED || !wr.w1_done)
		return -EBUSY;
	if (atomic_cmpxchg(&w2a_attempted, 0, 1))
		return -EBUSY;
	if (readl(core_regs + 0x100) != 0 || readl(core_regs + 0x104) != 0)
		return fail(-EBUSY, "w2a-soft-reset-not-zero");
	local_irq_save(flags);
	writeq(0x00e7fffffffffc1dULL, core_regs + 0x100);
	mb();
	set = readq(core_regs + 0x100);
	writeq(0, core_regs + 0x100);
	mb();
	clear = readq(core_regs + 0x100);
	core = readl(core_regs + 0x20);
	local_irq_restore(flags);
	wr.w2a_set = set;
	wr.w2a_clear = clear;
	wr.w2a_core = core;
	wr.w2a_done = true;
	if (clear != 0 || core != res.core)
		return fail(-EIO, "w2a-unwind-mismatch");
	return 0;
}

/*
 * F1/F2 (research packet 8, T3/T5): Fender ConfigRAM replay proof. Stock cycles the GPC state 1 -> 0 -> 1; ConfigRAM (words at
 * GPC +0x10000, terminated by 0xffff0000) is replayed into RGX at the 0 -> 1 transition. F1 cycles with an empty list and
 * re-reads the identity. F2 cycles with two SLC writes (0x3800 <- 0x0003550000300001, 0x3808 <- 1) and reads them back: R1 saw
 * 0x00320001 / 0x00035500 / 0, a replay would show 0x00300001 / 0x00035500 / 1. Only SLC_CTRL_MISC is touched; META stays held.
 */
/*
 * z-run 2026-11-22: in GPC state 0 a Fender-block access issued right after the previous one hangs the bus (ten back-to-back
 * reads hung; single accesses separated by sleeps or host round trips are safe). Every Fender access in the F steps therefore
 * goes through gr()/gw(), which wait 1 ms afterwards. The spacing is a first safe-looking guess, not a measured minimum.
 */
static u32 gr(u32 off)
{
	u32 v = readl(gpc_regs + off);

	udelay(1000);
	return v;
}

static void gw(u32 v, u32 off)
{
	writel(v, gpc_regs + off);
	udelay(1000);
}

/* Bounded poll of GPC_STATE bit 4 (busy); ~1 ms per iteration, about 2 s bound (stock allows 30 s; the host watchdog is 20 s). */
static int gpc_wait_idle(void)
{
	int i;

	for (i = 0; i < 2000; i++) {
		if (!(gr(GPC_STATE) & 0x10))
			return 0;
		udelay(10);
	}
	return -ETIMEDOUT;
}

/* Blank the breadcrumb row so F-step marks 1..5 are not confused with the batch step's earlier marks 1..8. */
static void fb_crumb_clear(void)
{
	u32 x, y, x1 = CRUMB_GAP + CRUMB_MAX * (CRUMB_SQ + CRUMB_GAP), y0;

	fb_crumb_dev.last = 0;
	if (!fb_crumb_dev.ok)
		return;
	y0 = fb_crumb_dev.height - CRUMB_SQ - CRUMB_GAP;
	for (y = 0; y < CRUMB_SQ; y++)
		for (x = 0; x < x1; x++)
			__raw_writel(0, fb_crumb_dev.base + (u64)(y0 + y) * fb_crumb_dev.stride + x * 4);
	wmb();
}

static u32 cfg_n;

static bool cfg_readback;	/* h7e: Apple's J81 kext loads back every ConfigRAM store (review 2026-11-24) */

static void cfg_put(u32 w)
{
	gw(w, GPC_MASK + 4 * cfg_n);
	if (cfg_readback)
		(void)gr(GPC_MASK + 4 * cfg_n);
	cfg_n++;
}

static void cfg_put64(u32 reg, u64 v)
{
	cfg_put(reg + 4);	/* Apple J81 stream writer (slot 0xc8): no flag byte on the first word */
	cfg_put(v >> 32);
	cfg_put(reg | 0xff << 16);
	cfg_put(v & 0xffffffff);
}

static struct { bool done; u32 core, s0, s4, s8; u32 g_start, g_after0, g_after20000, g_after1, p5; int err; const char *where; bool rgx_read; } fr[3];
static atomic_t f_attempted[3] = { ATOMIC_INIT(0), ATOMIC_INIT(0), ATOMIC_INIT(0) };

/*
 * F-steps, Apple's order (research packet 9, T3 rows 15/16/10/11, from Orchard's A8 driver and our 19H394 trace). Both earlier
 * runs hung F1 right after the state-0 request; the old F1 wrote ConfigRAM and +0x20000 immediately after the busy bit cleared,
 * skipping Apple's 100 ms wait, the +0x10 cycle and the +0 = 0x40000000 store.
 *   which 2 = f1a: ONLY state 0 -> poll -> 100 ms -> state 1 -> poll (no other Fender write): isolates the state transition.
 *   which 0 = f1 : state 0, 100 ms, +0x10 read/0/read, +0 = 0x40000000, ConfigRAM (empty), barrier, 100 ms, +0x20000 = 0, state 1.
 *   which 1 = f2 : as f1 with the two-entry ConfigRAM list.
 * RGX is read only when GPC_STATE == 1 (busy clear) AND PMGR +0x5004 bit 30 (PLL lock) is set. Sleeps run with interrupts on.
 * Crumbs (row cleared first): 1 before state-0 request, 2 state 0 reached (+100 ms done), 3 pre-release writes done, 4 state-1
 * request written, 5 state 1 verified.
 */
static int step_f(int which)
{
	int ret = 0;
	u32 g, v;

	if (state != ST_IDENTIFIED || !wr.w2a_done || (which == 1 && !fr[0].done))
		return -EBUSY;
	if (atomic_cmpxchg(&f_attempted[which], 0, 1))
		return -EBUSY;
	g = gr(GPC_STATE);
	fr[which].g_start = g;
	if ((g & 0x1f) != 0x01)
		return fail(-EBUSY, "f-gpc-not-state-1");
	fb_crumb_clear();
	fb_crumb_mark(1);
	gw(0x10, GPC_STATE);
	msleep(100);	/* g-run 2026-11-22: a read right after the 1 -> 0 store hung the bus; with a delay it is safe */
	ret = gpc_wait_idle();
	fr[which].g_after0 = gr(GPC_STATE);
	if (ret || (fr[which].g_after0 & 0x1f) != 0x00) {
		fr[which].where = "state0-request";
		ret = ret ? ret : -EIO;
		goto recover;
	}
	msleep(100);
	fb_crumb_mark(2);
	if (which != 2) {
		v = gr(0x10);
		gw(0, 0x10);
		v = gr(0x10);
		if (v) {
			fr[which].where = "int-enable-not-zero";
			ret = -EIO;
			goto recover;
		}
		gw(0x40000000, 0);
		cfg_n = 0;
		if (which == 1) {
			cfg_put64(0x3800, 0x0003550000300001ULL);
			cfg_put(0x3808 | 0xff << 16);
			cfg_put(1);
		}
		cfg_put(0xffff0000);
		wmb();
		msleep(100);
		gw(0, 0x20000);
		msleep(10);
		ret = gpc_wait_idle();
		fr[which].g_after20000 = gr(GPC_STATE);
		if (ret) {
			fr[which].where = "after-20000-write";
			goto recover;
		}
	}
	fb_crumb_mark(3);
	gw(0x11, GPC_STATE);
	fb_crumb_mark(4);
	msleep(10);
	ret = gpc_wait_idle();
	g = gr(GPC_STATE);
	fr[which].g_after1 = g;
	if (ret || (g & 0x1f) != 0x01) {
		fr[which].where = "state1-request";
		ret = ret ? ret : -EIO;
		goto out;
	}
	udelay(20);
	fr[which].p5 = readl(pmgr + PM_PAGE5_4);
	if (!(fr[which].p5 & 0x40000000)) {
		fr[which].where = "pll-lock-clear";
		ret = -EIO;
		goto out;
	}
	fb_crumb_mark(5);
	fr[which].s0 = readl(core_regs + 0x3800);
	fr[which].s4 = readl(core_regs + 0x3804);
	fr[which].s8 = readl(core_regs + 0x3808);
	fr[which].core = readl(core_regs + 0x20);
	fr[which].rgx_read = true;
	goto out;
recover:
	/* one attempt back to state 1, GPC_STATE only */
	gw(0x11, GPC_STATE);
	msleep(100);
	gpc_wait_idle();
	fr[which].g_after1 = gr(GPC_STATE);
out:
	fr[which].err = ret;
	fr[which].done = true;
	if (ret)
		return fail(ret, fr[which].where ? fr[which].where : "f-error");
	if (fr[which].core != res.core)
		return fail(-EIO, "f-core-mismatch");
	return 0;
}

/*
 * G-steps (after three F1 hangs at the 1 -> 0 transition): ONE primitive per host-visible stage so the last stage line names it.
 *   g0  write GPC +0x1000 = 0x10 and NOTHING else (no read afterwards, non-posted store)
 *   g1  one single read of GPC +0x1000
 *   g2  bounded poll (2 s) for busy clear, reads only GPC +0x1000
 *   g3  100 ms sleep, then write +0x1000 = 0x11 and nothing else
 *   g4  bounded poll for busy clear, state must be 1, then PMGR +0x5004 bit 30 must be set (no RGX read in any g-step)
 * Order enforced: g0 -> g1 -> g2 -> g3 -> g4, each once, from state 1 after W2a.
 */
static struct { int next; u32 r1, polls_state, p5; int perr; } gs;

static int step_g(int n)
{
	int i, ret;
	u32 v;

	if (state != ST_IDENTIFIED || !wr.w2a_done || gs.next != n)
		return -EBUSY;
	gs.next = n + 1;
	switch (n) {
	case 0:
		if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
			return fail(-EBUSY, "g-gpc-not-state-1");
		writel(0x10, gpc_regs + GPC_STATE);
		return 0;
	case 1:
		gs.r1 = readl(gpc_regs + GPC_STATE);
		return 0;
	case 2:
		for (i = 0; i < 200000; i++) {
			v = readl(gpc_regs + GPC_STATE);
			if (!(v & 0x10))
				break;
			udelay(10);
		}
		gs.polls_state = v;
		gs.perr = i == 200000 ? -ETIMEDOUT : 0;
		return gs.perr ? fail(gs.perr, "g2-poll-timeout") : 0;
	case 3:
		msleep(100);
		writel(0x11, gpc_regs + GPC_STATE);
		return 0;
	case 4:
		ret = gpc_wait_idle();
		v = readl(gpc_regs + GPC_STATE);
		gs.polls_state = v;
		if (ret || (v & 0x1f) != 0x01)
			return fail(ret ? ret : -EIO, "g4-state1-not-reached");
		udelay(20);
		gs.p5 = readl(pmgr + PM_PAGE5_4);
		if (!(gs.p5 & 0x40000000))
			return fail(-EIO, "g4-pll-lock-clear");
		return 0;
	}
	return -EINVAL;
}


/*
 * H-steps (2026-11-24): F1/F2 split into one host-visible step per Fender access (the pattern of the passing g-run), so the last
 * stage line names the access that hangs. Plain readl/writel, no udelay between accesses; a host round trip separates every step.
 * PMGR observers (GFX PS 0x20320, sequencer 0x1c200, voltage 0x2300c) are sampled at h1/h5/h8/h10/h11 and shown in status.
 *   h0 state==1 check, store GPC_STATE=0x10      h1 read GPC_STATE (+observers)   h2 bounded poll for busy clear
 *   h3 msleep(100), read +0x10   h4 write +0x10=0   h5 read +0x10 (+observers; must be 0)   h6 write +0 = 0x40000000
 *   h7 ConfigRAM: terminator only (F1)   h7b ConfigRAM: F2 list (Apple 64-bit encoding) + terminator   h8 wmb, msleep(100), write +0x20000=0 (+observers)
 *   h9 bounded poll   h10 msleep(100), write GPC_STATE=0x11 (+observers)   h11 poll, state 1, PLL lock, SLC readback (only if state 1 and PLL set)
 */
static struct { int next; int f2; bool skip20000; u32 x[3]; u32 r1, r3, r5, p5, s0, s4, s8, core; u32 obs[5][3]; u32 pll[5]; u32 ps_off, ps_on; int err; } hs;

static void h_obs(int k)
{
	hs.obs[k][0] = readl(pmgr + PM_GFX_PS);
	hs.obs[k][1] = readl(pmgr + 0x1c200);
	hs.obs[k][2] = readl(pmgr + 0x2300c);
	if (k == 0 || k == 1 || k == 4)	/* runs 20-24: PMGR +0x5004 hangs once +0 = 0x40000000 has been stored (h6), so sample it only before h6 and in state 1. Was: run 20: a PLL5 read right after the +0x20000 store hung even with an empty list; sample it only before the store (k=0,1 and h8 pre-store) and in state 1 */
		hs.pll[k] = readl(pmgr + PM_PAGE5_4);
}

/* AT (request 11): Apple's timing. Power cycle + bridges as h3pb, then the second state-0 request WITHOUT waiting for it, and +0x10, +0, run 36's assert list, terminator and the override store in ONE irq-off call (no host round trip). A hang cannot be attributed inside this call. */
static int step_at(void)
{
	unsigned long flags;
	int i, t, ret;

	hs.f2 = 17;
	hs.next = 9;
	ret = pm_runtime_put_sync(consumer);
	hs.ps_off = readl(pmgr + PM_GFX_PS);
	if (ret < 0)
		return fail(ret, "at-runtime-put");
	ret = pm_runtime_get_sync(consumer);
	hs.ps_on = readl(pmgr + PM_GFX_PS);
	if (ret < 0)
		return fail(ret, "at-runtime-get");
	if (hs.ps_on != 0x3ff)
		return fail(-EIO, "at-gfx-not-active");
	for (t = 0; t < 2; t++)
		for (i = 0; i < 33; i++) {
			writel(bridge_plan[t][i][1], bridge_regs[t] + bridge_plan[t][i][0]);
			mb();
		}
	for (i = 0; i < 200000; i++) {
		if (!(readl(gpc_regs + GPC_STATE) & 0x10))
			break;
		udelay(10);
	}
	if (i == 200000)
		return fail(-ETIMEDOUT, "at-pre-poll");
	local_irq_save(flags);
	writel(0x10, gpc_regs + GPC_STATE);
	(void)readl(gpc_regs + GPC_STATE);
	writel(0, gpc_regs + 0x10);
	writel(0x40000000, gpc_regs);
	(void)readl(gpc_regs);
	cfg_n = 0;
	cfg_readback = true;
	cfg_put64(0x100, 0x00e7fffffffffc1dULL);
	cfg_put64(0x100, 0x00e7fe071ffffc1dULL);
	cfg_put64(0x100, 0x0000000100000000ULL);
	cfg_put64(0x100, 0);
	cfg_put(0xffff0000);
	cfg_readback = false;
	wmb();
	writel(0, gpc_regs + 0x20000);
	local_irq_restore(flags);
	return 0;
}


/*
 * F3a (first firmware run, plan research/2026-11-26-j81-f3a-plan.md). The module owns one 8 MiB DMA-coherent region (uncached for the CPU,
 * physically contiguous). The host builds a position-independent blob (boot/j81_f3a_build.py: firmware heap image at region offset 0,
 * header and ConfigRAM word template at F3_HDR) and writes it through the f3_img binary attribute; f3load builds the three GPU page-table
 * levels (PC/PD/PT, 4 KiB pages) at F3_PT and patches BIF_CAT_BASE0 into the ConfigRAM list with the real physical address.
 *   f3alloc : allocate + zero, report the physical base
 *   f3load  : verify header, build tables, verify the walk of 0xe1c0000000, checksum the heap image
 *   h7f1    : stage the ConfigRAM list WITHOUT the final SOFT_RESET release (META stays in reset), for the h8..h11 sequence
 *   h7f2    : the full list (META starts at the 0->1 walk)
 *   f3poll  : poll the event-ring write index in memory for up to 10 s, record the first record (type, words)
 *   f3bif   : read the BIF fault register once (after f3poll)
 */
#define F3_SIZE		(8u << 20)
#define F3_HDR		0x100000u
#define F3_J2IMG	(F3_HDR + 0x1000u)	/* J2: pipeline-heap image bytes longer than 0x300 live in this blob page (usc_len up to 0x1000) */
#define F3_BLOB		(F3_HDR + 0x2000u)	/* jobs 2..4 (request 40): header page + image page each, at F3_BLOB + (k - 2) * 0x2000 (same layout as job 1: J2 block at +0x800, image at +0x1000); blob header word +60 = N jobs */
#define F3_IMGMAX	(F3_BLOB + 3 * 0x2000u)	/* ends at F3_PC (0x108000): no overlap */
/* Graphics (request 43/45): a blob with a GFX1 header page at F3_BLOB (+0 magic) uses the blob area for the payload pages instead of extra compute jobs: F3_BLOB + 0x1000 = the VDM control stream page, + 0x2000 = the programs page. Region pages (8 MiB region): */
#define F3_GFXMAGIC	0x31584647u	/* "GFX1" */
#define F3_TACH		0x140000u	/* TA channel, 3 pages (heap flags): fwaddr 0xc0140000 */
#define F3_TDCH		0x144000u	/* 3D channel, 3 pages */
#define F3_PMSET	0x148000u	/* PM set: control +0, block list +0x4000, free list +0x8000 (3 x 16 KiB, heap flags) */
#define F3_PMAUX	0x158000u	/* PM aux tables, 20 x 4 KiB at VM VA 0x1_01000000 (PC index 4, PM/FW-protect = heap flags) */
#define F3_PD5		0x13a000u	/* PD + PT of PC index 4 */
#define F3_PT5		0x13b000u
#define F3_PMPOOL	0x400000u	/* PM pool: 2 blocks x 128 KiB, not mapped */
#define F3_RGN		0x440000u	/* region headers, VM VA 0x210000 */
#define F3_TPC		0x450000u	/* tail pointer cache, VM VA 0x230000 */
#define F3_VDM		0x451000u	/* VDM control stream, VM VA 0x231000 */
#define F3_TGT		0x452000u	/* render target 16 KiB, VM VA 0x240000 */
#define F3_PMPOOL3	0x600000u	/* h123 (blob flag bit 31, needs the host target: it reuses the 1 MiB window area): slices 4..7 of the PM pool (4 x 128 KiB, not mapped) */
#define F3_PMPOOL2	0x500000u	/* h119 (blob flag bit 28): slices 2 and 3 of the PM pool (2 x 128 KiB more, not mapped) */
#define F3_TGTBIG	0x480000u	/* h118 (blob flag bit 27): a 256 KiB render target (256 x 256 x 4) at VM VA 0x240000..0x27ffff */
static u32 f3_tgt_off = F3_TGT;	/* the render target's offset in the DMA region (F3_TGT, or F3_TGTBIG) */
static bool f3_tgt_big;
#define F3_TGTHUGE	0x600000u	/* h120 (blob flag bit 29): a 1 MiB render target (512 x 512 x 4) at VM VA 0x240000..0x33ffff, DMA offset 0x600000..0x6fffff (free) */
static bool f3_tgt_huge;
/* h122 (request 97 rank 5/6): a HOST render target of up to 16 MiB: ordinary kernel pages (alloc_page + dma_map_page, outside the 8 MiB DMA region; the GPU writes into normal RAM and the CPU sees it, batch FB4 T2), mapped at GPU VA 0x4000_0000 through PC[1] -> F3_FBPD -> up to 8 PT pages (the h109 slot), CPU view by vmap. Blob flag bit 30 (0x40000000); the byte size comes from the ext block (+0x10); the blob's program page holds the target VA (u64 at +0x100) that j81_gfx_resize.py --target-va sets to 0x40000000. */
#define F3_HOSTMAX	4096u
static u32 *f3_host;
static struct page **f3_host_pg;
static dma_addr_t *f3_host_da;
static u32 f3_host_np;
static bool f3_host_on;
/* h121 (request 97): sizes that grow with the render size, from the blob header page ext block at F3_BLOB + 0x300 ('EXT1', 0x31545845; +4 3D W+0x38 = region bytes per macrotile, +8 TPC bytes, +0xc region-header bytes, +0x10 target bytes). Without the block the legacy values (80, 0x800, one header page, the TPC page at VA 0x230000) apply. With it the region headers get ceil(bytes / 4096) pages at VA 0x210000 and the TPC moves to its own window at VA 0x220000 (DMA F3_TPCX). */
#define F3_TPCX		0x700000u
#define F3_EXTMAGIC	0x31545845u
static u32 f3_w38 = 80, f3_tpc_bytes = 0x800, f3_tpc_off = F3_TPC;
static u64 f3_tpc_va = 0x230000;
#define F3_PROG		0x457000u	/* programs page, GPU VA 0x3_00001000 */
#define F3_FBPD		0x460000u	/* h109 (request 82): PD for PC[1] (GPU VA 0x4000_0000 = the display framebuffer), PT pages at +0x1000.. (up to 8) */
#define F3_FBPT		0x461000u
#define F3_PC		0x108000u
#define F3_PD		0x109000u
#define F3_PT		0x10a000u
#define F3_PT2		0x10b000u
#define F3_PT3		0x10c000u	/* E4: hardware objects at GPU VA 0x8_00000000 (PC index 32, PD3 -> PT3) */
#define F3_PD3		0x10d000u
#define F3_CHAN		0x130000u	/* J0 (request 30): one compute channel page in the firmware heap (fwaddr 0xc0130000), 16 pages 0x130000..0x13ffff mapped with the heap flags when the blob header word +56 is 1 */
#define F3_PT0B		0x125000u	/* J1: PT for GPU VA 0x200000..0x3fffff (PD0[1]) */
#define F3_STREAM	0x134000u	/* J1: CDM control stream page (GPU VA 0xe1c0000000 + offset) */
#define F3_PDSPG	0x135000u	/* J1: PDS program page (also mapped at the payload's pds_va) */
#define F3_USCPG	0x136000u	/* J2: USC kernel page (mapped at the J2 block's usc_va) */
#define F3_PD4		0x138000u	/* J2: PD for a pipeline-heap VA above 4 MiB (PT4 follows at 0x139000) */
#define F3_PT4		0x139000u
#define F3_OUTPG	0x137000u	/* J2: output page (mapped at the J2 block's out_va; the host reads it back after f3j2r) */
#define F3_J2		0x800u		/* J2 block in the blob header page: +0 magic 'J2PL', +4 stream_len, +8 pds_len, +0xc usc_len, +0x10 usc_va u64, +0x18 out_va u64, +0x20 out_init u32 (written at out +0 and +4 after zeroing), +0x28 pds_code_va u64, +0x30 pds_data_va u64, +0x38 W+0x244 descriptor word, +0x3c cluster mask, +0x40 stream bytes (0x80), +0xc0 PDS bytes (0x40), +0x100 pipeline-heap image bytes (0x300). usc_va: page aligned, either inside the 0x202000..0x3fffff window or above 0x400000 with its own PC index (not 0, 3, 32 or the firmware heap): the whole pipeline-heap image (up to 0x300 bytes) maps there (USC kernel, PDS programs and data); out_va: page aligned in 0x202000..0x3fffff */
#define F3_FLAGS	(F3_HDR + 0x3f0u)	/* h87 blob flags word (builder env J81_FLAGS): bit 0 = useqpad (request 54), bit 1 = reserved for the Mesa 3D extras */
#define F3_PAYLOAD	0x400u		/* payload block in the blob header page: +0 magic 'J1PL', +4 stream_len, +8 pds_len, +0xc W+0x244 word, +0x10 cluster mask, +0x14 pds_va u64, +0x20 .. +0x3f spare, +0x40 stream bytes (0x100), +0x140 PDS bytes (0x300) */
#define F3_CL_CTL	0x46000u
#define F3_CL_BUF	0x47000u
#define F3_PD0		0x120000u	/* X2: zero page at GPU VA 0 (PC index 0, PD0 -> PT0 -> ZP) */
#define F3_PT0		0x121000u
#define F3_ZP		0x122000u
#define F3_OBJ		0x110000u	/* 4 x 0x4000 bytes of backing for the objects */
/* heap layout fixed by boot/j81_f3a_build.py (request 19): device-control ring, slot tables */
#define F3_DC_CTL	0x49000u
#define F3_DC_BUF	0x4a000u
#define F3_TAG_SEEN	0x2f000u	/* fw +0x3f8 block, 8 x u32, written by the firmware */
#define F3_TAG_HOST	0x30000u	/* fw +0x3f0 block, 8 x u32 */
#define F3_MMU_ROOT	0x31000u	/* fw +0x400 block, 8 x u64 page-catalogue phys per slot */	/* GPU MMU partition 9 (VA 0xe1c4200000): MMIO windows, 66 MiB above the heap -> PD[33] */
#define F3_MAGIC	0x31413346u	/* "F3A1" */
#define F3_GPU_VA	0xe1c0000000ULL

static struct {
	void *cpu;
	dma_addr_t dma;
	bool show, loaded, alive_seen;
	u32 sum, nwords, rel_idx, ev_ctl, ev_buf, heap_used, walk;
	u32 pw[2];
	u32 polls, wr, rec[3], fault, fault_valid;
	void *snap;
	u32 chg, chg_off[3], chg_val[3], sum2, meta[6];
	bool late, win, objs, mc1v;
	u32 mc1;
	u32 dc_prod, dc_ms, cl_prod, cl_ms;
	bool job, payload, j2;
	u64 pds_va;
	u32 m2[8], m2sel, m2match, j2q, seq;
	bool gfx, fbmap, fbtest;
	u32 *fbtp;	/* h113: the test page of blob flags 0x100000/0x200000 (CPU virtual address) */
	u32 fbx, fby, fbw, fbh, fbc;	/* h109: the last f3fb rectangle */
	u32 tq;
	u32 early_ok;
	u32 early[216];
	u32 n1[8], n2[8], b08_ms, b08_zero, s1_ms, s1_ready;
	bool s1_issued, dc_nokick;
	u32 cur, chg4[8], chgsel;
	u32 hpc[6], hcnt[6], hn;
	u32 clk[8];	/* h100 g3clk job sampler (blob flag bit 4) */
} f3;

static int meta_wait_ready(u32 *ctrl1);
static int f3_mread(u32 addr, u32 *v);

static u32 f3_rd(u32 off)
{
	return readl(f3.cpu + off);
}

static void f3_host_free(void)
{
	u32 i;

	if (f3_host)
		vunmap(f3_host);
	for (i = 0; i < f3_host_np; i++) {
		if (f3_host_da && f3_host_da[i])
			dma_unmap_page(consumer, f3_host_da[i], PAGE_SIZE, DMA_BIDIRECTIONAL);
		if (f3_host_pg && f3_host_pg[i])
			__free_page(f3_host_pg[i]);
	}
	kfree(f3_host_pg);
	kfree(f3_host_da);
	f3_host = NULL;
	f3_host_pg = NULL;
	f3_host_da = NULL;
	f3_host_np = 0;
}

/* h122: (re)allocate the host target with np pages; 0 = ok. The same size on the next shot keeps the pages. */
static int f3_host_alloc(u32 np)
{
	u32 i;

	if (f3_host && f3_host_np == np)
		return 0;
	f3_host_free();
	f3_host_pg = kcalloc(np, sizeof(*f3_host_pg), GFP_KERNEL);
	f3_host_da = kcalloc(np, sizeof(*f3_host_da), GFP_KERNEL);
	if (!f3_host_pg || !f3_host_da) {
		f3_host_free();
		return -ENOMEM;
	}
	f3_host_np = np;
	for (i = 0; i < np; i++) {
		f3_host_pg[i] = alloc_page(GFP_KERNEL | __GFP_ZERO);
		if (!f3_host_pg[i])
			goto bad;
		f3_host_da[i] = dma_map_page(consumer, f3_host_pg[i], 0, PAGE_SIZE, DMA_BIDIRECTIONAL);
		if (dma_mapping_error(consumer, f3_host_da[i])) {
			f3_host_da[i] = 0;
			goto bad;
		}
	}
	f3_host = vmap(f3_host_pg, np, VM_MAP, PAGE_KERNEL);
	if (!f3_host)
		goto bad;
	return 0;
bad:
	f3_host_free();
	return -ENOMEM;
}

/* h122: sentinel fill (host side) and cache hand-over */
static void f3_host_sentinel(void)
{
	u32 i, n = f3_host_np << 10;

	for (i = 0; i < n; i++)
		f3_host[i] = 0xdead0001u;
	for (i = 0; i < f3_host_np; i++)
		dma_sync_single_for_device(consumer, f3_host_da[i], PAGE_SIZE, DMA_BIDIRECTIONAL);
}

static void f3_host_sync_cpu(void)
{
	u32 i;

	for (i = 0; i < f3_host_np; i++)
		dma_sync_single_for_cpu(consumer, f3_host_da[i], PAGE_SIZE, DMA_BIDIRECTIONAL);
}

/* the target word idx, wherever the target lives */
static u32 f3_trd(u32 idx)
{
	return f3_host_on && f3_host ? f3_host[idx] : f3_rd(f3_tgt_off + 4 * idx);
}

static int f3_alloc(void)
{
	u64 phys;

	if (state != ST_IDENTIFIED || f3.cpu)
		return -EBUSY;
	if (dma_coerce_mask_and_coherent(consumer, DMA_BIT_MASK(36)))
		return fail(-EIO, "f3-dma-mask");
	f3.cpu = dma_alloc_coherent(consumer, F3_SIZE, &f3.dma, GFP_KERNEL);
	if (!f3.cpu)
		return fail(-ENOMEM, "f3-alloc");
	phys = is_vmalloc_addr(f3.cpu) ? (u64)vmalloc_to_pfn(f3.cpu) << PAGE_SHIFT : virt_to_phys(f3.cpu);
	if (phys != f3.dma)
		return fail(-EIO, "f3-phys-mismatch");
	memset(f3.cpu, 0, F3_SIZE);
	f3.show = true;
	return 0;
}

static void f3_put64(u32 off, u64 v)
{
	writel((u32)v, f3.cpu + off);
	writel(v >> 32, f3.cpu + off + 4);
}

static u64 f3_get64(u32 off)
{
	return (u64)f3_rd(off) | (u64)f3_rd(off + 4) << 32;
}

static int f3_load(void)
{
	u32 i, hdr = F3_HDR, sum = 0, cat_hi, cat_lo, used;
	u64 pc = f3.dma + F3_PC, pd = f3.dma + F3_PD, pt = f3.dma + F3_PT, e, v, hfl = 1, wfl = 1;

	if (state != ST_IDENTIFIED || !f3.cpu || f3.loaded)
		return -EBUSY;
	if (f3_rd(hdr) != F3_MAGIC)
		return fail(-EINVAL, "f3-blob-magic");
	f3.nwords = f3_rd(hdr + 4);
	f3.rel_idx = f3_rd(hdr + 8);
	f3.ev_ctl = f3_rd(hdr + 12);
	f3.ev_buf = f3_rd(hdr + 16);
	used = f3.heap_used = f3_rd(hdr + 20);
	cat_hi = f3_rd(hdr + 24);
	cat_lo = f3_rd(hdr + 28);
	if (f3.nwords < 8 || f3.nwords > 60 || f3.rel_idx + 5 != f3.nwords || cat_hi >= f3.nwords || cat_lo >= f3.nwords ||
	    used == 0 || used > 0x100000 || (used & 0xfff) || f3.ev_ctl + 0x20 > used || f3.ev_buf >= used)
		return fail(-EINVAL, "f3-blob-header");
	/* patch BIF_CAT_BASE0 (page catalogue physical address) into the staged ConfigRAM word list */
	writel(pc >> 32, f3.cpu + hdr + 0x40 + 4 * cat_hi);
	writel((u32)pc, f3.cpu + hdr + 0x40 + 4 * cat_lo);
	/* E1 (request 18): blob header word 9 == 1: heap pages valid | bit 3 (SLC bypass) | bit 62 (PM/META protect), window pages valid | bit 3 (Orchard's A8/A9 T7000_FW_FLAGS);
	 * 0: valid-only (the first F3a runs, where the firmware's writes sat in the SLC). */
	if (f3_rd(hdr + 36) == 1) {
		hfl = 1 | (1ULL << 3) | (1ULL << 62);
		wfl = 1 | (1ULL << 3);
	} else if (f3_rd(hdr + 36) == 2) {	/* B1: SLC bypass only, no PM/META protect (bit 62): does the META slave port then work? */
		hfl = 1 | (1ULL << 3);
		wfl = 1 | (1ULL << 3);
	}
	/* GPU page tables: PT maps heap pages 0..used (4 KiB each); PD[0] -> PT; PC[va >> 30 & 0x3ff] -> PD */
	memset(f3.cpu + F3_PC, 0, 0x6000);
	for (i = 0; i < used / 0x1000; i++)
		f3_put64(F3_PT + 8 * i, (f3.dma + (u64)i * 0x1000) | hfl);
	if (f3_rd(hdr + 56) == 1) {	/* J0: map the compute channel page region */
		for (i = 0x130; i < 0x140; i++)
			f3_put64(F3_PT + 8 * i, (f3.dma + (u64)i * 0x1000) | hfl);
		f3.job = true;
	}
	f3_put64(F3_PD, pt | 1);
	if (f3_rd(hdr + 32) == 1) {	/* C2 (request 14 t2): Fender 5 pages, AIC timer, AIC SW-int in partition 9; valid-only PT entries */
		u64 pt2 = f3.dma + F3_PT2;

		for (i = 0; i < 5; i++)
			f3_put64(F3_PT2 + 8 * i, (0x201e00000ULL + (u64)i * 0x1000) | wfl);
		f3_put64(F3_PT2 + 8 * 5, 0x20e101000ULL | wfl);
		f3_put64(F3_PT2 + 8 * 6, 0x20e104000ULL | wfl);
		f3_put64(F3_PD + 8 * 33, pt2 | 1);
		f3.win = true;
	}
	if (f3_rd(hdr + 40) == 1) {	/* E4 (request 18): four 0x4000-byte hardware objects at GPU VA 0x8_00000000 + {0, 0x4000, 0x8000, 0x10000}, plain flags (valid | bit 3), zero-filled backing */
		static const u32 ovs[4] = { 0x0, 0x4000, 0x8000, 0x10000 };
		u64 pd3 = f3.dma + F3_PD3, pt3 = f3.dma + F3_PT3;
		u32 o, q;

		for (o = 0; o < 4; o++)
			for (q = 0; q < 4; q++)
				f3_put64(F3_PT3 + 8 * (ovs[o] / 0x1000 + q), (f3.dma + F3_OBJ + 0x4000ULL * o + 0x1000ULL * q) | wfl);
		f3_put64(F3_PD3, pt3 | 1);
		writel(((pd3 >> 12) << 4) | 1, f3.cpu + F3_PC + 4 * 32);
		f3.objs = true;
	}
	if (f3_rd(hdr + 48) == 1) {	/* X2 (request 28): one zeroed page at GPU VA 0 (Orchard's A8 maps a plain zero page there), plain flags (valid | bit 3) */
		memset(f3.cpu + F3_PD0, 0, 0x3000);
		f3_put64(F3_PD0, (f3.dma + F3_PT0) | 1);
		f3_put64(F3_PT0, (f3.dma + F3_ZP) | wfl);
		writel((((f3.dma + F3_PD0) >> 12) << 4) | 1, f3.cpu + F3_PC);
	}
	if (f3_rd(hdr + 56) == 1 && (f3_rd(hdr + F3_PAYLOAD) == 0x4c50314aU || f3_rd(hdr + F3_J2) == 0x4c50324aU)) {	/* applied AFTER the zero-page block: that block clears PD0 (run 90: the PD0[1] entry was wiped and the CDM faulted at VA 0x200000 in context 1) */
		if (f3_rd(hdr + 48) != 1) {	/* no zero-page blob flag: PD0 is not built yet */
			memset(f3.cpu + F3_PD0, 0, 0x3000);
			writel((((f3.dma + F3_PD0) >> 12) << 4) | 1, f3.cpu + F3_PC);
		}
		memset(f3.cpu + F3_PT0B, 0, 0x1000);
		f3_put64(F3_PD0 + 8, (f3.dma + F3_PT0B) | 1);
		f3_put64(F3_PT0B, (f3.dma + F3_STREAM) | wfl);
		f3_put64(F3_PT0B + 8, (f3.dma + F3_PDSPG) | wfl);
		f3.pds_va = 0x201000;
		f3.payload = true;
		if (f3_rd(hdr + F3_J2) == 0x4c50324aU) {	/* J2: map the USC kernel page and the output page inside the PT0B window */
			u64 uva = f3_rd(hdr + F3_J2 + 0x10) | (u64)f3_rd(hdr + F3_J2 + 0x14) << 32;
			u64 ova = f3_rd(hdr + F3_J2 + 0x18) | (u64)f3_rd(hdr + F3_J2 + 0x1c) << 32;

			bool uhigh = uva >= 0x400000 && uva < 0x4000000000ULL && !(uva & 0xfff) && ((uva >> 30) & 0x3ff) != 0 && ((uva >> 30) & 0x3ff) != 3 && ((uva >> 30) & 0x3ff) != 32 && ((uva >> 30) & 0x3ff) != ((F3_GPU_VA >> 30) & 0x3ff);

			if ((uhigh || (uva >= 0x202000 && uva < 0x400000 && !(uva & 0xfff))) && ova >= 0x202000 && ova < 0x400000 && !(ova & 0xfff) && uva != ova) {
				if (uhigh) {	/* the pipeline heap page (USC code + PDS programs and data): its own PC/PD/PT chain, e.g. GPU VA 0x3_00000000 */
					memset(f3.cpu + F3_PD4, 0, 0x2000);
					f3_put64(F3_PD4 + 8 * ((uva >> 21) & 0x1ff), (f3.dma + F3_PT4) | 1);
					f3_put64(F3_PT4 + 8 * ((uva >> 12) & 0x1ff), (f3.dma + F3_USCPG) | wfl);
					writel((((f3.dma + F3_PD4) >> 12) << 4) | 1, f3.cpu + F3_PC + 4 * ((uva >> 30) & 0x3ff));
				} else {
					f3_put64(F3_PT0B + 8 * ((uva - 0x200000) >> 12), (f3.dma + F3_USCPG) | wfl);
				}
				f3_put64(F3_PT0B + 8 * ((ova - 0x200000) >> 12), (f3.dma + F3_OUTPG) | wfl);
				/* c2 (request 52/53): a 0x8000-byte CDM context state buffer at GPU VA 0x380000 (backed at region 0x180000, zeroed) */
				memset(f3.cpu + 0x180000, 0, 0x8000);
				for (i = 0; i < 8; i++)
					f3_put64(F3_PT0B + 8 * ((0x380000 - 0x200000) / 0x1000 + i), (f3.dma + 0x180000 + 0x1000ULL * i) | wfl);
				/* t1 (request 58): a 0x8000-byte TA scratch / VDM context state buffer at GPU VA 0x390000 (backed at region 0x188000, zeroed) */
				memset(f3.cpu + 0x188000, 0, 0x8000);
				for (i = 0; i < 8; i++)
					f3_put64(F3_PT0B + 8 * ((0x390000 - 0x200000) / 0x1000 + i), (f3.dma + 0x188000 + 0x1000ULL * i) | wfl);
				f3.j2 = true;
			}
		}
	}
	if (f3.j2 && f3_rd(F3_BLOB) == F3_GFXMAGIC) {	/* G1 (request 43/45): graphics pages */
		for (i = 0x140; i < 0x154; i++)		/* TA/3D channels and the PM set: heap flags */
			f3_put64(F3_PT + 8 * i, (f3.dma + (u64)i * 0x1000) | hfl);
		memset(f3.cpu + F3_PD5, 0, 0x2000);	/* PM aux tables at VM VA 0x1_01000000: PC[4] -> PD5[8] -> PT5[0..19] */
		f3_put64(F3_PD5 + 8 * 8, (f3.dma + F3_PT5) | 1);
		for (i = 0; i < 20; i++)
			f3_put64(F3_PT5 + 8 * i, (f3.dma + F3_PMAUX + (u64)i * 0x1000) | ((f3_rd(F3_FLAGS) & 0x1000) ? wfl : hfl));	/* h104 (request 70 rank 1, blob flag bit 12): Orchard's A8 T7000_VM_FLAGS for the macrotile array / MList / VHEAP pages: valid + SLC bypass, no PM/META protect (bit 62) */
		writel((((f3.dma + F3_PD5) >> 12) << 4) | 1, f3.cpu + F3_PC + 4 * 4);
		f3_put64(F3_PT0B + 8 * 0x10, (f3.dma + F3_RGN) | wfl);	/* region headers 0x210000 */
		if (f3_rd(F3_FLAGS) & 0x400) {	/* h103 (request 69 rank 4, blob flag bit 10): Orchard's A8 mirrored region ring: 16 slices of 4 KiB at VA 0x210000..0x21ffff and the same 16 pages again at 0x220000..0x22ffff (64 KiB backing F3_RGN..+0xffff, zeroed). Refused when any PT0B entry 0x11..0x2f is already in use. */
			bool free_ = true;

			for (i = 0x11; i < 0x30; i++)
				if (f3_get64(F3_PT0B + 8 * i))
					free_ = false;
			if (free_) {
				memset(f3.cpu + F3_RGN, 0, 0x10000);
				for (i = 0; i < 16; i++) {
					f3_put64(F3_PT0B + 8 * (0x10 + i), (f3.dma + F3_RGN + (u64)i * 0x1000) | wfl);
					f3_put64(F3_PT0B + 8 * (0x20 + i), (f3.dma + F3_RGN + (u64)i * 0x1000) | wfl);
				}
			}
		}
		f3_put64(F3_PT0B + 8 * 0x30, (f3.dma + F3_TPC) | wfl);	/* tail pointer cache 0x230000 */
		f3_w38 = 80;
		f3_tpc_bytes = 0x800;
		f3_tpc_off = F3_TPC;
		f3_tpc_va = 0x230000;
		if (f3_rd(F3_BLOB + 0x300) == F3_EXTMAGIC) {	/* h121: sizes for a render above 16 x 16 tiles */
			u32 rgnb = f3_rd(F3_BLOB + 0x30c), tpcb = f3_rd(F3_BLOB + 0x308), np = (rgnb + 0xfff) >> 12, tp = (tpcb + 0xfff) >> 12;

			if (np >= 1 && np <= 15 && tp >= 1 && tp <= 8) {	/* region headers: PT0B 0x10..0x1e (F3_RGN has 64 KiB), TPC: PT0B 0x20..0x27 */
				memset(f3.cpu + F3_RGN, 0, np * 0x1000);
				for (i = 0; i < np; i++)
					f3_put64(F3_PT0B + 8 * (0x10 + i), (f3.dma + F3_RGN + (u64)i * 0x1000) | wfl);
				memset(f3.cpu + F3_TPCX, 0, tp * 0x1000);
				for (i = 0; i < tp; i++)
					f3_put64(F3_PT0B + 8 * (0x20 + i), (f3.dma + F3_TPCX + (u64)i * 0x1000) | wfl);
				f3_w38 = f3_rd(F3_BLOB + 0x304);
				f3_tpc_bytes = tpcb;
				f3_tpc_off = F3_TPCX;
				f3_tpc_va = 0x220000;
			}
		}
		f3_put64(F3_PT0B + 8 * 0x31, (f3.dma + F3_VDM) | wfl);	/* VDM stream 0x231000 */
		f3_tgt_big = (f3_rd(F3_FLAGS) & 0x8000000) != 0;	/* h118 (blob flag bit 27): the 256 KiB target for a 256 x 256 render */
		f3_tgt_huge = (f3_rd(F3_FLAGS) & 0x20000000) != 0;	/* h120 (blob flag bit 29): the 1 MiB target for a 512 x 512 render */
		f3_tgt_off = f3_tgt_huge ? F3_TGTHUGE : f3_tgt_big ? F3_TGTBIG : F3_TGT;
		for (i = 0; i < (f3_tgt_huge ? 256 : f3_tgt_big ? 64 : 4); i++)		/* target 0x240000, 16 KiB (256 KiB with flag 27) */
			f3_put64(F3_PT0B + 8 * (0x40 + i), (f3.dma + f3_tgt_off + (u64)i * 0x1000) | wfl);
		f3_put64(F3_PT4 + 8, (f3.dma + F3_PROG) | wfl);		/* programs page 0x3_00001000 */
		memcpy(f3.cpu + F3_VDM, f3.cpu + F3_BLOB + 0x1000, 0x1000);
		memcpy(f3.cpu + F3_PROG, f3.cpu + F3_BLOB + 0x2000, 0x1000);
		for (i = 0; i < (f3_tgt_huge ? 0x100000 : f3_tgt_big ? 0x40000 : 0x1000); i += 4)
			writel(0xdead0001u, f3.cpu + f3_tgt_off + i);	/* sentinel (first page, or the whole big target; the rest is filled by g1ta) */
		f3.gfx = true;
	}
	f3.fbmap = false;
	f3.fbtest = false;
	if ((f3_rd(F3_FLAGS) & 0x20000) && fb_crumb_dev.ok) {	/* h109 (request 82, blob flag bit 17): map the display framebuffer at GPU VA 0x4000_0000: PC[1] -> PD (F3_FBPD) -> PT pages, 4 KiB pages, valid + SLC bypass (wfl), built before the firmware starts */
		u64 fbp = fb_crumb_dev.phys & ~0xfffULL;
		u32 npg = (u32)(((fb_crumb_dev.phys & 0xfff) + fb_crumb_dev.size + 0xfff) >> 12), npt = (npg + 511) / 512;

		if (npg && npg <= 4096 && fbp + ((u64)npg << 12) < (1ULL << 40)) {
			memset(f3.cpu + F3_FBPD, 0, 0x1000 * (1 + npt));
			for (i = 0; i < npt; i++)
				f3_put64(F3_FBPD + 8 * i, (f3.dma + F3_FBPT + 0x1000ULL * i) | 1);
			for (i = 0; i < npg; i++)
				f3_put64(F3_FBPT + 8 * i, (fbp + 0x1000ULL * i) | wfl);
			writel((((f3.dma + F3_FBPD) >> 12) << 4) | 1, f3.cpu + F3_PC + 4 * 1);
			f3.fbmap = true;
			if (f3_rd(F3_FLAGS) & 0x300000) {	/* h112 (request 86 ranks 2/4, blob flags bits 20/21): replace PTE 0 of the framebuffer mapping by a test page filled with the pattern 0x10008000 + i: 0x100000 = a normal kernel page (get_zeroed_page + dma_map_single), 0x200000 = a second dma_alloc_coherent page. The GPU read test (f3fbc at x0 = y0 = 0) then shows whether the GPU reaches memory outside our region (normal RAM) while the framebuffer reads zero */
				u32 *tp = NULL;
				dma_addr_t da = 0;
				u32 q;

				if (f3_rd(F3_FLAGS) & 0x100000) {
					tp = (u32 *)get_zeroed_page(GFP_KERNEL);
					if (tp) {
						for (q = 0; q < 256; q++)
							tp[q] = 0x10008000u + q;
						da = dma_map_single(consumer, tp, 4096, DMA_TO_DEVICE);
						if (dma_mapping_error(consumer, da))
							da = 0;
					}
				} else {
					tp = dma_alloc_coherent(consumer, 4096, &da, GFP_KERNEL);
					if (tp)
						for (q = 0; q < 256; q++)
							tp[q] = 0x10008000u + q;
				}
				if (tp && da) {
					f3_put64(F3_FBPT, (da & ~0xfffULL) | wfl);
					f3.fbtest = true;
					f3.fbtp = tp;
				}
			}
		}
	}
	f3_host_on = false;
	if ((f3_rd(F3_FLAGS) & 0x40000000) && f3_rd(F3_BLOB + 0x300) == F3_EXTMAGIC) {	/* h122 (blob flag bit 30): the host target */
		u32 tb = f3_rd(F3_BLOB + 0x310), np = (tb + 0xfff) >> 12, npt = (np + 511) / 512;

		if (np >= 1 && np <= F3_HOSTMAX && f3_host_alloc(np) == 0) {
			memset(f3.cpu + F3_FBPD, 0, 0x1000 * (1 + npt));
			for (i = 0; i < npt; i++)
				f3_put64(F3_FBPD + 8 * i, (f3.dma + F3_FBPT + 0x1000ULL * i) | 1);
			for (i = 0; i < np; i++)
				f3_put64(F3_FBPT + 8 * i, (f3_host_da[i] & ~0xfffULL) | wfl);
			writel((((f3.dma + F3_FBPD) >> 12) << 4) | 1, f3.cpu + F3_PC + 4 * 1);
			f3_host_sentinel();
			f3_host_on = true;
			f3.fbmap = true;
		}
	}
	if (f3_rd(hdr + 52) == 1)	/* X3 (request 28 run 81): the fault address read at 0x12c8 was 0xc000df80 (low word): the META-side address of heap offset 0xdf80 used as a GPU VA; alias the same heap PD at PC[3] (VA 0xc0000000..0xffffffff), so a GPU access at fwaddr works too */
		writel(((pd >> 12) << 4) | 1, f3.cpu + F3_PC + 4 * 3);
	writel(((pd >> 12) << 4) | 1, f3.cpu + F3_PC + 4 * ((F3_GPU_VA >> 30) & 0x3ff));
	wmb();
	/* walk back: heap offsets 0, 0x22000 and the last page must resolve to dma + offset */
	f3.walk = 0;
	e = f3_rd(F3_PC + 4 * ((F3_GPU_VA >> 30) & 0x3ff));
	if (!(e & 1) || ((e >> 4) << 12) != pd)
		goto walk_done;
	f3.walk |= 1;
	v = f3_get64(F3_PD);
	if (!(v & 1) || (v & 0xfffffff000ULL) != pt)
		goto walk_done;
	f3.walk |= 2;
	for (i = 0; i < 3; i++) {
		u32 pg = i == 0 ? 0 : i == 1 ? 0x22 : used / 0x1000 - 1;

		v = f3_get64(F3_PT + 8 * pg);
		if (!(v & 1) || (v & 0xfffffff000ULL) != f3.dma + (u64)pg * 0x1000 || (v & ~0xfffffff000ULL) != hfl)
			goto walk_done;
	}
	f3.walk |= 4;
	if (f3.win) {
		v = f3_get64(F3_PD + 8 * 33);
		if (!(v & 1) || (v & 0xfffffff000ULL) != f3.dma + F3_PT2)
			goto walk_done;
		v = f3_get64(F3_PT2 + 8 * 6);
		if (v != (0x20e104000ULL | wfl))
			goto walk_done;
		f3.walk |= 8;
	}
	if (f3.objs) {
		e = f3_rd(F3_PC + 4 * 32);
		if (!(e & 1) || ((e >> 4) << 12) != f3.dma + F3_PD3)
			goto walk_done;
		v = f3_get64(F3_PT3 + 8 * 0x10);
		if (v != ((f3.dma + F3_OBJ + 0xc000ULL) | wfl))
			goto walk_done;
		f3.walk |= 16;
	}
	if (f3.fbmap) {
		e = f3_rd(F3_PC + 4 * 1);
		if (!(e & 1) || ((e >> 4) << 12) != f3.dma + F3_FBPD)
			goto walk_done;
		v = f3_get64(F3_FBPT);
		if (!(v & 1) || (!f3.fbtest && !f3_host_on && (v & 0xfffffff000ULL) != (fb_crumb_dev.phys & ~0xfffULL)))
			goto walk_done;
		f3.walk |= 32;
	}
walk_done:
	for (i = 0; i < used; i += 4)
		sum += f3_rd(i);
	f3.sum = sum;
	if (f3_rd(hdr + 44) == 1 || f3_rd(hdr + 44) == 2) {	/* E3: POLICY +0x8f8 = a timestamp, taken from the AIC timebase the firmware reads (page 0x20e101000, +0x20); written after the checksum so it still matches the host's */
		void __iomem *tb = ioremap_np(0x20e101000ULL, 0x1000);

		if (tb) {
			writel(readl(tb + 0x20), f3.cpu + 0x2b000 + 0x8f8);
			iounmap(tb);
		}
		if (f3_rd(hdr + 44) == 2)	/* policy word 2 (not blob f): stamp slot 0; run 68 (stamp on) reset during h11 */
			f3_put64(F3_MMU_ROOT, pc);	/* slot 0 = the firmware's own context: Orchard puts the kernel VM's page catalogue here before boot */
	}
	f3.snap = vmalloc(used);
	if (f3.snap)
		memcpy(f3.snap, f3.cpu, used);
	f3.pw[0] = pc >> 32;
	f3.pw[1] = (u32)pc;
	f3.loaded = f3.walk == (7 | (f3.win ? 8 : 0) | (f3.objs ? 16 : 0) | (f3.fbmap ? 32 : 0));
	return f3.loaded ? 0 : fail(-EIO, "f3-walk");
}

/* Request 38 (runs 89, 94, 105): the firmware's trace post (seg0 0x1000e61c) spins when the ring is full (consumer == (producer + 1) & 0xff) and our host never gave the log, stats and trace rings back; a full ring stalls the firmware before it takes the CL entry. The root block (heap 0x22000) holds the ring control fwaddrs at +0x28 (log), +0x30 (stats), +0x38 (trace); consumer at ctl +0 (host), producer at ctl +0x10 (firmware). f3_rings reads them (m2 = cons/prod of each, 0xdeadbeef when the control address is outside the heap); f3_drain (HOST WRITE to the firmware heap in RAM, not a GPU register) sets consumer = producer for each, refusing an index of 256 or more. Log lanes 1..3 are not drained: our builder has one log ring and the lane stride is unmeasured. */
#define F3_ROOT		0x22000u
static bool f3_ring_ctl(u32 k, u32 *off)
{
	u32 fw = f3_rd(F3_ROOT + 0x28 + 8 * k);

	if ((fw & 0xff000000u) != 0xc0000000u || (fw & 3))
		return false;
	*off = fw & 0x00ffffffu;
	return *off + 0x14 <= f3.heap_used;
}

static int f3_drain(void)
{
	u32 k, off, c, p, n = 0;

	for (k = 0; k < 3; k++) {
		if (!f3_ring_ctl(k, &off))
			continue;
		c = f3_rd(off);
		p = f3_rd(off + 0x10);
		if (c >= 256 || p >= 256)
			continue;
		if (c != p)
			writel(p, f3.cpu + off);
		n++;
	}
	return n;
}

static int f3_rings(bool drain)
{
	u32 k, off, n = 0;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	memset(f3.m2, 0xde, sizeof(f3.m2));
	for (k = 0; k < 3; k++)
		if (f3_ring_ctl(k, &off)) {
			f3.m2[2 * k] = f3_rd(off);
			f3.m2[2 * k + 1] = f3_rd(off + 0x10);
		}
	if (drain)
		n = f3_drain();
	f3.m2[6] = n;
	f3.m2[7] = f3_rd(f3.ev_ctl + 0x10);
	f3.m2sel = drain ? 51 : 50;
	return 0;
}

static int f3_poll(void)
{
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	/* 250 ms slice per call (repeat the step for a timeline: run 47 died inside one 10 s poll); f3.polls counts elapsed ms across calls */
	for (i = 0; i < 250; i++) {
		f3.wr = f3_rd(f3.ev_ctl + 0x10);
		if (f3.wr)
			break;
		msleep(1);
	}
	f3.polls += i;
	if (f3.wr)
		writel(f3.wr & 0xff, f3.cpu + f3.ev_ctl);	/* drain: advance the host read index (a full event ring stalls the firmware, request 19) */
	f3_drain();
	if (f3.wr) {
		f3.rec[0] = f3_rd(f3.ev_buf);
		f3.rec[1] = f3_rd(f3.ev_buf + 4);
		f3.rec[2] = f3_rd(f3.ev_buf + 8);
		f3.alive_seen = f3.rec[0] == 0;
	}
	return 0;
}

static int f3_bif(void)
{
	if (state != ST_IDENTIFIED)
		return -EBUSY;
	f3.fault = readl(core_regs + 0x12b0);
	f3.fault_valid = 1;
	return 0;
}

/* f3sum: diff the heap against the snapshot taken by f3load (did the firmware write anything?). Read-only on our side. */
static int f3_sum(void)
{
	u32 i, sum = 0, v;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.snap)
		return -EBUSY;
	f3.chg = 0;
	for (i = 0; i < f3.heap_used; i += 4) {
		v = f3_rd(i);
		sum += v;
		if (v != ((u32 *)f3.snap)[i / 4]) {
			if (f3.chg < 3) {
				f3.chg_off[f3.chg] = i;
				f3.chg_val[f3.chg] = v;
			}
			f3.chg++;
		}
	}
	f3.sum2 = sum;
	f3.late = true;
	return 0;
}

/* f3meta: six allow-listed META slave-port reads (T0/T1 ENABLE and STATUS, MMCU SEG2 BASE/LIMIT) after the firmware had its chance to run. */
static int f3_meta(void)
{
	static const u32 addrs[6] = { 0x04800000, 0x04800010, 0x04801000, 0x04801010, 0x04850020, 0x04850024 };
	u32 i;
	int ret;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 6; i++) {
		ret = f3_mread(addrs[i], &f3.meta[i]);
		if (ret)
			return fail(ret, "f3meta-read");
	}
	f3.late = true;
	return 0;
}

/* f3metaA / f3metaB (read-only, allow-listed META addresses): A = MMCU SEG0 and SEG1 BASE/LIMIT/OUTA0/OUTA1 (did the boot list program them?),
 * B = SEG3 BASE/LIMIT/OUTA0/OUTA1, D/I cache ctrl, T0PRIVEXT, TXCLKCTRL. Only the latest set is shown in the status line (480-byte cap). */
static int f3_meta2(int which)
{
	static const u32 set[3][8] = {
		{ 0x04850000, 0x04850004, 0x04850008, 0x0485000c, 0x04850010, 0x04850014, 0x04850018, 0x0485001c },
		{ 0x04850030, 0x04850034, 0x04850038, 0x0485003c, 0x04830018, 0x04830020, 0x048000e8, 0x048000b0 },
		/* D (request 14 M1): TXCATCH0..3 (the failed access), TXDEFR, TXPRIVEXT, T0STATUS, T1STATUS. Read-only; T0 is halted. */
		{ 0x04800080, 0x04800088, 0x04800090, 0x04800098, 0x048000a0, 0x048000e8, 0x04800010, 0x04801010 },
	};
	u32 i, c1;
	int ret;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 8; i++) {
		ret = meta_wait_ready(&c1);
		if (ret)
			return fail(ret, "f3meta2-not-ready");
		writel(set[which][i] | 1U, core_regs + MSLVCTRL0);
		mb();
		(void)readl(core_regs + MSLVCTRL0);
		ret = meta_wait_ready(&c1);
		if (ret)
			return fail(ret, "f3meta2-read-timeout");
		f3.m2[i] = readl(core_regs + MSLVDATAX);
	}
	f3.m2sel = which == 2 ? 4 : which + 1;
	return 0;
}

/* f3metaC: coremem code window, 8 words at 0x80000080 (the LDR places the first code word there; the image copy is at heap +0x1c000).
 * m2match is a bitmask of words equal to the image copy, i.e. did the bootloader copy the coremem image into the core memory? */
static int f3_meta3(void)
{
	u32 i, c1;
	int ret;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	f3.m2match = 0;
	for (i = 0; i < 8; i++) {
		ret = meta_wait_ready(&c1);
		if (ret)
			return fail(ret, "f3metaC-not-ready");
		writel((0x80000080U + 4 * i) | 1U, core_regs + MSLVCTRL0);
		mb();
		(void)readl(core_regs + MSLVCTRL0);
		ret = meta_wait_ready(&c1);
		if (ret)
			return fail(ret, "f3metaC-read-timeout");
		f3.m2[i] = readl(core_regs + MSLVDATAX);
		if (f3.m2[i] == f3_rd(0x1c000 + 4 * i))
			f3.m2match |= 1u << i;
	}
	f3.m2sel = 3;
	return 0;
}

/* f3chg: walk the words the firmware changed in the heap, four per call (offset, value), cursor in f3.cur; wraps to 0 after the last. */
static int f3_chg(void)
{
	u32 i, k = 0, n = 0;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.snap)
		return -EBUSY;
	memset(f3.chg4, 0, sizeof(f3.chg4));
	for (i = 0; i < f3.heap_used; i += 4) {
		u32 v = f3_rd(i);

		if (v == ((u32 *)f3.snap)[i / 4])
			continue;
		if (k >= f3.cur && n < 4) {
			f3.chg4[2 * n] = i;
			f3.chg4[2 * n + 1] = v;
			n++;
		}
		k++;
	}
	f3.chgsel = 1 + f3.cur;
	f3.cur = n < 4 ? 0 : f3.cur + 4;
	return 0;
}

/* META slave-port helpers (request 15 t3). Read = upstream pvr_meta_cr_read32; write = Apple's stop path (poll ready, MSLVCTRL0 = addr with RD_EN clear, MSLVDATAT = data, poll ready). */
#define MSLVDATAT 0x0a08

static int f3_mread(u32 addr, u32 *v)
{
	u32 c1;
	int ret = meta_wait_ready(&c1);

	if (ret) {
		f3.mc1 = c1;
		f3.mc1v = true;
		return ret;
	}
	writel(addr | 1U, core_regs + MSLVCTRL0);
	mb();
	(void)readl(core_regs + MSLVCTRL0);
	ret = meta_wait_ready(&c1);
	if (ret) {
		f3.mc1 = c1;
		f3.mc1v = true;
		return ret;
	}
	*v = readl(core_regs + MSLVDATAX);
	return 0;
}

static int f3_mwrite(u32 addr, u32 data)
{
	u32 c1;
	int ret = meta_wait_ready(&c1);

	if (ret) {
		f3.mc1 = c1;
		f3.mc1v = true;
		return ret;
	}
	writel(addr & ~1U, core_regs + MSLVCTRL0);
	mb();
	writel(data, core_regs + MSLVDATAT);
	mb();
	ret = meta_wait_ready(&c1);
	if (ret) {
		f3.mc1 = c1;
		f3.mc1v = true;
	}
	return ret;
}

/* f3pc: three samples of thread 0's PC through the core-register port (write TXUXXRXRQ 0x0480fff8 = 0x00010005 (thread 0, PC, read), poll
 * DREADY bit 31, read TXUXXRXDT 0x0480fff0), 100 ms apart, then TXSTATUS, TXDEFR, TXTIMER. Never touches TXENABLE. m2 = pc0, pc1, pc2, status, defr, timer, tries, err. */
static int f3_pc(void)
{
	u32 i, k, v = 0, tries = 0;
	int ret;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	memset(f3.m2, 0, sizeof(f3.m2));
	for (i = 0; i < 3; i++) {
		ret = f3_mwrite(0x0480fff8, 0x00010005);
		if (ret)
			return fail(ret, "f3pc-write");
		for (k = 0; k < 100; k++) {
			ret = f3_mread(0x0480fff8, &v);
			if (ret)
				return fail(ret, "f3pc-poll");
			tries++;
			if (v & 0x80000000U)
				break;
		}
		if (k == 100) {
			f3.m2[7] = 1;
			break;
		}
		ret = f3_mread(0x0480fff0, &f3.m2[i]);
		if (ret)
			return fail(ret, "f3pc-read");
		if (i < 2)
			msleep(100);
	}
	(void)f3_mread(0x04800010, &f3.m2[3]);
	(void)f3_mread(0x048000a0, &f3.m2[4]);
	(void)f3_mread(0x04800020, &f3.m2[5]);
	f3.m2[6] = tries;
	f3.m2sel = 5;
	return 0;
}

/* f3timer: read-only, AIC timer page 0x20e101000 (the window the firmware sees), words 0 and 1, twice, 1 ms apart (request 15 P3). m2 = a0, a1, b0, b1. */
static int f3_timer(void)
{
	void __iomem *t;

	if (state != ST_IDENTIFIED)
		return -EBUSY;
	t = ioremap_np(0x20e101000ULL, 0x1000);
	if (!t)
		return fail(-ENOMEM, "f3timer-map");
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = readl(t);
	f3.m2[1] = readl(t + 4);
	msleep(1);
	f3.m2[2] = readl(t);
	f3.m2[3] = readl(t + 4);
	iounmap(t);
	f3.m2sel = 6;
	f3.show = true;
	return 0;
}

/* f3reg A/B/C: thread 0 general registers through the core-register port (TXUXXRXRQ 0x0480fff8: RDnWR bit 16, thread bits 15:12, register bits 11:4, unit bits 3:0;
 * units: 1 = D0, 2 = D1, 3 = A0, 4 = A1, 5 = PC), value in TXUXXRXDT 0x0480fff0. Snapshot of a RUNNING thread: values can be mutually inconsistent (request 15 t3). */
static int f3_reg(int which)
{
	static const u32 req[3][8] = {
		{ 0x00010001, 0x00010011, 0x00010021, 0x00010031, 0x00010041, 0x00010051, 0x00010061, 0x00010071 },	/* D0.0..7 */
		{ 0x00010002, 0x00010012, 0x00010022, 0x00010032, 0x00010042, 0x00010052, 0x00010062, 0x00010072 },	/* D1.0..7 */
		{ 0x00010003, 0x00010013, 0x00010023, 0x00010033, 0x00010004, 0x00010014, 0x00010024, 0x00010034 },	/* A0.0..3, A1.0..3 */
	};
	u32 i, k, v = 0;
	int ret;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	memset(f3.m2, 0, sizeof(f3.m2));
	for (i = 0; i < 8; i++) {
		ret = f3_mwrite(0x0480fff8, req[which][i]);
		if (ret)
			return fail(ret, "f3reg-write");
		for (k = 0; k < 100; k++) {
			ret = f3_mread(0x0480fff8, &v);
			if (ret)
				return fail(ret, "f3reg-poll");
			if (v & 0x80000000U)
				break;
		}
		if (k == 100)
			break;
		ret = f3_mread(0x0480fff0, &f3.m2[i]);
		if (ret)
			return fail(ret, "f3reg-read");
	}
	f3.m2sel = 7 + which;	/* 7 = R0 (D0), 8 = R1 (D1), 9 = RA (A0/A1) */
	return 0;
}

/* f3pch: 200 PC samples ~1 ms apart, the six most frequent PCs with counts (histogram of where thread 0 spends its time). */
static int f3_pch(void)
{
	u32 i, k, j, v = 0, pc, ns = 0;
	u32 spc[200];
	int ret;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 200; i++) {
		ret = f3_mwrite(0x0480fff8, 0x00010005);
		if (ret)
			return fail(ret, "f3pch-write");
		for (k = 0; k < 100; k++) {
			ret = f3_mread(0x0480fff8, &v);
			if (ret)
				return fail(ret, "f3pch-poll");
			if (v & 0x80000000U)
				break;
		}
		if (k == 100)
			continue;
		ret = f3_mread(0x0480fff0, &pc);
		if (ret)
			return fail(ret, "f3pch-read");
		spc[ns++] = pc;
		usleep_range(500, 700);
	}
	memset(f3.hpc, 0, sizeof(f3.hpc));
	memset(f3.hcnt, 0, sizeof(f3.hcnt));
	for (i = 0; i < ns; i++) {
		bool seen = false;

		for (j = 0; j < i; j++)
			if (spc[j] == spc[i])
				seen = true;
		if (seen)
			continue;
		pc = 0;
		for (j = 0; j < ns; j++)
			if (spc[j] == spc[i])
				pc++;
		/* insert into the top six by count */
		for (j = 0; j < 6; j++)
			if (pc > f3.hcnt[j]) {
				for (k = 5; k > j; k--) {
					f3.hpc[k] = f3.hpc[k - 1];
					f3.hcnt[k] = f3.hcnt[k - 1];
				}
				f3.hpc[j] = spc[i];
				f3.hcnt[j] = pc;
				break;
			}
	}
	f3.hn = ns;
	f3.m2sel = 10;
	return 0;
}

/* f3coreA..F (request 16 follow-up, run 57): read-only dump of 8 words each from core memory: A 0x80009c40, B 0x80009c60, C 0x80009c80, D 0x80009ca0 (the hot loop at ~0x80009c74),
 * E 0x8000a000, F 0x8000a020 (the data the loop works on). Slave-port reads only. */
static int f3_core(int idx)
{
	static const u32 base[6] = { 0x80009c40, 0x80009c60, 0x80009c80, 0x80009ca0, 0x8000a000, 0x8000a020 };
	u32 i;
	int ret;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	memset(f3.m2, 0, sizeof(f3.m2));
	for (i = 0; i < 8; i++) {
		ret = f3_mread(base[idx] + 4 * i, &f3.m2[i]);
		if (ret)
			return fail(ret, "f3core-read");
	}
	f3.m2sel = 11 + idx;
	return 0;
}

/* f3tb (request 16 T1): the whole AIC timebase page 0x20e101000 (64 words) read twice 1 ms apart. m2 = nonzero words (first read), changed words, first changed
 * offset, its first value, its second value, first nonzero offset, its value, OR of all words. Read-only. */
static int f3_tb(void)
{
	void __iomem *t;
	u32 a[64], b[64], i, nz = 0, ch = 0, orr = 0, fch = 0xffffffff, fnz = 0xffffffff;

	if (state != ST_IDENTIFIED)
		return -EBUSY;
	t = ioremap_np(0x20e101000ULL, 0x1000);
	if (!t)
		return fail(-ENOMEM, "f3tb-map");
	for (i = 0; i < 64; i++)
		a[i] = readl(t + 4 * i);
	msleep(1);
	for (i = 0; i < 64; i++)
		b[i] = readl(t + 4 * i);
	iounmap(t);
	memset(f3.m2, 0, sizeof(f3.m2));
	for (i = 0; i < 64; i++) {
		orr |= a[i] | b[i];
		if (a[i]) {
			nz++;
			if (fnz == 0xffffffff)
				fnz = i;
		}
		if (a[i] != b[i]) {
			ch++;
			if (fch == 0xffffffff)
				fch = i;
		}
	}
	f3.m2[0] = nz;
	f3.m2[1] = ch;
	f3.m2[2] = fch == 0xffffffff ? fch : 4 * fch;
	f3.m2[3] = fch == 0xffffffff ? 0 : a[fch];
	f3.m2[4] = fch == 0xffffffff ? 0 : b[fch];
	f3.m2[5] = fnz == 0xffffffff ? fnz : 4 * fnz;
	f3.m2[6] = fnz == 0xffffffff ? 0 : a[fnz];
	f3.m2[7] = orr;
	f3.m2sel = 20;
	f3.show = true;
	return 0;
}

/* f3usc (request 16 U1): RGX 0xe100 + 8i and 0xe200 + 8i, i = 0..31 (the USC exception/state slots Apple's failure dump walks), through a temporary mapping (core_regs only covers 0x4000).
 * m2 = [count with bit 0 set at 0xe1xx, first such slot, its value, same for 0xe2xx x3, OR of all 0xe1xx values] and m2[7] = OR of all 0xe2xx values. Read-only, state 1 only. */
static int f3_usc(void)
{
	void __iomem *t;
	u32 i, base, cnt, first, fv, orr, k;

	if (state != ST_IDENTIFIED)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "f3usc-not-state-1");
	t = ioremap_np(CORE_BASE + 0xe000, 0x1000);
	if (!t)
		return fail(-ENOMEM, "f3usc-map");
	memset(f3.m2, 0, sizeof(f3.m2));
	for (k = 0; k < 2; k++) {
		base = k ? 0x200 : 0x100;
		cnt = 0;
		first = 0xffffffff;
		fv = 0;
		orr = 0;
		for (i = 0; i < 32; i++) {
			u32 v = readl(t + base + 8 * i);

			orr |= v;
			if ((v & 1) && first == 0xffffffff) {
				first = i;
				fv = v;
			}
			if (v & 1)
				cnt++;
		}
		f3.m2[3 * k] = cnt;
		f3.m2[3 * k + 1] = first;
		f3.m2[3 * k + 2] = fv;
		f3.m2[6 + k] = orr;
	}
	iounmap(t);
	f3.m2sel = 21;
	return 0;
}

/* f3halt (request 16 H1): halt thread 0 with Apple's stop write (META TXENABLE 0x04800000 <- 0xfffffffe through the slave-port write sequence), then read TXENABLE, TXSTATUS, PC (TXUXXRXRQ
 * 0x00010005) and PCX (0x00010015). m2 = txenable-after, txstatus, pc, pcx, then pc again 10 ms later, err. One-shot: the run ends with this thread stopped. */
static int f3_creg(u32 req, u32 *out)
{
	u32 k, v = 0;
	int ret = f3_mwrite(0x0480fff8, req);

	if (ret)
		return ret;
	for (k = 0; k < 100; k++) {
		ret = f3_mread(0x0480fff8, &v);
		if (ret)
			return ret;
		if (v & 0x80000000U)
			break;
	}
	if (k == 100)
		return -ETIMEDOUT;
	return f3_mread(0x0480fff0, out);
}

static int f3_halt(void)
{
	int ret;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	memset(f3.m2, 0, sizeof(f3.m2));
	ret = f3_mwrite(0x04800000, 0xfffffffe);
	if (ret)
		return fail(ret, "f3halt-write");
	msleep(2);
	ret = f3_mread(0x04800000, &f3.m2[0]);
	if (!ret)
		ret = f3_mread(0x04800010, &f3.m2[1]);
	if (!ret)
		ret = f3_creg(0x00010005, &f3.m2[2]);
	if (!ret)
		ret = f3_creg(0x00010015, &f3.m2[3]);
	msleep(10);
	if (!ret)
		ret = f3_creg(0x00010005, &f3.m2[4]);
	if (ret)
		return fail(ret, "f3halt-read");
	f3.m2sel = 22;
	return 0;
}

/* f3t1 (request 17 R1): thread 1 state: T1ENABLE 0x04801000, T1STATUS 0x04801010, PC through the core-register port (TXUXXRXRQ 0x00011005 = thread 1, unit PC, read) twice, 10 ms apart.
 * m2 = t1enable, t1status, pc, pc, 0, 0, 0, 0. Read-only. */
static int f3_t1(void)
{
	int ret;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	memset(f3.m2, 0, sizeof(f3.m2));
	ret = f3_mread(0x04801000, &f3.m2[0]);
	if (!ret)
		ret = f3_mread(0x04801010, &f3.m2[1]);
	if (!ret)
		ret = f3_creg(0x00011005, &f3.m2[2]);
	msleep(10);
	if (!ret)
		ret = f3_creg(0x00011005, &f3.m2[3]);
	if (ret)
		return fail(ret, "f3t1-read");
	f3.m2sel = 23;
	return 0;
}

/* f3kick (request 17 K1): Apple's doorbell with empty queues: Fender +0x14 <- 7 (clear all status), GPC state must be 1, then ONE write RGX 0xb00 (MTS_SCHEDULE) <- 0x10
 * (TASK_COUNTED, DM0, context 0, priority 0). Never before the firmware had its chance to post alive (run it after the poll). m2 = fender+0x14 before, after, gpc state, event write index. */
static int f3_kick(void)
{
	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "f3kick-not-state-1");
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = readl(gpc_regs + 0x14);
	writel(7, gpc_regs + 0x14);
	mb();
	f3.m2[1] = readl(gpc_regs + 0x14);
	f3.m2[2] = readl(gpc_regs + GPC_STATE);
	mb();
	writel(0x10, core_regs + 0xb00);
	mb();
	msleep(50);
	f3.m2[3] = f3_rd(f3.ev_ctl + 0x10);
	f3.m2sel = 24;
	return 0;
}

/* f3t1start (K2): emulate the LDR START_THREADS record for thread 1 through the core-register port, as DDK/Apple's loader would: write data to TXUXXRXDT (0x0480fff0), then the request to
 * TXUXXRXRQ (0x0480fff8) with RDnWR clear (thread 1 = bits 15:12, register bits 11:4, unit bits 3:0): A0StP (unit 3, reg 0) <- 0x8000b3c8, PC (unit 5) <- 0x20000000; read both back;
 * then TXENABLE of thread 1 (0x04801000) <- (value | 1). Never touches thread 0. m2 = pc readback, sp readback, t1enable after, t1status after, t1 pc after 5 ms, after 50 ms, event write idx, err. */
static int f3_t1start(void)
{
	u32 v;
	int ret;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	memset(f3.m2, 0, sizeof(f3.m2));
	ret = f3_mread(0x04801000, &v);
	if (ret)
		return fail(ret, "f3t1s-read");
	if (v & 1)
		return fail(-EBUSY, "f3t1s-already-enabled");
	ret = f3_mwrite(0x0480fff0, 0x8000b3c8);
	if (!ret)
		ret = f3_mwrite(0x0480fff8, 0x00001003);
	if (!ret)
		ret = f3_mwrite(0x0480fff0, 0x20000000);
	if (!ret)
		ret = f3_mwrite(0x0480fff8, 0x00001005);
	if (ret)
		return fail(ret, "f3t1s-write");
	ret = f3_creg(0x00011005, &f3.m2[0]);
	if (!ret)
		ret = f3_creg(0x00011003, &f3.m2[1]);
	if (ret)
		return fail(ret, "f3t1s-readback");
	ret = f3_mwrite(0x04801000, v | 1);
	if (ret)
		return fail(ret, "f3t1s-enable");
	msleep(5);
	(void)f3_mread(0x04801000, &f3.m2[2]);
	(void)f3_mread(0x04801010, &f3.m2[3]);
	(void)f3_creg(0x00011005, &f3.m2[4]);
	msleep(45);
	(void)f3_creg(0x00011005, &f3.m2[5]);
	f3.m2[6] = f3_rd(f3.ev_ctl + 0x10);
	f3.m2sel = 25;
	return 0;
}

/* f3slc (request 18 E0): was the alive record posted and parked in the SLC? Our host reads uncached DRAM while the firmware's pages (valid-only PTEs, no SLC bypass) are write-back through the SLC.
 * Reads the AIC SW-int words for IRQ 138 (0x20e104010 and 0x20e104210), the event write index; flushes the SLC (RGX 0x3818 <- 1, SLC_CTRL_FLUSH_INVAL ALL), polls RGX 0x3898 & 0xff == 0xff
 * (bounded, 1 ms steps, 200 ms), then re-reads the event write index and its first record word and diffs the heap again.
 * m2 = aic0x10, aic0x210, wr before, 0x3898 after, poll iterations, wr after, record type, changed heap words after. */
static int f3_slc(void)
{
	void __iomem *t;
	u32 i, v = 0;
	int ret;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "f3slc-not-state-1");
	memset(f3.m2, 0, sizeof(f3.m2));
	t = ioremap_np(0x20e104000ULL, 0x1000);
	if (!t)
		return fail(-ENOMEM, "f3slc-map");
	f3.m2[0] = readl(t + 0x10);
	f3.m2[1] = readl(t + 0x210);
	iounmap(t);
	f3.m2[2] = f3_rd(f3.ev_ctl + 0x10);
	writel(1, core_regs + 0x3818);
	mb();
	for (i = 0; i < 200; i++) {
		v = readl(core_regs + 0x3898);
		if ((v & 0xff) == 0xff)
			break;
		msleep(1);
	}
	f3.m2[3] = v;
	f3.m2[4] = i;
	msleep(5);
	f3.m2[5] = f3_rd(f3.ev_ctl + 0x10);
	f3.m2[6] = f3_rd(f3.ev_buf);
	ret = f3_sum();
	if (ret)
		return ret;
	f3.m2[7] = f3.chg;
	f3.m2sel = 26;
	return 0;
}

/* Device-control ring (request 19): 20-byte entries {type, arg, 0, 0, 0}; consumer at ctl +0 (firmware), producer at ctl +0x10 (host); order: entry, wmb, producer, wmb, Fender +0x14 <- 7,
 * RGX 0xb00 <- 0x10 (MTS_SCHEDULE DM0). Needs the alive record to have been seen (f3poll). Completion = the firmware moves the consumer. */
/* Apple's doorbell with reads around it (request 21 N1): n1 = Fender +0x8 (KICK_STATUS) before the +0x14 ack, after it, after the MTS write; RGX 0xba8, 0xba0, 0xb98 right after the MTS write;
 * 0xba8 and GPC state 10 ms later. All plain reads. */
static void f3_dc_kick(u32 val)
{
	f3.n2[0] = readl(core_regs + 0xb08);
	f3.n2[1] = readl(core_regs + 0xb10);
	f3.n2[2] = readl(core_regs + 0xb20);
	f3.n1[0] = readl(gpc_regs + 0x8);
	writel(7, gpc_regs + 0x14);
	mb();
	f3.n1[1] = readl(gpc_regs + 0x8);
	writel(val, core_regs + 0xb00);
	mb();
	f3.n2[3] = readl(core_regs + 0xb08);
	f3.n2[4] = readl(core_regs + 0xb10);
	f3.n2[5] = readl(core_regs + 0xb20);
	f3.n1[2] = readl(gpc_regs + 0x8);
	f3.n1[3] = readl(core_regs + 0xba8);
	f3.n1[4] = readl(core_regs + 0xba0);
	f3.n1[5] = readl(core_regs + 0xb98);
	mdelay(10);
	f3.n2[6] = readl(core_regs + 0xb08);
	f3.n2[7] = readl(core_regs + 0xb10);
	f3.n1[6] = readl(core_regs + 0xba8);
	f3.n1[7] = readl(gpc_regs + GPC_STATE);
	f3.dc_ms = 0;
}

static int f3_dc_submit(u32 type, u32 arg)
{
	u32 cons, prod, e[5] = { type, arg, 0, 0, 0 }, i;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.wr)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "f3dc-not-state-1");
	cons = f3_rd(F3_DC_CTL);
	prod = f3_rd(F3_DC_CTL + 0x10);
	if (cons == ((prod + 1) & 0xff))
		return fail(-EBUSY, "f3dc-ring-full");
	for (i = 0; i < 5; i++)
		writel(e[i], f3.cpu + F3_DC_BUF + prod * 20 + 4 * i);
	wmb();
	f3.dc_prod = (prod + 1) & 0xff;
	writel(f3.dc_prod, f3.cpu + F3_DC_CTL + 0x10);
	wmb();
	if (!f3.dc_nokick)
		f3_dc_kick(0x10);
	return 0;
}

/* f3dcE (C1): the empty command-list commit, type 8 (PerfCtrSamplerCommitCounterList) with state +0x1020 = 0 (payload size / 32 = 0). */
static int f3_dc_empty(void)
{
	if (!f3.loaded)
		return -EBUSY;
	writel(0, f3.cpu + 0x24000 + 0x1020);
	wmb();
	return f3_dc_submit(8, 0);
}

/* f3dcQ (request 27 W1): queue the empty type-8 entry WITHOUT any doorbell (Fender +0x14 and MTS stay untouched), so a later non-counted kick (f3dcN = 0, f3dcN1 = 1, f3dcN2 = 2: the firmware's own self-kick values) meets a
 * clean MTS. Pair it with f3s1b (one pending slave-port request as the wake detector). */
static int f3_dcQ(void)
{
	int ret;

	f3.dc_nokick = true;
	ret = f3_dc_empty();
	f3.dc_nokick = false;
	return ret;
}

/* f3dcS (C2): load slot 1: MMU_ROOT[1] = our page catalogue, TAG_HOST[1] = 0x00400000, then type 3 (DeviceSetGARTPhysical) with arg 1; the firmware copies the tag into TAG_SEEN[1]. */
static int f3_dc_slot(void)
{
	if (!f3.loaded)
		return -EBUSY;
	f3_put64(F3_MMU_ROOT + 8, f3.dma + F3_PC);
	writel(0x00400000, f3.cpu + F3_TAG_HOST + 4);
	wmb();
	return f3_dc_submit(3, 1);
}

/* f3dcK: the doorbell again without a new entry (N2 repeats the kick after writing 0xbc8). f3n1: the n1 readings of the last doorbell. f3bc8 (N2, HOST WRITE): RGX 0xbc8 <- 1 (DM0 only), read back,
 * with 0xba8 and 0xbb0; m2 = 0xbc8 before, after write, after 10 ms, 0xba8, 0xbb0. Apple's host never writes 0xbc8 (request 21). */
static int f3_dcK(u32 val)
{
	if (state != ST_IDENTIFIED || !f3.loaded || !f3.wr)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "f3dcK-not-state-1");
	f3_dc_kick(val);
	return 0;
}

static int f3_n1(void)
{
	memcpy(f3.m2, f3.n1, sizeof(f3.m2));
	f3.m2sel = 30;
	return 0;
}

/* f3b08w / f3b08p (request 23 L1, HOST WRITE of RGX 0xb08): the firmware zeroes 0xb08 before every sleep, so a nonzero value written here returns to 0 once thread 0 runs its loop again (its own self-value is 2).
 * f3b08w: m2 = 0xb08 before, after the write, 0xb10, 0xb20. f3b08p: poll up to 250 ms per call (repeat 120x for 30 s); m2 = 0xb08 now, ms since the write until first seen 0 (0xffffffff = not yet), total ms polled, 0xb10. */
static int f3_b08w(void)
{
	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "f3b08w-not-state-1");
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = readl(core_regs + 0xb08);
	writel(2, core_regs + 0xb08);
	mb();
	f3.m2[1] = readl(core_regs + 0xb08);
	f3.m2[2] = readl(core_regs + 0xb10);
	f3.m2[3] = readl(core_regs + 0xb20);
	f3.b08_ms = 0;
	f3.b08_zero = 0xffffffffu;
	f3.m2sel = 33;
	return 0;
}

static int f3_b08p(void)
{
	u32 i, v = 0;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 250; i++) {
		v = readl(core_regs + 0xb08);
		if (!v && f3.b08_zero == 0xffffffffu)
			f3.b08_zero = f3.b08_ms + i;
		msleep(1);
	}
	f3.b08_ms += i;
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = v;
	f3.m2[1] = f3.b08_zero;
	f3.m2[2] = f3.b08_ms;
	f3.m2[3] = readl(core_regs + 0xb10);
	f3.m2sel = 33;
	return 0;
}

/* Request 24 S1/S2. f3s1a (read-only): m2 = MSLVCTRL1 0xa18, MSLVIRQSTATUS 0xac8, MSLVIRQENABLE 0xad0, level 0xad8, MSLVCTRL0 0xa10, EVENT_STATUS 0x130, TIMER 0x160, MTS 0xb10.
 * f3s1b: issues ONE slave-port read request (T0 TXENABLE) without waiting, then polls MSLVCTRL1 for 250 ms per call (repeat): if READY (bit 24) ever rises the request completed, i.e. META woke;
 * m2 = 0xa18 now, ms of first READY (0xffffffff none), total ms, 0xac8, data 0xa00. f3s2 (HOST WRITE): MSLVIRQSTATUS 0xac8 <- 0xfffffffb (Apple/upstream clear of TRIGVECT2 bit 2), read back, the doorbell
 * (MTS_SCHEDULE 0x10), then poll 0xac8 bit 2 for 1 s: m2 = 0xac8 before, after clear, ms to bit 2 (0xffffffff none), 0xac8 last, 0xad0, 0xb10. */
static int f3_s1a(void)
{
	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = readl(core_regs + MSLVCTRL1);
	f3.m2[1] = readl(core_regs + 0xac8);
	f3.m2[2] = readl(core_regs + 0xad0);
	f3.m2[3] = readl(core_regs + 0xad8);
	f3.m2[4] = readl(core_regs + MSLVCTRL0);
	f3.m2[5] = readl(core_regs + 0x130);
	f3.m2[6] = readl(core_regs + 0x160);
	f3.m2[7] = readl(core_regs + 0xb10);
	f3.m2sel = 34;
	return 0;
}

static int f3_s1b(void)
{
	u32 i, c1 = 0;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	if (!f3.s1_issued) {
		f3.s1_issued = true;
		f3.s1_ms = 0;
		f3.s1_ready = 0xffffffffu;
		writel(0x04800000U | 1U, core_regs + MSLVCTRL0);
		mb();
		(void)readl(core_regs + MSLVCTRL0);
	}
	for (i = 0; i < 250; i++) {
		c1 = readl(core_regs + MSLVCTRL1);
		if ((c1 & 0x01000000U) && f3.s1_ready == 0xffffffffu)
			f3.s1_ready = f3.s1_ms + i;
		msleep(1);
	}
	f3.s1_ms += i;
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = c1;
	f3.m2[1] = f3.s1_ready;
	f3.m2[2] = f3.s1_ms;
	f3.m2[3] = readl(core_regs + 0xac8);
	f3.m2[4] = readl(core_regs + MSLVDATAX);
	f3.m2sel = 35;
	return 0;
}

static int f3_s2(void)
{
	u32 i, v = 0, hit = 0xffffffffu;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.wr)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "f3s2-not-state-1");
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = readl(core_regs + 0xac8);
	writel(0xfffffffbU, core_regs + 0xac8);
	mb();
	f3.m2[1] = readl(core_regs + 0xac8);
	f3_dc_kick(0x10);
	for (i = 0; i < 1000; i++) {
		v = readl(core_regs + 0xac8);
		if ((v & 4) && hit == 0xffffffffu)
			hit = i;
		msleep(1);
	}
	f3.m2[2] = hit;
	f3.m2[3] = v;
	f3.m2[4] = readl(core_regs + 0xad0);
	f3.m2[5] = readl(core_regs + 0xb10);
	f3.m2sel = 36;
	return 0;
}

/* f3c1 (request 26 C1, read-only): is the GPU clock still on after alive? m2 = PMGR PS_GFX 0x20320 (bits 7:4 actual: 0xf on, 4 clock-gated), PMGR 0x5004 (bit 30 PLL lock), PMGR 0x5018, PMGR MISC_ACG 0x32000,
 * Fender +0 (bit 29 SNOOP), Fender +8 (KICK_STATUS), RGX CLK_STATUS 0x0008, Fender +0x1000 (GPC state). State 1 only. */
static int f3_c1(void)
{
	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "f3c1-not-state-1");
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = readl(pmgr + PM_GFX_PS);
	f3.m2[1] = readl(pmgr + 0x5004);
	f3.m2[2] = readl(pmgr + 0x5018);
	f3.m2[3] = readl(pmgr + PM_MISCACG);
	f3.m2[4] = readl(gpc_regs + 0x0);
	f3.m2[5] = readl(gpc_regs + 0x8);
	f3.m2[6] = readl(core_regs + 0x0008);
	f3.m2[7] = readl(gpc_regs + GPC_STATE);
	f3.m2sel = 37;
	return 0;
}

/* f3x1a / f3x1b (request 28 X1, read-only fault census, state 1): A m2 = EVENT_STATUS 0x130, BANK0 0x12b0 / 0x12b8, BANK1 0x12c0 / 0x12c8, BIF_MMU_STATUS 0x12d0, TEXAS 0x1430 / 0x1438;
 * B m2 = 0x1288, 0x1290, 0x13e0, 0xb50, 0xb54 (garten fence config upper half), 0x1200 (BIF_CAT_BASE0), 0x130 again, 0xb10. */
static int f3_x1(int which)
{
	static const u16 off[2][8] = {{0x130, 0x12b0, 0x12b8, 0x12c0, 0x12c8, 0x12d0, 0x1430, 0x1438}, {0x1288, 0x1290, 0x13e0, 0xb50, 0xb54, 0x1200, 0x130, 0xb10}};
	int i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "f3x1-not-state-1");
	for (i = 0; i < 8; i++)
		f3.m2[i] = readl(core_regs + off[which][i]);
	f3.m2sel = 38 + which;
	return 0;
}

/* f3x1c: the high words of the fault request registers (run 81: 0x12c8 = 0xc000df80, high word unread): m2 = 0x12b4, 0x12bc, 0x12c4, 0x12cc, 0x12d4, 0x1434, 0x143c, 0x1294. Read-only. */
static int f3_x1c(void)
{
	static const u16 off[8] = { 0x12b4, 0x12bc, 0x12c4, 0x12cc, 0x12d4, 0x1434, 0x143c, 0x1294 };
	int i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "f3x1c-not-state-1");
	for (i = 0; i < 8; i++)
		f3.m2[i] = readl(core_regs + off[i]);
	f3.m2sel = 40;
	return 0;
}

/* f3clr (request 29 E1, HOST WRITE): the firmware's own event clear, RGX EVENT_CLEAR 0x138 <- 0x200 (MMU_PAGE_FAULT), then read EVENT_STATUS 0x130, BANK1 0x12c0 / 0x12c8, 0xb10, 0xb98, 0xbb0. State 1 only.
 * m2 = 0x130 before, 0x130 after, 0x12c0 after, 0x12c8 after, 0xb10, 0xb98, 0xbb0, 0x138 read. */
static int f3_clr(void)
{
	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "f3clr-not-state-1");
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = readl(core_regs + 0x130);
	writel(0x200, core_regs + 0x138);
	mb();
	mdelay(5);
	f3.m2[1] = readl(core_regs + 0x130);
	f3.m2[2] = readl(core_regs + 0x12c0);
	f3.m2[3] = readl(core_regs + 0x12c8);
	f3.m2[4] = readl(core_regs + 0xb10);
	f3.m2[5] = readl(core_regs + 0xb98);
	f3.m2[6] = readl(core_regs + 0xbb0);
	f3.m2[7] = readl(core_regs + 0x138);
	f3.m2sel = 41;
	return 0;
}

/* f3ctl (Orchard E5 notes sec. 6.3): the firmware-side effects of command 8, read-only: m2 = CONTROL (state) +0x1020, +0x1024 (counted up by the A9 firmware's handler), root +0x498, root +0x1480 (copy of +0x1020),
 * DC consumer, DC producer, CONTROL +0x1028, +0x1030. */
static int f3_ctl(void)
{
	if (!f3.loaded)
		return -EBUSY;
	f3.m2[0] = f3_rd(0x24000 + 0x1020);
	f3.m2[1] = f3_rd(0x24000 + 0x1024);
	f3.m2[2] = f3_rd(0x22000 + 0x498);
	f3.m2[3] = f3_rd(0x22000 + 0x1480);
	f3.m2[4] = f3_rd(F3_DC_CTL);
	f3.m2[5] = f3_rd(F3_DC_CTL + 0x10);
	f3.m2[6] = f3_rd(0x24000 + 0x1028);
	f3.m2[7] = f3_rd(0x24000 + 0x1030);
	f3.m2sel = 42;
	return 0;
}

/* f3j0 (request 30 J0): CL-lane plumbing without a job. Initialises one compute channel page (A9/Orchard layout, request 30 t2) at heap offset 0x130000 (fwaddr 0xc0130000), queues the CL entry
 * {2, channel fwaddr, end = 0, 0, 0} (producer + 1, channel +0x140 = 0 so no new record), then Fender +0x14 <- 7 and MTS_SCHEDULE 0xb00 <- 0x12 (counted DM2). Nothing is executed (end 0).
 * f3j0p polls the CL consumer 250 ms per call and drains the event ring: m2 = CL consumer, producer, ch +0x100, ch +0x140, ch +0x940, ch +0x944, EVENT_STATUS 0x130, 0x12c0. Needs blob header word +56 = 1. */
static int f3_j0(void)
{
	u32 fw = 0xc0000000u | F3_CHAN, o, prod, cons;
	int i;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.job || !f3.wr)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "f3j0-not-state-1");
	memset(f3.cpu + F3_CHAN, 0, 0x1000);
	writel(fw + 0x100, f3.cpu + F3_CHAN + 0x000);
	writel(fw + 0x200, f3.cpu + F3_CHAN + 0x004);
	writel(fw + 0x900, f3.cpu + F3_CHAN + 0x008);
	writel(4, f3.cpu + F3_CHAN + 0x00c);
	writel(0xffffffffu, f3.cpu + F3_CHAN + 0x018);
	writel(16, f3.cpu + F3_CHAN + 0x150);
	writel(fw + 0x900, f3.cpu + F3_CHAN + 0x904);
	f3_put64(F3_CHAN + 0x980 + 0x30, 1);
	f3_put64(F3_CHAN + 0x980 + 0x48, ~0ULL);
	writel(0xffffffffu, f3.cpu + F3_CHAN + 0x980 + 0x50);
	for (o = 0x70; o <= 0x260; o += 0x10)
		writel(0xf, f3.cpu + F3_CHAN + 0x980 + o + 8);
	cons = f3_rd(F3_CL_CTL);
	prod = f3_rd(F3_CL_CTL + 0x10);
	if (cons == ((prod + 1) & 0xff))
		return fail(-EBUSY, "f3j0-ring-full");
	{
		u32 e[5] = { 2, fw, 0, 0, 0 };

		for (i = 0; i < 5; i++)
			writel(e[i], f3.cpu + F3_CL_BUF + prod * 20 + 4 * i);
	}
	wmb();
	f3.cl_prod = (prod + 1) & 0xff;
	writel(f3.cl_prod, f3.cpu + F3_CL_CTL + 0x10);
	wmb();
	f3_dc_kick(0x12);
	f3.cl_ms = 0;
	return 0;
}

static int f3_j0p(void)
{
	u32 i, c = 0;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.job)
		return -EBUSY;
	for (i = 0; i < 250; i++) {
		c = f3_rd(F3_CL_CTL);
		if (c == f3.cl_prod)
			break;
		msleep(1);
	}
	f3.cl_ms += i;
	f3.wr = f3_rd(f3.ev_ctl + 0x10);
	writel(f3.wr & 0xff, f3.cpu + f3.ev_ctl);
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = c;
	f3.m2[1] = f3.cl_prod;
	f3.m2[2] = f3_rd(F3_CHAN + 0x100);
	f3.m2[3] = f3_rd(F3_CHAN + 0x140);
	f3.m2[4] = f3_rd(F3_CHAN + 0x940);
	f3.m2[5] = f3_rd(F3_CHAN + 0x944);
	f3.m2[6] = readl(core_regs + 0x130);
	f3.m2[7] = readl(core_regs + 0x12c0);
	f3.m2sel = 43;
	return 0;
}

/* f3j1 (request 31/32 J1, the empty compute job): builds the A9/J81 channel page (request 30 t2), the 0x290-byte record (request 31 t1), the 39-word microsequence (t2) and ring[0], copies the payload (CDM control stream, PDS
 * fence-terminate program) from the blob header into its pages, then queues the CL entry {2, channel fwaddr, end = 1}, channel +0x140 = 1 before the producer, Fender +0x14 <- 7, 0xb00 <- 0x12. seq = 1, slot = 1.
 * Needs blob header word +56 = 1 and a 'J1PL' payload. f3j1p polls: m2 = CL consumer, producer, stamp +0x940, +0x944, watermark +0x100, +0x140, EVENT_STATUS 0x130, BANK0 0x12b0. */
static u32 f3_root(u32 off);	/* h98: defined with F3_META below */
/* f3_job(k): job k of one run. k = 1 builds the channel (f3j1); k = 2..4 (f3jn, request 40) keep the channel page (it holds the firmware's watermark +0x100 and the stamps +0x940/+0x944), copy payload k from its blob header page, rewrite the microsequence/W with seq = k, ring slot (k - 1) % 16, host watermark k % 16 and CL end k % 16. Refuses unless the previous job is done (consumer == producer, stamp == k - 1). */
static int f3_job(u32 k)
{
	u32 fw = f3_root(F3_CHAN), w = fw + 0x400, g = 0xc002a000u + 0x720, slot = 1, seq = k;
	u32 slen, plen, i, prod, cons, e[5], hdr = k == 1 ? F3_HDR : F3_BLOB + (k - 2) * 0x2000u;
	u64 stream_va = 0x200000, hdesc;
	u32 w244;
	u8 *ch = f3.cpu + F3_CHAN, *work = ch + 0x400;
	static u32 useq[2048];
	int n = 0, nw = 39, pad = 0;
	u32 ub = fw + 0x800;	/* microsequence fwaddr: the channel page, or (h88, more than 5 pad copies) the free pages at F3_CHAN + 0x1000 */

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.job || !f3.payload || !f3.wr)
		return -EBUSY;
	if (f3_rd(F3_FLAGS) & 1) {	/* useqpad: copies of the start timestamp op, count in F3_FLAGS + 4 (0 = 5), at most 400 */
		pad = f3_rd(F3_FLAGS + 4);
		if (!pad)
			pad = 5;
		if (pad > 400)
			pad = 400;
	}
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "f3j1-not-state-1");
	if (k > 1) {
		if (!f3.j2 || k > 4 || k > f3_rd(F3_HDR + 60) || f3.seq != k - 1 || f3_rd(hdr + F3_J2) != 0x4C50324A)
			return fail(-EINVAL, "f3jn-job");
		if (f3_rd(F3_CL_CTL) != f3.cl_prod || f3_rd(F3_CHAN + 0x944) != k - 1)
			return fail(-EBUSY, "f3jn-prev-not-done");
		f3_drain();
	}
	if (f3.j2) {	/* J2: kernel job; payload block at F3_J2 */
		u32 ulen = f3_rd(hdr + F3_J2 + 0xc), ib = hdr + F3_J2;

		slen = f3_rd(ib + 4);
		plen = f3_rd(ib + 8);
		if (slen > 0x80 || plen > 0x40 || ulen > 0x1000 || !slen || !plen)
			return fail(-EINVAL, "f3j2-payload-size");
		memset(f3.cpu + F3_STREAM, 0, 0x1000);
		memset(f3.cpu + F3_PDSPG, 0, 0x1000);
		memset(f3.cpu + F3_USCPG, 0, 0x1000);
		memset(f3.cpu + F3_OUTPG, 0, 0x1000);
		memcpy(f3.cpu + F3_STREAM, f3.cpu + ib + 0x40, slen);
		memcpy(f3.cpu + F3_PDSPG, f3.cpu + ib + 0xc0, plen);
		memcpy(f3.cpu + F3_USCPG, f3.cpu + (ulen > 0x300 ? hdr + 0x1000 : ib + 0x100), ulen);
		for (i = 0; i < 1024; i++)	/* library tests: the whole output page holds the sentinel */
			writel(f3_rd(ib + 0x20), f3.cpu + F3_OUTPG + 4 * i);
		wmb();
	} else {
	slen = f3_rd(hdr + F3_PAYLOAD + 4);
	plen = f3_rd(hdr + F3_PAYLOAD + 8);
	if (slen > 0x100 || plen > 0x300 || !slen || !plen)
		return fail(-EINVAL, "f3j1-payload-size");
	memset(f3.cpu + F3_STREAM, 0, 0x1000);
	memset(f3.cpu + F3_PDSPG, 0, 0x1000);
	memcpy(f3.cpu + F3_STREAM, f3.cpu + hdr + F3_PAYLOAD + 0x40, slen);
	memcpy(f3.cpu + F3_PDSPG, f3.cpu + hdr + F3_PAYLOAD + 0x140, plen);
	}
	if (k == 1) {	/* the channel page is built once; jobs 2..4 keep it */
	memset(ch, 0, 0x1000);
	writel(fw + 0x100, ch + 0x000);
	writel(fw + 0x200, ch + 0x004);
	writel(fw + 0x900, ch + 0x008);
	writel(4, ch + 0x00c);
	writel(0xffffffffu, ch + 0x018);
	writel(16, ch + 0x150);
	writel(fw + 0x900, ch + 0x904);
	f3_put64(F3_CHAN + 0x980 + 0x30, 1);
	f3_put64(F3_CHAN + 0x980 + 0x48, ~0ULL);
	writel(0xffffffffu, ch + 0x980 + 0x50);
	for (i = 0x70; i <= 0x260; i += 0x10)
		writel(0xf, ch + 0x980 + i + 8);
	}
	/* microsequence (39 words, request 31 t2) */
	{
		const u32 u[39] = {
			0x32, w + 0x10, w + 0x60, g, fw, slot, 0, 0, 0, w + 0x1e8, 0, 0, seq,
			0x80000018, w + 0x278, w + 0x280, w + 0x280, seq,
			0x101, 0x004a000a, 1, 1,
			0x18, w + 0x278, w + 0x280, w + 0x284, seq,
			0x33, g, fw, slot, w + 0x1e8, 0, 0, seq, fw + 0x944, seq, (u32)-0x6c,
			0x40000017,
		};

		for (n = 0; n < 18; n++)
			useq[n] = u[n];
		/* useqpad (request 54, h87): pad copies of the start timestamp op (words 13..17) before 0x101: more firmware path time between the CDM kick and the finish op. The finish op's last operand is a byte offset back to the sequence start: it grows with the op's position. */
		for (i = 0; i < pad; i++)
			for (n = 0; n < 5; n++)
				useq[18 + 5 * i + n] = u[13 + n];
		for (n = 18; n < 39; n++)
			useq[n + 5 * pad] = u[n];
		nw = 39 + 5 * pad;
		if (pad)
			useq[37 + 5 * pad] = (u32)-(4 * (27 + 5 * pad));
	}
	if (f3_rd(F3_FLAGS) & 8) {	/* h100 useqwait (request 63 W1, blob flag bit 3): op 0xa on RGX CLK_STATUS 0x0008 before the end timestamp and the finish; mask in header +0x3f8 (0 = 0x400, USC_RUNNING must be 0) */
		u32 at = 22 + 5 * pad;			/* the first word after {0x101, 0x004a000a, 1, 1} */
		u32 mask = f3_rd(F3_FLAGS + 8);

		if (!mask)
			mask = 0x400;
		memmove(&useq[at + 3], &useq[at], 4 * (nw - at));
		useq[at] = 0x0008u << 12 | 0xa;		/* poll: (RGX[0x0008] & mask) == value */
		useq[at + 1] = mask;
		useq[at + 2] = 0;
		nw += 3;
		useq[nw - 2] = (u32)-(4 * (27 + 5 * pad + 3));	/* the finish's back-offset to the start op counts the three inserted words */
	}
	if (nw > 64) {	/* h88: relocate the sequence to the free heap pages 0x131000.. (mapped with the other channel pages), 2039 words at most */
		ub = fw + 0x1000;
		memset(ch + 0x1000, 0, 0x2000);
	}
	for (i = 0; i < nw; i++)
		writel(useq[i], ch + (ub - fw) + 4 * i);
	/* record W (0x290 bytes, request 31 t1) */
	writel(3, work + 0x0);
	writel(slot, work + 0x8);
	writel(fw + 0x980, work + 0xc);
	writel(0x40200003, work + 0x10);	/* c1 (request 51): Mesa's compute config[0], loaded into RGX 0x4c0 */
	writel(0, work + 0x14);
	if (f3.j2) {
		writel(f3_rd(hdr + F3_J2 + 0x3c), work + 0x18);
		w244 = f3_rd(hdr + F3_J2 + 0x38);
		hdesc = (f3_rd(hdr + F3_J2 + 0x28) | (u64)f3_rd(hdr + F3_J2 + 0x2c) << 32) & 0xffffffffULL;
		hdesc |= (f3_rd(hdr + F3_J2 + 0x30) | (u64)f3_rd(hdr + F3_J2 + 0x34) << 32) << 32;	/* code | data << 32 */
	} else {
	writel(f3_rd(hdr + F3_PAYLOAD + 0x10), work + 0x18);	/* cluster mask */
	w244 = f3_rd(hdr + F3_PAYLOAD + 0xc);
	hdesc = f3.pds_va | (f3.pds_va << 32);		/* PDS program field = code | data << 32: the HALT at 0x201000 for both */
	}
	if (f3.j2) {	/* c2: the context state buffer (Mesa: W+0x60 and W+0x20c = state + 0x6020, W+0x1ec + 8 i = state + 4 i) */
		for (i = 0; i < 6; i++) {
			writel(0x380000 + 4 * i, work + 0x1ec + 8 * i);
			writel(0, work + 0x1ec + 8 * i + 4);
		}
		f3_put64(F3_CHAN + 0x400 + 0x60, 0x380000 + 0x6020);
	} else {
		f3_put64(F3_CHAN + 0x400 + 0x60, stream_va);		/* tail */
	}
	f3_put64(F3_CHAN + 0x400 + 0x68, hdesc);		/* PDS terminate program */
	f3_put64(F3_CHAN + 0x400 + 0x70, stream_va);		/* CDM control stream base */
	writel(ub, work + 0x1e0);
	writel(nw * 4, work + 0x1e4);
	f3_put64(F3_CHAN + 0x400 + 0x20c, f3.j2 ? 0x380000 + 0x6020 : stream_va);		/* tail (c2: the state buffer) */
	f3_put64(F3_CHAN + 0x400 + 0x214, stream_va + (f3.j2 ? f3_rd(hdr + F3_J2 + 4) : f3_rd(hdr + F3_PAYLOAD + 4)) - 4);	/* c3b (request 52/53): the stream's terminate word */
	f3_put64(F3_CHAN + 0x400 + 0x21c, hdesc);		/* pds_store */
	writel(0, work + 0x224);				/* c3a (request 52): pds_store1 = 0 as Mesa (was the descriptor word) */
	f3_put64(F3_CHAN + 0x400 + 0x22c, hdesc);		/* pds_resume */
	writel(0, work + 0x234);				/* c3a: pds_resume1 = 0 */
	f3_put64(F3_CHAN + 0x400 + 0x23c, stream_va + (f3.j2 ? f3_rd(hdr + F3_J2 + 4) : f3_rd(hdr + F3_PAYLOAD + 4)) - 4);	/* c3b: terminate */
	writel(w244, work + 0x244);				/* the descriptor word (A8-family 0x00900004 first, A9 0x00a00004 second) */
	writel(fw + 0x940, work + 0x258);
	writel(fw + 0x944, work + 0x25c);
	writel(seq, work + 0x260);
	writel(seq, work + 0x270);
	writel(w, ch + 0x200 + ((seq - 1) % 16) * 4);		/* ring[0] = the record's fwaddr */
	writel(k % 16, ch + 0x140);			/* host watermark = end */
	wmb();
	cons = f3_rd(F3_CL_CTL);
	prod = f3_rd(F3_CL_CTL + 0x10);
	if (cons == ((prod + 1) & 0xff))
		return fail(-EBUSY, "f3j1-ring-full");
	e[0] = 2; e[1] = fw; e[2] = k % 16; e[3] = 0; e[4] = 0;
	for (i = 0; i < 5; i++)
		writel(e[i], f3.cpu + F3_CL_BUF + prod * 20 + 4 * i);
	wmb();
	f3.cl_prod = (prod + 1) & 0xff;
	writel(f3.cl_prod, f3.cpu + F3_CL_CTL + 0x10);
	wmb();
	f3.seq = k;
	f3_dc_kick(0x12);
	if (f3_rd(F3_FLAGS) & 16) {	/* h100 g3clk job sampler (request 63, blob flag bit 4): which CLK_STATUS bits mark resident compute work; read only, about 2.5 ms */
		u32 sm, orv = 0, n10 = 0, l10 = 0, n23 = 0, l23 = 0, t0, t1, first = 0, ii;

		t0 = readl(core_regs + 0x0160);
		for (ii = 0; ii < 1024; ii++) {
			sm = readl(core_regs + 0x0008);
			if (!ii)
				first = sm;
			orv |= sm;
			if (sm & 0x400) { n10++; l10 = ii; }
			if (sm & 0x800000) { n23++; l23 = ii; }
			udelay(2);
		}
		t1 = readl(core_regs + 0x0160);
		f3.clk[0] = orv; f3.clk[1] = n10; f3.clk[2] = l10; f3.clk[3] = n23;
		f3.clk[4] = l23; f3.clk[5] = t0; f3.clk[6] = t1; f3.clk[7] = first;
	}
	f3.cl_ms = 0;
	return 0;
}

static int f3_j1(void)
{
	return f3_job(1);
}

static int f3_jn(void)
{
	return f3_job(f3.seq + 1);
}

/* f3draw3 (HOST WRITE to the display framebuffer, no GPU access, h117): the 32 x 32 LINEAR render target of the 3D job (f3_tgt_off, blob built with J81_RT_LINEAR=1, RGBA8 bytes R, G, B, A) scaled by an integer factor to the framebuffer at (x0, y0): header +0x3c0 x0, +0x3c4 y0, +0x3c8 scale (0 = 8 -> 256 x 256 at (64, 64) when x0 = y0 = 0). Run in a step of its own after ALL GPU steps (run 6) and after g2r (SLC flush). m2 = ok, x0, y0, width, height, pixels written, first target word, scale. Label mKj (m2sel 52). */
static int f3_draw3(void)
{
	u32 x0 = f3_rd(F3_HDR + 0x3c0), y0 = f3_rd(F3_HDR + 0x3c4), sc = f3_rd(F3_HDR + 0x3c8), x, y, v, n = 0;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.gfx)
		return -EBUSY;
	if (!x0 && !y0)
		x0 = y0 = 64;
	if (!sc || sc > 16)
		sc = 8;
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[1] = x0;
	f3.m2[2] = y0;
	f3.m2[3] = fb_crumb_dev.width;
	f3.m2[4] = fb_crumb_dev.height;
	f3.m2[6] = f3_rd(f3_tgt_off);
	f3.m2[7] = sc;
	f3.m2sel = 52;
	if (!fb_crumb_dev.ok || fb_crumb_dev.width < x0 + 32 * sc || fb_crumb_dev.height < y0 + 32 * sc)
		return 0;	/* no framebuffer or too small: report ok = 0 */
	for (y = 0; y < 32 * sc; y++)
		for (x = 0; x < 32 * sc; x++) {
			v = f3_rd(f3_tgt_off + 4 * ((y / sc) * 32 + x / sc));
			__raw_writel(0xff000000u | (v & 0xff) << 16 | (v & 0xff00) | (v >> 16 & 0xff),
				     fb_crumb_dev.base + (u64)(y0 + y) * fb_crumb_dev.stride + (x0 + x) * 4);
			n++;
		}
	wmb();
	f3.m2[0] = 1;
	f3.m2[5] = n;
	return 0;
}

/* f3draw (request 40 t6, HOST WRITE to the loader framebuffer only, no GPU access): the Mandelbrot tile (output page words 0..1023 = 32 x 32 iteration counts) scaled 8x to 256 x 256 pixels at (64, 64) in the simple-framebuffer the breadcrumbs use. 32 = inside = black, else a ramp. Run it in a step of its own, after all GPU steps (run 6 hung with framebuffer writes in the same call as a Fender request). Writes only inside stride x height. m2 = ok, x0, y0, width, height, pixels written, first word, 0 (label mKj). */
static int f3_draw(void)
{
	u32 x0 = 64, y0 = 64, x, y, v, n = 0;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.j2)
		return -EBUSY;
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[1] = x0;
	f3.m2[2] = y0;
	f3.m2[3] = fb_crumb_dev.width;
	f3.m2[4] = fb_crumb_dev.height;
	f3.m2[6] = f3_rd(F3_OUTPG);
	f3.m2sel = 52;
	if (!fb_crumb_dev.ok || fb_crumb_dev.width < x0 + 256 || fb_crumb_dev.height < y0 + 256)
		return 0;	/* no framebuffer or too small: report ok = 0 */
	for (y = 0; y < 256; y++)
		for (x = 0; x < 256; x++) {
			v = f3_rd(F3_OUTPG + 4 * ((y / 8) * 32 + x / 8));
			__raw_writel(v >= 32 ? 0xff000000u : (0xff000000u | ((v * 8) << 8) | (v * 4)),
				     fb_crumb_dev.base + (u64)(y0 + y) * fb_crumb_dev.stride + (x0 + x) * 4);
			n++;
		}
	wmb();
	f3.m2[0] = 1;
	f3.m2[5] = n;
	return 0;
}

/* g0r (request 43 G0, read only): the TA and 3D lanes and the TA/3D channel objects. m2 = TA lane consumer/producer (root +0x00 ctl), 3D lane consumer/producer (root +0x08 ctl), CHANNEL 0x47 (root +0x64) +0x724 / +0x72c, CHANNEL 0x48 (root +0x68) +0x724 / +0x72c. 0xdeadbeef when a pointer is outside the heap. Label mKk (m2sel 53). */
static u32 f3_g0_word(u32 fw, u32 add)
{
	u32 off = fw & 0x00ffffffu;

	if ((fw & 0xff000000u) != 0xc0000000u || (fw & 3) || off + add + 4 > f3.heap_used)
		return 0xdeadbeef;
	return f3_rd(off + add);
}

static int f3_g0(void)
{
	u32 ta = f3_rd(F3_ROOT + 0x00), td = f3_rd(F3_ROOT + 0x08), c47 = f3_rd(F3_ROOT + 0x64), c48 = f3_rd(F3_ROOT + 0x68);

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	f3.m2[0] = f3_g0_word(ta, 0);
	f3.m2[1] = f3_g0_word(ta, 0x10);
	f3.m2[2] = f3_g0_word(td, 0);
	f3.m2[3] = f3_g0_word(td, 0x10);
	f3.m2[4] = f3_g0_word(c47, 0x724);
	f3.m2[5] = f3_g0_word(c47, 0x72c);
	f3.m2[6] = f3_g0_word(c48, 0x724);
	f3.m2[7] = f3_g0_word(c48, 0x72c);
	f3.m2sel = 53;
	return 0;
}

/* ---- Graphics G1 (request 43/45): the PM set, the TA channel and one empty TA job. Reference: Orchard s8003_pm_build / s8003_channel_init / s8003_fill_ta / s8003_job_write / s8003_publish (A9 form, 19H394 decoded in request 43 t8 and request 45 t4). Host memory only, except the Fender +0x14 = 7 and MTS 0xb00 = 0x10 doorbell in g1ta. ---- */
#define F3_META(off)	(0xc0000000u | (u32)(off))	/* heap offset -> META (firmware) address */
#define F3_METAU(off)	(0x40000000u | (u32)(off))	/* h98 (request 67): the uncached window, META segment 2 (base 0x40000000) over the same buffer; the kext's translator (va + 0x40000000) | 0x40000000, Apple's form for root objects */
/* blob flag bit 7 (0x80) selects the uncached window for the channel, pointer-ring, record and PM control addresses (g1ta, g2fr and the compute shot); the PM list pointers (f3_g1pm) stay cached as in Orchard's split. Request 67's rank 1 experiment: Apple and Orchard reach root objects uncached, we use the cached window. */
static u32 f3_root(u32 off)
{
	return (f3_rd(F3_FLAGS) & 0x80) ? F3_METAU(off) : F3_META(off);
}
/* a META address from either window, normalised to the cached one for range tests */
static u32 f3_cwin(u32 v)
{
	return (v & 0x3fffffffu) | 0xc0000000u;
}
/* h101 (request 68 rank 2, blob flag bit 9 = 0x200): the scene record index. Apple's and Orchard's working A8 path use S[1] (PM control + 0x80 + 0xc0); we used S[0] (PM control + 0x80). */
static u32 f3_recoff(void)
{
	return (f3_rd(F3_FLAGS) & 0x200) ? 0x140 : 0x80;
}
#define F3_PMAUXVA	0x101000000ULL

/* g1pm: build the PM set (2 blocks, 64 free-list pages): control, block list, free list, scene record. m2 = control +0x14, +0x18, +0x20, +0x24, record +0xb8, list entry 0 page 0, free list word 0, 0. Label mKl (m2sel 54). */
static int f3_g1pm(void)
{
	u32 control = F3_PMSET, list = F3_PMSET + 0x4000, fr = F3_PMSET + 0x8000, previous = 0, i, j, k, nj, ro = f3_recoff();
	u64 aux = F3_PMAUXVA;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.gfx)
		return -EBUSY;
	memset(f3.cpu + control, 0, 0xc000);
	memset(f3.cpu + F3_PMAUX, 0, 0x14000);
	memset(f3.cpu + F3_PMPOOL, 0, 0x40000);
	nj = (f3_rd(F3_FLAGS) & 0x80000000u) ? 8 : (f3_rd(F3_FLAGS) & 0x10000000) ? 4 : 2;	/* h119 (request 91 roadmap a1, blob flag bit 28): 4 pool slices (128 frames) for a 256 x 256 render; slices 2 and 3 live at F3_PMPOOL2 */
	if (nj >= 4)
		memset(f3.cpu + F3_PMPOOL2, 0, 0x40000);
	if (nj == 8)
		memset(f3.cpu + F3_PMPOOL3, 0, 0x80000);
	for (j = 0; j < nj; j++) {
		u32 at = 0x80 + j * 0x24;

		writel(previous, f3.cpu + list + at);
		for (k = 0; k < 8; k++) {
			u32 ppn = (u32)((f3.dma + (j < 2 ? F3_PMPOOL + (u64)(j * 8 + k) * 0x4000 : j < 4 ? F3_PMPOOL2 + (u64)((j - 2) * 8 + k) * 0x4000 : F3_PMPOOL3 + (u64)((j - 4) * 8 + k) * 0x4000)) >> 12);

			writel(ppn, f3.cpu + list + at + 4 + k * 4);
			for (i = 0; i < 4; i++)
				writel(ppn + i, f3.cpu + fr + ((j * 8 + k) * 4 + i) * 4);
		}
		previous = F3_META(list + at);
	}
	writel(1, f3.cpu + list + 0x60);
	writel(previous, f3.cpu + control + 0x10);
	f3_put64(control + 0x14, F3_GPU_VA + fr);
	writel(nj * 32 * 4, f3.cpu + control + 0x1c);
	writel(nj * 32, f3.cpu + control + 0x20);
	writel(nj * 32 - 1, f3.cpu + control + 0x24);
	writel(0x4000, f3.cpu + control + 0x34);
	writel(F3_META(list), f3.cpu + control + 0x40);
	writel(nj * 32, f3.cpu + control + 0x54);
	writel(nj * 32, f3.cpu + control + 0x58);
	f3_put64(control + ro + 0xa8, aux);
	f3_put64(control + ro + 0xa0, aux + 0x80);
	f3_put64(control + ro + 0xb0, aux + 0x80 + 0x10000);
	writel(F3_META(list + 0x40), f3.cpu + control + ro + 0xb8);
	wmb();
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = f3_rd(control + 0x14);
	f3.m2[1] = f3_rd(control + 0x18);
	f3.m2[2] = f3_rd(control + 0x20);
	f3.m2[3] = f3_rd(control + 0x24);
	f3.m2[4] = f3_rd(control + ro + 0xb8);
	f3.m2[5] = f3_rd(list + 0x84);
	f3.m2[6] = f3_rd(fr);
	f3.m2sel = 54;
	return 0;
}

/* g1ta: the TA channel (A9 form), command {6 CMD_PM, slot 1, pm_id 1, PM control}, the TA record (0x560 bytes, A9 fields + the payload's values), the 43-word microsequence, the pointer-ring pair, the lane entry {0, channel, end 2}, then the doorbell (Fender +0x14 = 7, MTS 0x10). Refuses if the TA lane is not empty. m2 = lane consumer, producer (before), TA stamp +0x1840, +0x1844, +0x724 word, +0x72c word of CHANNEL 0x47, 0, 0. Label mKm (m2sel 55). */
static void f3_g1_put(u32 off, u32 v)
{
	writel(v, f3.cpu + off);
}

static u32 rgn0_snap[320], tpc0_snap[512];	/* g1rs (request 58): the region headers and TPC before the TA job */
static u32 g1pd_at, g1rd_at, g1ax_at, g1rg_at, g1pf_at, g3clk_at, g1mt_at;

static int f3_g1ta(void)
{
	const u32 ch = F3_TACH, fw = f3_root(ch), slot = 1, pm_id = 1, seq = 1;
	const u32 pm = f3_root(F3_PMSET), record = pm + f3_recoff(), w = fw + 0x400, stamp = fw + 0x1840, times = fw + 0x2800;
	u32 global = f3_rd(F3_ROOT + 0x64), ctl = f3_rd(F3_ROOT + 0x00), buf = f3_rd(F3_ROOT + 0x04), cons, prod, i, o;
	u32 result = w + 0x550, time = w + 0x558;
	u32 start[17], finish[14], useq[43];

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.gfx)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "g1ta-not-state-1");
	if ((global & 0xff000000u) != 0xc0000000u || (ctl & 0xff000000u) != 0xc0000000u || (buf & 0xff000000u) != 0xc0000000u)
		return fail(-EINVAL, "g1ta-root");
	ctl &= 0xffffff;
	buf &= 0xffffff;
	if (ctl + 0x14 > f3.heap_used || buf + 0x400 > f3.heap_used)
		return fail(-EINVAL, "g1ta-lane");
	cons = f3_rd(ctl);
	prod = f3_rd(ctl + 0x10);
	if (cons != prod || prod >= 256)
		return fail(-EBUSY, "g1ta-lane-busy");
	f3_drain();
	for (i = 0; i < 320; i++)
		rgn0_snap[i] = f3_rd(F3_RGN + 4 * i);
	for (i = 0; i < 512; i++)
		tpc0_snap[i] = f3_rd(f3_tpc_off + 4 * i);
	memset(f3.cpu + ch, 0, 0x3000);
	/* channel init (s8003_channel_init: tq 0x1800, dep 0x1900) */
	f3_g1_put(ch + 0x00, fw + 0x100);
	f3_g1_put(ch + 0x04, fw + 0x200);
	f3_g1_put(ch + 0x08, fw + 0x1800);
	f3_g1_put(ch + 0x0c, 4);
	f3_g1_put(ch + 0x18, 0xffffffffu);
	if (f3_rd(F3_FLAGS) & 0x100) {	/* h99 (request 67 rank 2, blob flag bit 8): Apple's channel-head words from the iPadOS capture: +0x0c = 3, +0x14 = 0x24, +0x1c = +0x24 = +0x38 = 1 (+0x2c left 0) */
		f3_g1_put(ch + 0x0c, 3);
		f3_g1_put(ch + 0x14, 0x24);
		f3_g1_put(ch + 0x1c, 1);
		f3_g1_put(ch + 0x24, 1);
		f3_g1_put(ch + 0x38, 1);
	}
	f3_g1_put(ch + 0x100 + 0x50, 16);
	f3_g1_put(ch + 0x1800 + 4, fw + 0x1800);
	f3_put64(ch + 0x1900 + 0x30, 1);
	f3_put64(ch + 0x1900 + 0x48, ~0ULL);
	f3_g1_put(ch + 0x1900 + 0x50, 0xffffffffu);
	for (o = 0x70; o < 0x270; o += 0x10)
		f3_g1_put(ch + 0x1900 + o + 8, 0xf);
	/* the TA record W at +0x400 (s8003_fill_ta with an empty geometry job, values from request 45 g1-empty-ta.gfx) */
	f3_g1_put(ch + 0x400 + 0x020, 0x1e3ce508);
	f3_g1_put(ch + 0x400 + 0x024, 0x1e3ce508);
	for (i = 0; i < 8; i++)					/* TA block at W+0x3a4: 0x88, 2, TE_SCREEN pair, TE_MTILE1/2, stride, TE_PSG (from the .gfx payload) */
		f3_g1_put(ch + 0x400 + 0x3a4 + 4 * i, f3_rd(F3_BLOB + 0x40 + 4 * i));
	f3_g1_put(ch + 0x400 + 0x514, 0x08002358);
	f3_g1_put(ch + 0x400 + 0x528, 0x00000001);
	f3_put64(ch + 0x400 + 0x88, 0x1140);			/* ta_program: the TA end-of-stream program in the programs page (0x3_00001000 + 0x140) */
	f3_put64(ch + 0x400 + 0x98, 0x231000);			/* VDM control stream base */
	f3_put64(ch + 0x400 + 0x28, 0x210000);			/* region headers */
	f3_put64(ch + 0x400 + 0x30, f3_tpc_va);			/* tail pointer cache */
	f3_put64(ch + 0x400 + 0x38, 0);				/* ta_state */
	f3_put64(ch + 0x400 + 0x40, 0x88);			/* sample positions (1x) */
	f3_put64(ch + 0x400 + 0x444, f3_tpc_va);
	f3_g1_put(ch + 0x400 + 0x44c, f3_tpc_bytes);
	/* the kernel's parts of the record (s8003_job_write, TA) */
	if (f3_rd(F3_FLAGS) & 4) {				/* t1 (request 58, blob flag bit 2): Orchard's g5p_geom_stream scratch and VDM context words */
		const u64 scr = 0x390000;			/* 0x8000 zeroed bytes mapped at 0x390000 (PT0B, region 0x188000) */
		const u32 halt = 0x1490, hdata = 0x1480;	/* the device HALT in the G5 programs page */
		static const u32 st0[6] = { 0x24001002, 0x00030005, 0, 0, 0x00004820, 0 };
		static const u32 st1[6] = { 0x21001002, 0x00030021, 0, 0, 0x00004820, 0 };
		u32 k;

		memset(f3.cpu + 0x188000, 0, 0x8000);
		f3_put64(ch + 0x400 + 0x48, scr + 0x6240);	/* -> RGX 0x428 VDM_CONTEXT_STATE_BASE */
		f3_put64(ch + 0x400 + 0x50, scr + 0x6040);	/* -> RGX 0xcc0 */
		for (k = 0; k < 6; k++) {
			f3_g1_put(ch + 0x400 + 0x58 + 4 * k, k == 2 ? halt : k == 5 ? hdata : st0[k]);
			f3_g1_put(ch + 0x400 + 0x70 + 4 * k, k == 2 ? halt : k == 5 ? hdata : st1[k]);
		}
		for (k = 0; k < 4; k++)
			f3_put64(ch + 0x400 + 0x468 + 8 * k, scr + 0x20 + 4 * k);
		f3_put64(ch + 0x400 + 0x488, scr + 0x6240);
	}
	f3_g1_put(ch + 0x400 + 0x550, 0);
	f3_g1_put(ch + 0x400 + 0x554, 0);
	f3_g1_put(ch + 0x400 + 0x558, times);
	f3_g1_put(ch + 0x400 + 0x55c, times + 8);
	f3_g1_put(ch + 0x400 + 0x000, 0);
	f3_g1_put(ch + 0x400 + 0x004, slot);
	f3_g1_put(ch + 0x400 + 0x00c, fw + 0x1900);
	f3_g1_put(ch + 0x400 + 0x014, pm);
	f3_g1_put(ch + 0x400 + 0x010, pm_id);
	f3_g1_put(ch + 0x400 + 0x018, record);
	f3_g1_put(ch + 0x400 + 0x454, fw + 0xa00);
	f3_g1_put(ch + 0x400 + 0x458, 0xc0);
	f3_g1_put(ch + 0x400 + 0x52c, stamp);
	f3_g1_put(ch + 0x400 + 0x530, stamp + 4);
	f3_g1_put(ch + 0x400 + 0x534, seq);
	f3_g1_put(ch + 0x400 + 0x538, 0);
	f3_g1_put(ch + 0x400 + 0x53c, 0);
	f3_g1_put(ch + 0x400 + 0x544, seq);
	/* the 43-word microsequence at +0xa00 */
	{
		const u32 s0[17] = { 0x23, w + 0x3a4, w + 0x20, record, global + 0x724, fw, slot, 0, pm_id, 0, 0, 0, w + 0x464, 0, 0, 0, seq };
		const u32 f0[14] = { 0x24, record, pm, global + 0x724, fw, slot, 0, w + 0x464, 0, 0, seq, stamp + 4, seq, (u32)-0x70 };
		const u32 ts[5] = { 0x80000018, result, time, time, seq }, te[5] = { 0x18, result, time, time + 4, seq };

		memcpy(start, s0, sizeof(start));
		memcpy(finish, f0, sizeof(finish));
		i = 0;
		memcpy(useq + i, start, sizeof(start)); i += 17;
		memcpy(useq + i, ts, sizeof(ts)); i += 5;
		useq[i++] = 0x801;
		memcpy(useq + i, te, sizeof(te)); i += 5;
		memcpy(useq + i, finish, sizeof(finish)); i += 14;
		useq[i++] = 0x40000017;
	}
	for (i = 0; i < 43; i++)
		f3_g1_put(ch + 0xa00 + 4 * i, useq[i]);
	/* command ahead of the record (CMD_PM {6, slot, pm_id, PM control}) and the ring pair */
	f3_g1_put(ch + 0x300 + 0, 6);
	f3_g1_put(ch + 0x300 + 4, slot);
	f3_g1_put(ch + 0x300 + 8, pm_id);
	f3_g1_put(ch + 0x300 + 12, pm);
	{	/* h103 (request 69 rank 5, blob flag bit 11 = 0x800): Apple's scope of the uncached window: only the lane entry's channel address, the pointer pair's command and the record; the head words, microsequence arguments, PM control, S record and stamps stay cached */
		const u32 fwx = (f3_rd(F3_FLAGS) & 0x800) ? F3_METAU(ch) : fw;

		f3_g1_put(ch + 0x200 + 0, fwx + 0x300);
		f3_g1_put(ch + 0x200 + 4, fwx + 0x400);
	}
	wmb();
	/* the lane entry {0 = TA, channel, end 2}, the host watermark, the producer, the doorbell */
	for (i = 0; i < 5; i++)
		writel(i == 0 ? 0 : i == 1 ? ((f3_rd(F3_FLAGS) & 0x800) ? F3_METAU(ch) : fw) : i == 2 ? 2 : 0, f3.cpu + buf + prod * 20 + 4 * i);
	wmb();
	f3_g1_put(ch + 0x140, 2);
	wmb();
	writel((prod + 1) & 0xff, f3.cpu + ctl + 0x10);
	wmb();
	f3.cl_prod = (prod + 1) & 0xff;
	f3_dc_kick(0x10);
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = cons;
	f3.m2[1] = prod;
	f3.m2[2] = f3_rd(ch + 0x1840);
	f3.m2[3] = f3_rd(ch + 0x1844);
	f3.m2sel = 55;
	return 0;
}

/* g1p (read only apart from the ring drain): poll the TA stamp +0x1844 up to 250 ms, then m2 = lane consumer, lane producer, stamp +0x1840, +0x1844, CHANNEL 0x47 +0x72c, region header words != 0 (of 320), TPC words != 0 (of 512), PM control +0x20. Label mKn (m2sel 56). */
static int f3_g1p(void)
{
	u32 ch = F3_TACH, ctl = f3_rd(F3_ROOT + 0x00) & 0xffffff, c47 = f3_rd(F3_ROOT + 0x64), i, n1 = 0, n2 = 0, st = 0;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.gfx)
		return -EBUSY;
	for (i = 0; i < 250; i++) {
		f3_drain();
		st = f3_rd(ch + 0x1844);
		if (st == 1)
			break;
		msleep(1);
	}
	for (i = 0; i < 320; i++)
		n1 += f3_rd(F3_RGN + 4 * i) != 0;
	for (i = 0; i < 512; i++)
		n2 += f3_rd(f3_tpc_off + 4 * i) != 0;
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = f3_rd(ctl);
	f3.m2[1] = f3_rd(ctl + 0x10);
	f3.m2[2] = f3_rd(ch + 0x1840);
	f3.m2[3] = st;
	f3.m2[4] = f3_g0_word(c47, 0x72c);
	f3.m2[5] = n1;
	f3.m2[6] = n2;
	f3.m2[7] = f3_rd(F3_PMSET + 0x20);
	f3.m2sel = 56;
	return 0;
}

/* ---- G2 (request 43/45): the 3D job after the empty TA of g1ta: the 3D channel, CMD_WAIT on the TA stamp, the 3D record (0x8c0 bytes: the payload's two register blocks at W+0x3a0 (11 words) and W+0x58 (n u64), the A9 fixed words, the render-target scale words), the 84-word microsequence, the lane entry {1, channel, end 2}, Fender +0x14 = 7 and MTS 0x11. ---- */
static const u32 f3_3dwait[34] = {
	0x201, 0x138204, 0x10, 0x8388204, 0, 0x104000a, 0x1f,
	0x1f, 0x8388204, 1, 0x104000a, 0x1f, 0x1f, 0xf48008,
	0x10000015, 4, 0, 0x14, 0x109f, 0x13000a, 0x4000,
	0x4000, 0x138204, 0x4000, 0x8388204, 0, 0x104000a, 8,
	8, 0x8388204, 1, 0x104000a, 8, 8,
};

/* g2fr: m2 = 3D lane consumer, producer (before), 3D stamps +0x1840/+0x1844, TA stamp, 0, 0, 0. Label mKo (m2sel 57). */
static u32 rgn_snap[320], tpc_snap[512];	/* g2rgn (request 55): the region headers and tail pointer cache before the 3D kick */	/* call counters of g2s and g2x (file scope so that f3rearm can reset them) */
static int f3_g2fr(void)
{
	const u32 ch = F3_TDCH, fw = f3_root(ch), tafw = f3_root(F3_TACH), slot = 1, pm_id = 1, seq = 1;
	const u32 pm = f3_root(F3_PMSET), record = pm + f3_recoff(), w = fw + 0x400, stamp = fw + 0x1840, times = fw + 0x2800;
	const u32 result = w + 0x8ac, time = w + 0x8b4, wk = ch + 0x400;
	u32 global = f3_rd(F3_ROOT + 0x68), ctl = f3_rd(F3_ROOT + 0x08), buf = f3_rd(F3_ROOT + 0x0c), cons, prod, i, o, n;
	u32 useq[96], u = 0, pk = 0;
	u64 sc0 = f3_get64(F3_BLOB + 0x18), sc1 = f3_get64(F3_BLOB + 0x20), sc2 = f3_get64(F3_BLOB + 0x28);

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.gfx)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "g2fr-not-state-1");
	if (f3_rd(F3_TACH + 0x1844) != 1)
		return fail(-EBUSY, "g2fr-ta-not-done");
	if ((global & 0xff000000u) != 0xc0000000u || (ctl & 0xff000000u) != 0xc0000000u || (buf & 0xff000000u) != 0xc0000000u)
		return fail(-EINVAL, "g2fr-root");
	ctl &= 0xffffff;
	buf &= 0xffffff;
	n = f3_rd(F3_BLOB + 0x90);
	if (ctl + 0x14 > f3.heap_used || buf + 0x400 > f3.heap_used || !n || n > 60)
		return fail(-EINVAL, "g2fr-lane");
	cons = f3_rd(ctl);
	prod = f3_rd(ctl + 0x10);
	if (cons != prod || prod >= 256)
		return fail(-EBUSY, "g2fr-lane-busy");
	f3_drain();
	f3.tq = 0;
	if (f3_host_on && f3_host)
		f3_host_sentinel();
	else
		for (i = 0; i < (f3_tgt_huge ? 0x100000u : f3_tgt_big ? 0x40000u : 0x4000u); i += 4)	/* the render target: sentinel */
			writel(0xdead0001u, f3.cpu + f3_tgt_off + i);
	memset(f3.cpu + ch, 0, 0x3000);
	/* channel init, as g1ta */
	f3_g1_put(ch + 0x00, fw + 0x100);
	f3_g1_put(ch + 0x04, fw + 0x200);
	f3_g1_put(ch + 0x08, fw + 0x1800);
	f3_g1_put(ch + 0x0c, 4);
	f3_g1_put(ch + 0x18, 0xffffffffu);
	if (f3_rd(F3_FLAGS) & 0x100) {	/* h99 (request 67 rank 2, blob flag bit 8): Apple's channel-head words from the iPadOS capture: +0x0c = 3, +0x14 = 0x24, +0x1c = +0x24 = +0x38 = 1 (+0x2c left 0) */
		f3_g1_put(ch + 0x0c, 3);
		f3_g1_put(ch + 0x14, 0x24);
		f3_g1_put(ch + 0x1c, 1);
		f3_g1_put(ch + 0x24, 1);
		f3_g1_put(ch + 0x38, 1);
	}
	f3_g1_put(ch + 0x100 + 0x50, 16);
	f3_g1_put(ch + 0x1800 + 4, fw + 0x1800);
	f3_put64(ch + 0x1900 + 0x30, 1);
	f3_put64(ch + 0x1900 + 0x48, ~0ULL);
	f3_g1_put(ch + 0x1900 + 0x50, 0xffffffffu);
	for (o = 0x70; o < 0x270; o += 0x10)
		f3_g1_put(ch + 0x1900 + o + 8, 0xf);
	/* the 3D record at +0x400: the payload's blocks first, then the fixed and derived words (s8003_fill_3d) */
	for (i = 0; i < n; i++)
		f3_put64(wk + 0x58 + 8 * i, f3_get64(F3_BLOB + 0x98 + 8 * i));
	for (i = 0; i < 11; i++)
		f3_g1_put(wk + 0x3a0 + 4 * i, f3_rd(F3_BLOB + 0x60 + 4 * i));
	f3_put64(wk + 0x20, 0x210000);				/* region headers */
	f3_put64(wk + 0x28, 0x88);				/* sample positions */
	f3_g1_put(wk + 0x30, 0);
	f3_g1_put(wk + 0x34, f3_rd(F3_BLOB + 0x60));		/* padded macrotiles */
	f3_g1_put(wk + 0x38, f3_w38);				/* region */
	f3_g1_put(wk + 0x3c, (u32)sc0); f3_g1_put(wk + 0x40, (u32)(sc0 >> 32));
	f3_g1_put(wk + 0x44, (u32)sc1); f3_g1_put(wk + 0x48, (u32)(sc1 >> 32));
	f3_g1_put(wk + 0x4c, (u32)sc2); f3_g1_put(wk + 0x50, (u32)(sc2 >> 32));
	f3_g1_put(wk + 0x3cc, 0xf8);
	f3_put64(wk + 0x3d0, sc0);
	f3_put64(wk + 0x3d8, sc1);
	f3_g1_put(wk + 0x3e0, (u32)sc2);
	f3_g1_put(wk + 0x3e4, (u32)sc0);
	/* the background object and end-of-tile copies */
	f3_g1_put(wk + 0x5b8, f3_rd(wk + 0xb0));
	f3_g1_put(wk + 0x5bc, f3_rd(wk + 0xb4));
	f3_g1_put(wk + 0x5c8, f3_rd(wk + 0xc0));
	f3_g1_put(wk + 0x5cc, f3_rd(wk + 0xc4));
	f3_g1_put(wk + 0x5d0, f3_rd(wk + 0xc8));
	f3_g1_put(wk + 0x5d4, f3_rd(wk + 0xcc));
	f3_g1_put(wk + 0x680, f3_rd(wk + 0x3b8));		/* eot[0] = data (the first pair is swapped in the upload) */
	f3_g1_put(wk + 0x684, f3_rd(wk + 0x3b4));		/* eot[1] = code */
	f3_g1_put(wk + 0x688, f3_rd(wk + 0x3bc));		/* eot[2] = info */
	f3_g1_put(wk + 0x6a8, f3_rd(wk + 0x3a4));
	f3_g1_put(wk + 0x6ac, f3_rd(wk + 0x3a8));
	f3_g1_put(wk + 0x6b0, 2);
	f3_g1_put(wk + 0x868, 0x08002358);
	if (f3_rd(F3_FLAGS) & 0x20)	/* request 65 (blob flag bit 5): the 3D start's skip word, firmware path 0x80009180 (RGX 0x130 = 0x4008) instead of the ISP kick */
		f3_g1_put(wk + 0x878, 1);
	if (f3_rd(F3_FLAGS) & 2) {	/* request 54/55 extras (blob flag bit 1): Mesa's G5P frag extras, restore words and eot_resume = eot (A9 record offsets) */
		f3_g1_put(wk + 0x600, 0x01800000);
		f3_g1_put(wk + 0x604, 0x00800000);
		f3_g1_put(wk + 0x694, f3_rd(wk + 0x680));
		f3_g1_put(wk + 0x698, f3_rd(wk + 0x684));
		f3_g1_put(wk + 0x69c, f3_rd(wk + 0x688));
	}
	/* the kernel's parts of the record (s8003_job_write, 3D) */
	f3_g1_put(wk + 0x8ac, 0);
	f3_g1_put(wk + 0x8b0, 0);
	f3_g1_put(wk + 0x8b4, times);
	f3_g1_put(wk + 0x8b8, times + 8);
	f3_g1_put(wk + 0x000, 1);
	f3_g1_put(wk + 0x004, slot);
	f3_g1_put(wk + 0x014, fw + 0x1900);
	f3_g1_put(wk + 0x018, pm);
	f3_g1_put(wk + 0x01c, record);
	f3_g1_put(wk + 0x00c, fw + 0xd00);
	f3_g1_put(wk + 0x010, 0x180);
	f3_g1_put(wk + 0x888, stamp);
	f3_g1_put(wk + 0x88c, stamp + 4);
	f3_g1_put(wk + 0x890, seq);
	f3_g1_put(wk + 0x894, 1);
	f3_g1_put(wk + 0x898, 1);
	f3_g1_put(wk + 0x8a0, seq);
	/* the 84-word microsequence at +0xd00 */
	{
		const u32 s0[21] = { 0x25, w + 0x3a0, w + 0x58, record, global + 0x724, w + 0x7f0, w + 0x7f4, w + 0x878, fw, w, slot, 0, pm_id, 0, 0, 1, w + 0x6d8, 0, 0, 0, seq };
		const u32 ts[5] = { 0x80000018, result, time, time, seq }, te[5] = { 0x18, result, time, time + 4, seq };
		const u32 f0[18] = { 0x26, seq, stamp + 4, seq, record, pm, 1, global + 0x724, w + 0x878, w + 0x7f0, fw, w, slot, w + 0x6d8, 0, 0, 0, (u32)-0x104 };

		memcpy(useq + u, s0, sizeof(s0)); u += 21;
		memcpy(useq + u, ts, sizeof(ts)); u += 5;
		if (f3_rd(F3_FLAGS) & 0x2000) {	/* h107 poll-as-probe (request 72 rank 1, blob flag bit 13): a firmware-side register poll in front of the 0x201 wait. Header +0x3e0 = group (written to RGX 0x8238 first, 0xffffffff = no select), +0x3e4 = register offset, +0x3e8 = mask, +0x3ec = value. The job parks on the poll if the condition never holds (parked PC in g2ctx word 26) */
			const u32 grp = f3_rd(F3_HDR + 0x3e0), reg = f3_rd(F3_HDR + 0x3e4), mask = f3_rd(F3_HDR + 0x3e8), val = f3_rd(F3_HDR + 0x3ec);

			if (grp == 0xfffffffeu) {	/* h108 (request 81 rank 6): a register WRITE {reg << 12 | 0x204, value} (value = header +0x3e8) instead of a poll, e.g. ISP_RENDER 0xf08 <- 0x20 (DISABLE_EOMT) */
				useq[u++] = (reg << 12) | 0x204;
				useq[u++] = mask;
				pk += 2;
			} else {
			if (grp != 0xffffffffu) {
				useq[u++] = 0x8238204;
				useq[u++] = grp;
				pk += 2;
			}
			useq[u++] = (reg << 12) | 0xa;
			useq[u++] = mask;
			useq[u++] = val;
			pk += 3;
			}
			memcpy(useq + u, f3_3dwait, sizeof(f3_3dwait)); u += 34;
			memcpy(useq + u, te, sizeof(te)); u += 5;
			memcpy(useq + u, f0, sizeof(f0));
			useq[u + 17] = (u32)-(4 * (65 + pk));	/* the finish's back-offset to the sequence start counts the probe words */
			u += 18;
			useq[u++] = 0x40000017;
			goto useq_done;
		}
		memcpy(useq + u, f3_3dwait, sizeof(f3_3dwait)); u += 34;
		memcpy(useq + u, te, sizeof(te)); u += 5;
		memcpy(useq + u, f0, sizeof(f0)); u += 18;
		useq[u++] = 0x40000017;
useq_done:;
	}
	for (i = 0; i < u; i++)
		f3_g1_put(ch + 0xd00 + 4 * i, useq[i]);
	/* command ahead of the record: CMD_WAIT {4, TA stamp address, 1, 1}, and the ring pair */
	f3_g1_put(ch + 0x300 + 0, 4);
	f3_g1_put(ch + 0x300 + 4, tafw + 0x1844);
	f3_g1_put(ch + 0x300 + 8, 1);
	f3_g1_put(ch + 0x300 + 12, 1);
	{	/* h103 (request 69 rank 5, blob flag bit 11 = 0x800): Apple's scope of the uncached window: only the lane entry's channel address, the pointer pair's command and the record; the head words, microsequence arguments, PM control, S record and stamps stay cached */
		const u32 fwx = (f3_rd(F3_FLAGS) & 0x800) ? F3_METAU(ch) : fw;

		f3_g1_put(ch + 0x200 + 0, fwx + 0x300);
		f3_g1_put(ch + 0x200 + 4, fwx + 0x400);
	}
	wmb();
	for (i = 0; i < 5; i++)
		writel(i == 0 ? 1 : i == 1 ? ((f3_rd(F3_FLAGS) & 0x800) ? F3_METAU(ch) : fw) : i == 2 ? 2 : 0, f3.cpu + buf + prod * 20 + 4 * i);
	wmb();
	f3_g1_put(ch + 0x140, 2);
	wmb();
	writel((prod + 1) & 0xff, f3.cpu + ctl + 0x10);
	wmb();
	for (i = 0; i < 320; i++)
		rgn_snap[i] = f3_rd(F3_RGN + 4 * i);
	for (i = 0; i < 512; i++)
		tpc_snap[i] = f3_rd(f3_tpc_off + 4 * i);
	if (f3_rd(F3_FLAGS) & 0x7cdc000) {	/* h108 (request 81 ranks 3-5, blob flags bits 14/15/16): host patches of the TA's output before the 3D kick, then an SLC flush + invalidate */
		u32 fl = f3_rd(F3_FLAGS), v, k;

		if (fl & 0x4000) {	/* tile 0's region flag 0x90 -> 0xb0 (the empty-tile flag): the 3D should then behave like the empty scene */
			v = f3_rd(F3_RGN);
			f3_g1_put(F3_RGN, (v & ~0xffu) | (f3_rd(F3_HDR + 0x3d8) ? (f3_rd(F3_HDR + 0x3d8) & 0xff) : 0xb0));	/* h114: the flag byte value from header +0x3d8 (0 = 0xb0) */
		}
		if (fl & 0x8000)	/* the control stream's first word 2c070000 (one primitive) -> c0000000 (non-empty tile, no primitive): separates TE1 from VCE1 and the processing */
			f3_g1_put(F3_PMPOOL + 0xc000, 0xc0000000);
		if (fl & 0x10000) {	/* a copy of the primitive block at pool + 0x1e000 and PRIMITIVE_BASE 0x409 (VCE page 1, word 9) */
			for (k = 0; k < 0x100; k += 4)
				f3_g1_put(F3_PMPOOL + 0x1e000 + k, f3_rd(F3_PMPOOL + 0x1f000 + k));
			f3_g1_put(F3_PMPOOL + 0xc004, 0x409);
		}
		if (fl & 0x400000) {	/* h114 (request 87 rank 6, blob flag bit 22): all 16 entries of macrotile 0 non-empty, A10's form: flag bytes 0x00 (tiles 0..14) and 0x90 (tile 15), their 4 pointer bytes 0 (all at the same TERMINATE-only stream) */
			for (k = 0; k < 16; k++) {
				u32 j;

				for (j = 0; j < 5; j++)
					writeb(j == 0 ? (k == 15 ? 0x90 : 0x00) : 0, f3.cpu + F3_RGN + 5 * k + j);
			}
		}
		if (fl & 0x800000)	/* h114 (request 87 rank 7, bit 23): macrotile array aux page 0 word 0 <- 0x80000000 (macrotile 0 marked last) */
			f3_g1_put(F3_PMAUX, 0x80000000u);
		if (fl & 0x1000000)	/* h114 (request 87 rank 8, bit 24): PM control +0 <- 1 as after a completed render */
			f3_g1_put(F3_PMSET, 1);
		if (fl & 0x2000000)	/* h115 (request 88 rank 2, blob flag bit 25): S + 0x70 (PM control + 0xf0, the TE catalogue's companion, register 0x1420) <- header +0x3dc */
			f3_g1_put(F3_PMSET + 0xf0, f3_rd(F3_HDR + 0x3dc));
		if (fl & 0x4000000)	/* h115 (request 88 rank 3, bit 26): S + 0x98 (PM control + 0x118, register 0x1428) <- header +0x3d4 */
			f3_g1_put(F3_PMSET + 0x118, f3_rd(F3_HDR + 0x3d4));
		if (fl & 0x40000) {	/* h111 (request 85 rank 3, blob flag bit 18): ALIST1 source zeroed: PM control + 0x110/0x114 (= S + 0x90, register 0x1280) */
			f3_g1_put(F3_PMSET + 0x110, 0);
			f3_g1_put(F3_PMSET + 0x114, 0);
		}
		if (fl & 0x80000) {	/* h111 (request 85 rank 4, blob flag bit 19): TE1 zeroed: PM control + 0xb0/0xb4 (= S + 0x30, register 0x1270) */
			f3_g1_put(F3_PMSET + 0xb0, 0);
			f3_g1_put(F3_PMSET + 0xb4, 0);
		}
		wmb();
		writel(1, core_regs + 0x3818);
		mb();
		for (k = 0; k < 200; k++) {
			if ((readl(core_regs + 0x3898) & 0xff) == 0xff)
				break;
			msleep(1);
		}
	}
	f3_dc_kick(0x11);
	/* g2t5 (request 51): snapshot the last 24 firmware trace records about 5 ms after the kick */
	msleep(5);
	{
		u32 tctl = f3_rd(F3_ROOT + 0x38) & 0xffffff, tbuf = f3_rd(F3_ROOT + 0x3c) & 0xffffff, tp, k;

		f3.early_ok = 0;
		if (tctl + 0x14 <= f3.heap_used && tbuf + 256 * 36 <= f3.heap_used) {
			tp = f3_rd(tctl + 0x10) & 0xff;
			for (k = 0; k < 216; k++)
				f3.early[k] = f3_rd(tbuf + ((tp - 24 + k / 9) & 0xff) * 36 + 4 * (k % 9));
			f3.early_ok = 1;
		}
	}
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = cons;
	f3.m2[1] = prod;
	f3.m2[2] = f3_rd(ch + 0x1840);
	f3.m2[3] = f3_rd(ch + 0x1844);
	f3.m2[4] = f3_rd(F3_TACH + 0x1844);
	f3.m2sel = 57;
	return 0;
}

/* g2p: poll the 3D stamp +0x1844 up to 250 ms (with the ring drain); m2 = 3D lane consumer, producer, stamp +0x1840, +0x1844, CHANNEL 0x48 +0x72c, region header words != 0, TA stamp, 0. Label mKp (m2sel 58). */
static int f3_g2p(void)
{
	u32 ch = F3_TDCH, ctl = f3_rd(F3_ROOT + 0x08) & 0xffffff, c48 = f3_rd(F3_ROOT + 0x68), i, n1 = 0, st = 0;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.gfx)
		return -EBUSY;
	for (i = 0; i < 250; i++) {
		f3_drain();
		st = f3_rd(ch + 0x1844);
		if (st == 1)
			break;
		msleep(1);
	}
	for (i = 0; i < 320; i++)
		n1 += f3_rd(F3_RGN + 4 * i) != 0;
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = f3_rd(ctl);
	f3.m2[1] = f3_rd(ctl + 0x10);
	f3.m2[2] = f3_rd(ch + 0x1840);
	f3.m2[3] = st;
	f3.m2[4] = f3_g0_word(c48, 0x72c);
	f3.m2[5] = n1;
	f3.m2[6] = f3_rd(F3_TACH + 0x1844);
	f3.m2sel = 58;
	return 0;
}

/* g2r: flush the SLC (RGX 0x3818 <- 1, poll 0x3898, as f3j2r), then compare the target (header +0x14 words) with the expected clear word (header +0x10). m2 = good words, sentinel words, other words, first non-good index, its value, word 0, last word, 0x3898. Label mKq (m2sel 59). */
static int f3_g2r(void)
{
	u32 nw = f3_rd(F3_BLOB + 0x14), exp = f3_rd(F3_BLOB + 0x10), i, v = 0, good = 0, sent = 0, other = 0, first = 0xffffffffu, fval = 0, w;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.gfx || !nw || nw > (f3_host_on ? f3_host_np << 10 : 262144))
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "g2r-not-state-1");
	writel(1, core_regs + 0x3818);
	mb();
	for (i = 0; i < 200; i++) {
		v = readl(core_regs + 0x3898);
		if ((v & 0xff) == 0xff)
			break;
		msleep(1);
	}
	msleep(5);
	if (f3_host_on && f3_host)
		f3_host_sync_cpu();
	for (i = 0; i < nw; i++) {
		w = f3_trd(i);
		if (w == exp)
			good++;
		else {
			if (w == 0xdead0001u)
				sent++;
			else
				other++;
			if (first == 0xffffffffu) {
				first = i;
				fval = w;
			}
		}
	}
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = good;
	f3.m2[1] = sent;
	f3.m2[2] = other;
	f3.m2[3] = first;
	f3.m2[4] = fval;
	f3.m2[5] = f3_trd(0);
	f3.m2[6] = f3_trd(nw - 1);
	f3.m2[7] = f3_trd(1);	/* h87: target word 1 (the g2mc marker), was 0x3898 */
	f3.m2sel = 59;
	return 0;
}

/* g2t (read only): the firmware's own trace records (R36 ring, root +0x38 ctl / +0x3c buf, 256 x 36-byte records, producer at ctl +0x10): the last 12 records oldest first as one stream of 108 words; each call returns the next 8 words (14 calls cover all, the last has 4 valid + zeros). f3.tq counts calls (reset by g2fr and by a call that wraps). m2 = words, label mKr (m2sel 60). */
static int f3_g2t(void)
{
	u32 ctl = f3_rd(F3_ROOT + 0x38), buf = f3_rd(F3_ROOT + 0x3c), p, i, w, r, e;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	if ((ctl & 0xff000000u) != 0xc0000000u || (buf & 0xff000000u) != 0xc0000000u)
		return fail(-EINVAL, "g2t-root");
	ctl &= 0xffffff;
	buf &= 0xffffff;
	if (ctl + 0x14 > f3.heap_used || buf + 256 * 36 > f3.heap_used)
		return fail(-EINVAL, "g2t-range");
	p = f3_rd(ctl + 0x10) & 0xff;
	if (f3.tq >= 27)
		f3.tq = 0;
	for (i = 0; i < 8; i++) {
		w = f3.tq * 8 + i;
		if (w >= 216) {
			f3.m2[i] = 0;
			continue;
		}
		if (f3.early_ok) {	/* the snapshot taken 5 ms after the 3D kick */
			f3.m2[i] = f3.early[w];
			continue;
		}
		r = (p - 24 + w / 9) & 0xff;
		e = buf + r * 36 + 4 * (w % 9);
		f3.m2[i] = f3_rd(e);
	}
	f3.tq++;
	f3.m2sel = 60;
	return 0;
}

static u32 g2s_call, g2x_call, g2ctx_call, g2tgt_call;

/* g2s (read only): the job/event ring at ROOT +0x30 ctl / +0x34 buf (request 52): call 0 = producer, consumer, then buf words 0..5; calls 1..8 = buf words 6 + 8(i-1) .. ; label mKt (m2sel 62) */
static int f3_g2s(void)
{
	u32 ctl = f3_rd(F3_ROOT + 0x30), buf = f3_rd(F3_ROOT + 0x34), i, w;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	if ((ctl & 0xff000000u) != 0xc0000000u || (buf & 0xff000000u) != 0xc0000000u)
		return fail(-EINVAL, "g2s-root");
	ctl &= 0xffffff;
	buf &= 0xffffff;
	if (ctl + 0x14 > f3.heap_used || buf + 0x400 > f3.heap_used)
		return fail(-EINVAL, "g2s-range");
	if (g2s_call > 12)
		g2s_call = 0;
	for (i = 0; i < 8; i++) {
		if (g2s_call == 0 && i < 2) {
			f3.m2[i] = f3_rd(ctl + (i ? 0 : 0x10));	/* producer, consumer */
			continue;
		}
		w = g2s_call == 0 ? i - 2 : 6 + 8 * (g2s_call - 1) + i;
		f3.m2[i] = f3_rd(buf + 4 * w);
	}
	g2s_call++;
	f3.m2sel = 62;
	return 0;
}

/* g2pc (read only, request 52): m2 = 3D hits, first hit heap offset, value, word index, ctx base (or ~0), [ctx+0xc] awaited mask, [ctx+0x10] slot, TA hit word index (or ~0). Label mKu (m2sel 63). */
static int f3_g2pc(void)
{
	const u32 lo3 = F3_META(F3_TDCH) + 0xd00, hi3 = lo3 + 84 * 4;
	const u32 loT = F3_META(F3_TACH) + 0xa00, hiT = loT + 0xc0;
	u32 off, v, n = 0, first = ~0u, fv = 0, ta = ~0u, k, base = ~0u;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (off = 0; off + 4 <= f3.heap_used; off += 4) {
		if ((off >= F3_TACH && off < F3_TACH + 0x3000) || (off >= F3_TDCH && off < F3_TDCH + 0x3000))
			continue;
		v = f3_cwin(f3_rd(off));	/* either window */
		if (v >= lo3 && v < hi3) {
			if (!n++) {
				first = off;
				fv = v;
			}
		} else if (v >= loT && v < hiT && ta == ~0u) {
			ta = (v - loT) / 4;
		}
	}
	if (n)
		for (k = 0; k < 8; k++) {	/* find the context: [base + 0x10] == k */
			u32 b = first - 0x68 - 0x28 * k;

			if (first >= 0x68 + 0x28 * k && f3_rd(b + 0x10) == k) {
				base = b;
				break;
			}
		}
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = n;
	f3.m2[1] = first;
	f3.m2[2] = fv;
	f3.m2[3] = n ? (fv - lo3) / 4 : ~0u;
	f3.m2[4] = base;
	f3.m2[5] = base != ~0u ? f3_rd(base + 0xc) : ~0u;
	f3.m2[6] = base != ~0u ? f3_rd(base + 0x10) : ~0u;
	f3.m2[7] = ta;
	f3.m2sel = 63;
	return 0;
}

/* g2ev (read only, request 53): m2 = hits, engine block offset, [+0x2b8] mask, [+0x2bc] pending, [+0x2c0], [+0x170] debug copy, STATE+0, 0. Label mKv (m2sel 64). */
static int f3_g2ev(void)
{
	u32 off, n = 0, blk = ~0u, dbg = f3_rd(0x24000);

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (off = 0x2b8; off + 8 <= f3.heap_used; off += 4)
		if (f3_rd(off) == 0x000083ecu && f3_rd(off - 0x2b8 + 0x170) == dbg) {
			if (!n++)
				blk = off - 0x2b8;
		}
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = n;
	f3.m2[1] = blk;
	if (n) {
		f3.m2[2] = f3_rd(blk + 0x2b8);
		f3.m2[3] = f3_rd(blk + 0x2bc);
		f3.m2[4] = f3_rd(blk + 0x2c0);
		f3.m2[5] = f3_rd(blk + 0x170);
	}
	f3.m2[6] = dbg;
	f3.m2sel = 64;
	return 0;
}

/* g2ev2 (read only, request 54): every 0x000083ec word in the heap, unchecked: m2 = hit count, then up to 3 x {offset, next word}, 0. Label mKx (m2sel 66). */
static int f3_g2ev2(void)
{
	u32 off, n = 0;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	memset(f3.m2, 0, sizeof(f3.m2));
	for (off = 0; off + 8 <= f3.heap_used; off += 4)
		if (f3_rd(off) == 0x000083ecu) {
			if (n < 3) {
				f3.m2[1 + 2 * n] = off;
				f3.m2[2 + 2 * n] = f3_rd(off + 4);
			}
			n++;
		}
	f3.m2[0] = n;
	f3.m2sel = 66;
	return 0;
}

/* g1mk (read only, request 58): the compute output page words 1008..1015 (the vertex markers 0x600D7E50 + index). m2sel 71, label mK} */
static int f3_g1mk(void)
{
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 8; i++)
		f3.m2[i] = f3_rd(F3_OUTPG + 4 * (1008 + i));
	f3.m2sel = 71;
	return 0;
}

/* g1pb (read only, request 58): PM evidence of binning. m2 = PM control +0x20, +0x24, +0x10, non-zero words in the first 64 KiB of the PM pool, non-zero TPC words, region-header words that differ from the g1rs snapshot, TPC words that differ, non-zero region-header words. m2sel 72, label mK~ */
static int f3_g1pb(void)
{
	u32 i, np = 0, nt = 0, dr = 0, dt = 0, nr = 0;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 16384; i++)
		np += f3_rd(F3_PMPOOL + 4 * i) != 0;
	for (i = 0; i < 512; i++) {
		u32 v = f3_rd(f3_tpc_off + 4 * i);

		nt += v != 0;
		dt += v != tpc0_snap[i];
	}
	for (i = 0; i < 320; i++) {
		u32 v = f3_rd(F3_RGN + 4 * i);

		nr += v != 0;
		dr += v != rgn0_snap[i];
	}
	f3.m2[0] = f3_rd(F3_PMSET + 0x20);
	f3.m2[1] = f3_rd(F3_PMSET + 0x24);
	f3.m2[2] = f3_rd(F3_PMSET + 0x10);
	f3.m2[3] = np;
	f3.m2[4] = nt;
	f3.m2[5] = dr;
	f3.m2[6] = dt;
	f3.m2[7] = nr;
	f3.m2sel = 72;
	return 0;
}

/* g1pd (read only, request 59): m2 = {offset, value} x 4 of the PM pool's next non-zero words (first 64 KiB), continuing from the last call. m2sel 73, label mPD */
static int f3_g1pd(void)
{
	u32 k = 0, v;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	memset(f3.m2, 0, sizeof(f3.m2));
	for (; g1pd_at < 0x40000 && k < 4; g1pd_at += 4)
		if ((v = f3_rd(F3_PMPOOL + g1pd_at)) != 0) {
			f3.m2[2 * k] = g1pd_at;
			f3.m2[2 * k + 1] = v;
			k++;
		}
	f3.m2sel = 73;
	return 0;
}

/* g1rd (read only, request 59): m2 = F3_RGN words n..n+3 then F3_TPC words n..n+3, n = 0, 4, 8, ... per call. m2sel 74, label mRD */
static int f3_g1rd(void)
{
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 4; i++) {
		f3.m2[i] = f3_rd(F3_RGN + 4 * (g1rd_at + i));
		f3.m2[4 + i] = f3_rd(f3_tpc_off + 4 * (g1rd_at + i));
	}
	g1rd_at = (g1rd_at + 4) & 63;
	f3.m2sel = 74;
	return 0;
}

/* g1ax (read only, request 60): call 0 = non-zero word counts of the 20 PM aux pages (F3_PMAUX), 4 pages per word as bytes, capped at 255; calls 1.. = PM control +0x80..+0xbc, 8 words per call (the scene record), then wraps. m2sel 75, label mAX */
static int f3_g1ax(void)
{
	u32 i, j;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	memset(f3.m2, 0, sizeof(f3.m2));
	if (g1ax_at == 0) {
		for (i = 0; i < 20; i++) {
			u32 n = 0;

			for (j = 0; j < 1024; j++)
				n += f3_rd(F3_PMAUX + 0x1000 * i + 4 * j) != 0;
			if (n > 255)
				n = 255;
			f3.m2[i / 4] |= n << (8 * (i % 4));
		}
	} else {
		for (i = 0; i < 8; i++)
			f3.m2[i] = f3_rd(F3_PMSET + 0x80 + 4 * (8 * (g1ax_at - 1) + i));
	}
	g1ax_at = g1ax_at >= 2 ? 0 : g1ax_at + 1;
	f3.m2sel = 75;
	return 0;
}

/* g1rg (read only, request 60): the region array F3_RGN as 5-byte entries: the flag byte (byte 5e) of 32 entries per call, 4 per m2 word; 8 calls cover 256 entries, then wraps. m2sel 76, label mRG */
static int f3_g1rg(void)
{
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	memset(f3.m2, 0, sizeof(f3.m2));
	for (i = 0; i < 32; i++) {
		u32 o = 5 * (32 * g1rg_at + i);
		u32 b = (f3_rd(F3_RGN + (o & ~3u)) >> (8 * (o & 3))) & 0xff;

		f3.m2[i / 4] |= b << (8 * (i % 4));
	}
	g1rg_at = (g1rg_at + 1) & 7;
	f3.m2sel = 76;
	return 0;
}

/* g1pf (read only, request 61): PM pool words 0x1f000 + 32 * n .. + 28, 8 per call, wraps after 8 calls. m2sel 77, label mPF */
static int f3_g1pf(void)
{
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 8; i++)
		f3.m2[i] = f3_rd(F3_PMPOOL + 0x1f000 + 32 * g1pf_at + 4 * i);
	g1pf_at = (g1pf_at + 1) & 7;
	f3.m2sel = 77;
	return 0;
}

/* g3clk (batch CK, proposal 2026-11-30): ONE register per call, in the order CLK_STATUS 0x0008, CLK_CTRL 0x0000, 0x0004, SIDEKICK_IDLE 0x03c8 (all on the peek list), wraps after 4 calls. m2 = offset, value. m2sel 78, label mCK. A hang names the register by the call it happened in. */
static int f3_g3clk(void)
{
	static const u32 regs[4] = { 0x0008, 0x0000, 0x0004, 0x03c8 };
	u32 off = regs[g3clk_at & 3];

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = off;
	f3.m2[1] = readl(core_regs + off);
	g3clk_at = (g3clk_at + 1) & 3;
	f3.m2sel = 78;
	return 0;
}

/* g3clkw (batch CK2, Martin approved 2026-11-30): ONE store to CLK_CTRL hi (RGX 0x0004). Batch CK read hi = 0xa02aaa00: bits 54..59 (FB_TLCACHE, FBDC, FBC) and 32..39 are OFF. Variant A (blob flag bit 6 clear): set the three pairs to AUTO (hi |= 0x0a800000 -> 0xaaaaaa00). Variant B (flag bit 6 set): also bits 32..39 (hi |= 0xaa -> 0xaaaaaaaa). Only ever ORs AUTO into fields that read OFF; read-back included. m2 = offset, before, written, read-back, variant. m2sel 79, label mCW */
static int f3_g3clkw(void)
{
	u32 before, want;
	bool b = !!(f3_rd(F3_FLAGS) & 0x40);

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	before = readl(core_regs + 0x0004);
	want = before | 0x0a800000u | (b ? 0xaau : 0);
	writel(want, core_regs + 0x0004);
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = 0x0004;
	f3.m2[1] = before;
	f3.m2[2] = want;
	f3.m2[3] = readl(core_regs + 0x0004);
	f3.m2[4] = b;
	f3.m2sel = 79;
	return 0;
}

/* g1mt (read only, request 69 rank 1, h102): the macrotile array the PM shares between the TA and the 3D, aux page 0 (F3_PMAUX) words, 8 per call, 8 calls (words 0..63) then wraps. m2 = the 8 words. m2sel 81, label mMT */
static int f3_g1mt(void)
{
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 8; i++)
		f3.m2[i] = f3_rd(F3_PMAUX + 4 * (8 * g1mt_at + i));
	g1mt_at = g1mt_at >= 7 ? 0 : g1mt_at + 1;
	f3.m2sel = 81;
	return 0;
}

/* g2evr (read only, request 69 rank 2, h102): the event ring in host RAM (control heap 0x4c000, buffer 0x4d000): m2 = consumer (ctl +0), producer (ctl +0x10), non-zero words in the 0x1000-byte buffer, first non-zero offset, its value, last non-zero offset, its value, ctl +0x14. A type-4 record there would mean the firmware's fault recovery fired. m2sel 82, label mEV */
static int f3_g2evr(void)
{
	u32 i, n = 0, first = ~0u, fv = 0, last = ~0u, lv = 0, v;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 0x1000; i += 4) {
		v = f3_rd(0x4d000 + i);
		if (!v)
			continue;
		if (!n++) {
			first = i;
			fv = v;
		}
		last = i;
		lv = v;
	}
	f3.m2[0] = f3_rd(0x4c000);
	f3.m2[1] = f3_rd(0x4c000 + 0x10);
	f3.m2[2] = n;
	f3.m2[3] = first;
	f3.m2[4] = fv;
	f3.m2[5] = last;
	f3.m2[6] = lv;
	f3.m2[7] = f3_rd(0x4c000 + 0x14);
	f3.m2sel = 82;
	return 0;
}

/* g2mr (read only, request 70 rank 2, h104): the ISP macrotile registers at the stall: m2 = 0xf20 (ISP_MTILE_BASE lo), 0xf24, 0xf28 (dwords per region entry), 0xf18, 0xc38 (TE region base), 0xc40 (TPC base), 0x130 EVENT_STATUS, 0x138. m2sel 83, label mMR */
static int f3_g2mr(void)
{
	static const u16 off[8] = { 0xf20, 0xf24, 0xf28, 0xf18, 0xc38, 0xc40, 0x130, 0x138 };
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 8; i++)
		f3.m2[i] = readl(core_regs + off[i]);
	f3.m2sel = 83;
	return 0;
}

/* g2evd (read only, request 70 rank 3, h104): the event ring buffer words, 8 per call, 5 calls (words 0..39 = records 0..2 of 0x2c bytes and the start of record 3), then wraps. m2sel 84, label mED */
static u32 g2evd_at;
static int f3_g2evd(void)
{
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 8; i++)
		f3.m2[i] = f3_rd(0x4d000 + 4 * (8 * g2evd_at + i));
	g2evd_at = g2evd_at >= 4 ? 0 : g2evd_at + 1;
	f3.m2sel = 84;
	return 0;
}

/* g2rgd (read only, request 70 rank 5, h104): the region header words 0..23 (macrotile 0's 20 words and four more), 8 per call, 3 calls. m2sel 85, label mRH */
static u32 g2rgd_at;
static int f3_g2rgd(void)
{
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 8; i++)
		f3.m2[i] = f3_rd(F3_RGN + 4 * (8 * g2rgd_at + i));
	g2rgd_at = g2rgd_at >= 2 ? 0 : g2rgd_at + 1;
	f3.m2sel = 85;
	return 0;
}

/* g2evx (read only, request 71 rank 1, h106): the event ring buffer words 40..71, 8 per call, 4 calls, then wraps: the record after the first three (batch LD showed a type-4 record at the end of the dumped range). m2sel 88, label mEX */
static u32 g2evx_at;
static int f3_g2evx(void)
{
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 8; i++)
		f3.m2[i] = f3_rd(0x4d000 + 4 * (40 + 8 * g2evx_at + i));
	g2evx_at = g2evx_at >= 3 ? 0 : g2evx_at + 1;
	f3.m2sel = 88;
	return 0;
}

/* g2wd (read only, request 72 rank 2, h107): the firmware watchdog's host-visible state. 8 words per call, 7 calls, then wraps: 0 = lockup block BLK28 (heap 0x2c000) words 0..7; 1 = its words 8, 9, then the 3D engine block (heap 0x29000) +0x730, +0x734 (busy), +0x738, +0x778, +0x77c (flag), +0x780; 2 = TA block (0x28000) +0x734, +0x77c, CL block (0x2a000) +0x734, +0x77c, 3D +0x724, +0x728, +0x72c, +0x73c; 3..6 = DM runner contexts 0..3 (0x177c8 + n * 0x2e8) words 0..7. m2sel 89, label mWD */
static u32 g2wd_at;
static int f3_g2wd(void)
{
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	memset(f3.m2, 0, sizeof(f3.m2));
	switch (g2wd_at) {
	case 0:
		for (i = 0; i < 8; i++)
			f3.m2[i] = f3_rd(0x2c000 + 4 * i);
		break;
	case 1:
		f3.m2[0] = f3_rd(0x2c000 + 0x20);
		f3.m2[1] = f3_rd(0x2c000 + 0x24);
		f3.m2[2] = f3_rd(0x29000 + 0x730);
		f3.m2[3] = f3_rd(0x29000 + 0x734);
		f3.m2[4] = f3_rd(0x29000 + 0x738);
		f3.m2[5] = f3_rd(0x29000 + 0x778);
		f3.m2[6] = f3_rd(0x29000 + 0x77c);
		f3.m2[7] = f3_rd(0x29000 + 0x780);
		break;
	case 2:
		f3.m2[0] = f3_rd(0x28000 + 0x734);
		f3.m2[1] = f3_rd(0x28000 + 0x77c);
		f3.m2[2] = f3_rd(0x2a000 + 0x734);
		f3.m2[3] = f3_rd(0x2a000 + 0x77c);
		f3.m2[4] = f3_rd(0x29000 + 0x724);
		f3.m2[5] = f3_rd(0x29000 + 0x728);
		f3.m2[6] = f3_rd(0x29000 + 0x72c);
		f3.m2[7] = f3_rd(0x29000 + 0x73c);
		break;
	default:
		for (i = 0; i < 8; i++)
			f3.m2[i] = f3_rd(0x177c8 + 0x2e8 * (g2wd_at - 3) + 4 * i);
		break;
	}
	g2wd_at = g2wd_at >= 6 ? 0 : g2wd_at + 1;
	f3.m2sel = 89;
	return 0;
}

/* g2pq (read only, request 81 rank 2, h108): pool + 0x3f000 (the ALIST leaf) words 0..15 and pool + 0x5000 words 0..15, 8 per call, 4 calls, then wraps. m2sel 90, label mPQ */
static u32 g2pq_at;
static int f3_g2pq(void)
{
	u32 i, base = g2pq_at < 2 ? F3_PMPOOL + 0x3f000 : F3_PMPOOL + 0x5000;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 8; i++)
		f3.m2[i] = f3_rd(base + 32 * (g2pq_at & 1) + 4 * i);
	g2pq_at = g2pq_at >= 3 ? 0 : g2pq_at + 1;
	f3.m2sel = 90;
	return 0;
}

/* g2pm (read only, request 85 rank 1, h111): the PM set: control +0..+0x3f, block list +0x4000..+0x403f, free list +0x8000..+0x803f, 8 words per call, 6 calls, then wraps. m2sel 93, label mPM */
static u32 g2pm_at;
static int f3_g2pm(void)
{
	u32 i, base = F3_PMSET + (g2pm_at < 2 ? 0 : g2pm_at < 4 ? 0x4000 : 0x8000) + 32 * (g2pm_at & 1);

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 8; i++)
		f3.m2[i] = f3_rd(base + 4 * i);
	g2pm_at = g2pm_at >= 5 ? 0 : g2pm_at + 1;
	f3.m2sel = 93;
	return 0;
}

/* g2pr (read only, request 88 rank 1, h115): RGX 0x1400, 0x1408, 0x1410, 0x1418, 0x1420, 0x1428 (the PM catalogue companions the scene load reloads from S) and the PM feedback words F3_PMSET + 0x4040/0x4044. m2sel 94, label mPR */
static int f3_g2pr(void)
{
	static const u16 off[6] = { 0x1400, 0x1408, 0x1410, 0x1418, 0x1420, 0x1428 };
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 6; i++)
		f3.m2[i] = readl(core_regs + off[i]);
	f3.m2[6] = f3_rd(F3_PMSET + 0x4040);
	f3.m2[7] = f3_rd(F3_PMSET + 0x4044);
	f3.m2sel = 94;
	return 0;
}

/* g2is (read only, request 89 rank 1, h116): 40 host reads of RGX registers inside core_regs (< 0x4000), 8 per call, 5 calls, then wraps: the ISP position (0x360/0x370/0x298/0x1c8, ready bits 0x3f8), ISP_STATUS, the PM page counters, the DM-stop handshake, ISP/render registers, BIF/SLC status and the ISP word registers. m2sel 95, label mIS */
static u32 g2is_at;
static int f3_g2is(void)
{
	static const u16 off[40] = {
		0x1038, 0x03f8, 0x0360, 0x0370, 0x0298, 0x01c8, 0x0388, 0x0380,
		0x0218, 0x0230, 0x0398, 0x0688, 0x0348, 0x0350, 0x03a0, 0x03a8,
		0x0f00, 0x0f08, 0x0f10, 0x0008, 0x2000, 0x2008, 0x0130, 0x1040,
		0x12d0, 0x1358, 0x0b08, 0x0b10, 0x3898, 0x1430, 0x1438, 0x03c8,
		0x0f18, 0x0f20, 0x0f28, 0x0f30, 0x0f38, 0x0f80, 0x0f88, 0x0fa8 };
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 8; i++)
		f3.m2[i] = readl(core_regs + off[8 * g2is_at + i]);
	g2is_at = g2is_at >= 4 ? 0 : g2is_at + 1;
	f3.m2sel = 95;
	return 0;
}

/* g2sr (read only, request 71 rank 2, h105): the whole S record, PM control +0x80..+0x13f (48 words), 8 per call, 6 calls, then wraps. m2sel 86, label mSR */
static u32 g2sr_at;
static int f3_g2sr(void)
{
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 8; i++)
		f3.m2[i] = f3_rd(F3_PMSET + 0x80 + 4 * (8 * g2sr_at + i));
	g2sr_at = g2sr_at >= 5 ? 0 : g2sr_at + 1;
	f3.m2sel = 86;
	return 0;
}

/* g2rr (read only, request 71 rank 2d, h105): the PM catalogue and config registers at the stall: m2 = 0x1268, 0x1270, 0x1280, 0x2e0, 0x230, 0x218, 0x398, 0x130. Run last in its shot. m2sel 87, label mRR */
static int f3_g2rr(void)
{
	static const u16 off[8] = { 0x1268, 0x1270, 0x1280, 0x2e0, 0x230, 0x218, 0x398, 0x130 };
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 8; i++)
		f3.m2[i] = readl(core_regs + off[i]);
	f3.m2sel = 87;
	return 0;
}

/* f3fb (request 82 t4, h109): a GPU fill of a rectangle on the display framebuffer, mapped at GPU VA 0x4000_0000 by blob flag 0x20000. Parameters from the blob header: +0x3c0 x0, +0x3c4 y0, +0x3c8 colour, +0x3cc rows, +0x3d0 lanes (the number of pixels per row, at most the image's lane count 256). Patches the blob's argument table (+0x240 u64 dst, +0x248 colour, +0x24c stride), the thread count (+0x280) and stream word 10 (KERNEL3 = rows - 1), then runs f3_job(1) (blfillcs payload). No CPU framebuffer access in this call (run 6): read back with f3fbr in a later step. */
static int f3_fb(void)
{
	u32 x0 = f3_rd(F3_HDR + 0x3c0), y0 = f3_rd(F3_HDR + 0x3c4), col = f3_rd(F3_HDR + 0x3c8), rows = f3_rd(F3_HDR + 0x3cc), lanes = f3_rd(F3_HDR + 0x3d0);
	u32 stride = fb_crumb_dev.stride;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.fbmap || !fb_crumb_dev.ok)
		return fail(-EBUSY, "f3fb-nomap");
	if (!lanes || lanes > 256 || !rows || rows > 2048 || x0 + lanes > fb_crumb_dev.width || y0 + rows > fb_crumb_dev.height)
		return fail(-EINVAL, "f3fb-rect");
	f3_put64(F3_HDR + 0x1240, 0x40000000ULL + (fb_crumb_dev.phys & 0xfff) + (u64)y0 * stride + 4ULL * x0);
	f3_g1_put(F3_HDR + 0x1248, col);
	f3_g1_put(F3_HDR + 0x124c, stride);
	f3_g1_put(F3_HDR + 0x1280, lanes | lanes << 16);
	f3_g1_put(F3_HDR + F3_J2 + 0x40 + 4 * 10, rows - 1);
	f3.fbx = x0; f3.fby = y0; f3.fbw = lanes; f3.fbh = rows; f3.fbc = col;
	wmb();
	return f3_job(1);
}

/* f3fbr (read only, CPU reads of the framebuffer through the write-combined mapping, request 82 t4): m2 = the rectangle's four corner pixels (TL, TR, BL, BR), then the pixel just right of, left of, below and above it. Label mFB (m2sel 91). Run in a step of its own after the job */
static int f3_fbr(void)
{
	s64 x0 = f3.fbx, y0 = f3.fby, x1 = (s64)f3.fbx + f3.fbw - 1, y1 = (s64)f3.fby + f3.fbh - 1;
	const s64 xs[8] = { x0, x1, x0, x1, x1 + 1, x0 - 1, x0, x0 }, ys[8] = { y0, y0, y1, y1, y0, y0, y1 + 1, y0 - 1 };
	u32 i;

	if (state != ST_IDENTIFIED || !fb_crumb_dev.ok || !f3.fbw)
		return -EBUSY;
	if (f3.fbtest && f3.fbtp) {	/* h113: the rectangle landed in the test page (x0 = y0 = 0, one row of up to 256 pixels): read it through the CPU's own mapping, away from the console and the dashboard */
		for (i = 0; i < 8; i++)
			f3.m2[i] = (ys[i] == 0 && xs[i] >= 0 && xs[i] < 1024) ? f3.fbtp[xs[i]] : 0xffffffffu;
		f3.m2sel = 91;
		return 0;
	}
	for (i = 0; i < 8; i++) {
		if (xs[i] < 0 || ys[i] < 0 || xs[i] >= fb_crumb_dev.width || ys[i] >= fb_crumb_dev.height) {
			f3.m2[i] = 0xffffffffu;
			continue;
		}
		f3.m2[i] = readl(fb_crumb_dev.base + (u64)ys[i] * fb_crumb_dev.stride + xs[i] * 4);
	}
	f3.m2sel = 91;
	return 0;
}

/* f3fbi (read only, h110): the framebuffer mapping facts. m2 = phys hi, phys lo, size, stride, width | height << 16, f3.walk, PTE 0 lo, PTE 0 hi. Label mFI (m2sel 92) */
static int f3_fbi(void)
{
	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	f3.m2[0] = (u32)(fb_crumb_dev.phys >> 32);
	f3.m2[1] = (u32)fb_crumb_dev.phys;
	f3.m2[2] = (u32)fb_crumb_dev.size;
	f3.m2[3] = fb_crumb_dev.stride;
	f3.m2[4] = fb_crumb_dev.width | fb_crumb_dev.height << 16;
	f3.m2[5] = f3.walk | (f3.fbmap ? 0x100 : 0) | (fb_crumb_dev.ok ? 0x200 : 0);
	f3.m2[6] = f3.fbmap ? f3_rd(F3_FBPT) : 0;
	f3.m2[7] = f3.fbmap ? f3_rd(F3_FBPT + 4) : 0;
	f3.m2sel = 92;
	return 0;
}

/* f3fbw (HOST WRITE to the framebuffer, no GPU access, h110): the pattern 0x10008000 + i for i < 256 along the row y0 from x0 (header +0x3c0/+0x3c4), for the GPU read test f3fbc. Run in a step of its own before f3fbc. */
static int f3_fbw(void)
{
	u32 x0 = f3_rd(F3_HDR + 0x3c0), y0 = f3_rd(F3_HDR + 0x3c4), i;

	if (state != ST_IDENTIFIED || !fb_crumb_dev.ok || x0 + 256 > fb_crumb_dev.width || y0 >= fb_crumb_dev.height)
		return fail(-EINVAL, "f3fbw-rect");
	for (i = 0; i < 256; i++)
		__raw_writel(0x10008000u + i, fb_crumb_dev.base + (u64)y0 * fb_crumb_dev.stride + (x0 + i) * 4);
	wmb();
	for (i = 0; i < 8; i++)	/* h112 (request 86 rank 1): the CPU reads back its own pattern */
		f3.m2[i] = readl(fb_crumb_dev.base + (u64)y0 * fb_crumb_dev.stride + (x0 + 31 * i) * 4);
	f3.m2sel = 91;
	return 0;
}

/* f3fbc (h110): the GPU READ test: the blcopy image (2 rows x 64 lanes x 2 pixels) with its source pointed at the framebuffer pattern row (VA 0x4000_0000 + offset of (x0, y0)); the destination stays the output page, which then reads the pattern if the mapping and the read path work. */
static int f3_fbc(void)
{
	u32 x0 = f3_rd(F3_HDR + 0x3c0), y0 = f3_rd(F3_HDR + 0x3c4);

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.fbmap || !fb_crumb_dev.ok)
		return fail(-EBUSY, "f3fbc-nomap");
	if (x0 + 256 > fb_crumb_dev.width || y0 >= fb_crumb_dev.height)
		return fail(-EINVAL, "f3fbc-rect");
	f3_put64(F3_HDR + 0x1240, 0x40000000ULL + (fb_crumb_dev.phys & 0xfff) + (u64)y0 * fb_crumb_dev.stride + 4ULL * x0);
	wmb();
	return f3_job(1);
}

/* g3clkr (read only, request 63): the g3clk job sampler's result. m2 = OR of CLK_STATUS, samples with bit 10, last sample with bit 10, samples with bit 23, last with bit 23, TIMER before, after, first sample. m2sel 80, label mCR */
static int f3_g3clkr(void)
{
	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	memcpy(f3.m2, f3.clk, sizeof(f3.m2));
	f3.m2sel = 80;
	return 0;
}

/* g2ctx (read only, request 55): the 3D runner context, 8 words per call, 24 calls (0x2e8 bytes at heap 0x177c8, the base g2pc found in every run); m2sel 67, label mKy */
static int f3_g2ctx(void)
{
	const u32 base = 0x177c8;
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded || base + 0x2e8 > f3.heap_used)
		return -EBUSY;
	if (g2ctx_call >= 24)
		g2ctx_call = 0;
	for (i = 0; i < 8; i++)
		f3.m2[i] = 8 * g2ctx_call + i < 0x2e8 / 4 ? f3_rd(base + 4 * (8 * g2ctx_call + i)) : 0;
	g2ctx_call++;
	f3.m2sel = 67;
	return 0;
}

/* g2rgn (read only, request 55): region headers (320 words) and TPC (512 words) now against their snapshot taken before the 3D kick: m2 = rgn diffs, tpc diffs, then up to 3 x {offset, new word}; m2sel 68, label mKz */
static int f3_g2rgn(void)
{
	u32 i, nr = 0, nt = 0, k = 0, v;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	memset(f3.m2, 0, sizeof(f3.m2));
	for (i = 0; i < 320; i++) {
		v = f3_rd(F3_RGN + 4 * i);
		if (v != rgn_snap[i]) {
			if (k < 3) {
				f3.m2[2 + 2 * k] = F3_RGN + 4 * i;
				f3.m2[3 + 2 * k] = v;
				k++;
			}
			nr++;
		}
	}
	for (i = 0; i < 512; i++) {
		v = f3_rd(f3_tpc_off + 4 * i);
		if (v != tpc_snap[i]) {
			if (k < 3) {
				f3.m2[2 + 2 * k] = f3_tpc_off + 4 * i;
				f3.m2[3 + 2 * k] = v;
				k++;
			}
			nt++;
		}
	}
	f3.m2[0] = nr;
	f3.m2[1] = nt;
	f3.m2sel = 68;
	return 0;
}

/* g2x4 (request 55, register reads, risk unknown: only as the LAST step of a boot): the PM's TA-side (0x210 0x220 0x390) and 3D-side (0x218 0x230 0x398) context registers and EVENT_STATUS 0x130 twice; m2sel 69, label mK{ */
static int f3_g2x4(void)
{
	static const u16 off4[8] = { 0x210, 0x218, 0x220, 0x230, 0x390, 0x398, 0x130, 0x130 };
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "g2x4-not-state-1");
	for (i = 0; i < 8; i++)
		f3.m2[i] = readl(core_regs + off4[i]);
	f3.m2sel = 69;
	return 0;
}

/* g2tgt (read only, h90): the render target words, 8 per call (the target is F3_TGT, nw words from the blob header, at most 4096): m2sel 70, label mK|. Lets the host draw what the 3D job wrote (or the sentinel where it wrote nothing). */
static int f3_g2tgt(void)
{
	u32 nw = f3_rd(F3_BLOB + 0x14), i;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.gfx || !nw || nw > (f3_host_on ? f3_host_np << 10 : 262144))
		return -EBUSY;
	if (g2tgt_call * 8 >= nw)
		g2tgt_call = 0;
	for (i = 0; i < 8; i++)
		f3.m2[i] = g2tgt_call * 8 + i < nw ? f3_trd(g2tgt_call * 8 + i) : 0;
	g2tgt_call++;
	f3.m2sel = 70;
	return 0;
}

/* g2kick (request 53): MTS 0x11 again, no new work entry (Orchard s8003_publish: a doorbell for an entry the firmware took adds no work). m2 = 3D stamp +0x1844 before, after 50 ms, 3D lane consumer, producer. Label mKw (m2sel 65). */
static int f3_g2kick(void)
{
	u32 ch = F3_TDCH, ctl = f3_rd(F3_ROOT + 0x08) & 0xffffff;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.gfx)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "g2kick-not-state-1");
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = f3_rd(ch + 0x1844);
	f3_dc_kick(0x11);
	msleep(50);
	f3_drain();
	f3.m2[1] = f3_rd(ch + 0x1844);
	f3.m2[2] = f3_rd(ctl);
	f3.m2[3] = f3_rd(ctl + 0x10);
	f3.m2sel = 65;
	return 0;
}

/* g2x (read only, state 1): RGX registers the firmware's 3D/TA start ops load from the records, read back after the job: call 1 = 0xf18 ISP_MTILE_SIZE, 0xf38 ISP_CTL, 0x618/0x620/0x628 EVENT_PIXEL_PDS_CODE/DATA/INFO, 0x6a0, 0x6a8, 0x6b0 PDS_BGRND0-2; call 2 = 0x6b8 PDS_BGRND3, 0x1510, 0x1550 PBESTATE_REG_WORD0/1 (target 0), 0xc28 TE_PSG, 0x408 VDM_CTRL_STREAM_BASE, 0x470 (TA program pointer), 0x4a0 (CDM context-store status), 0x130 EVENT_STATUS. Label mKs (m2sel 61). */
static int f3_g2x(void)
{
	static const u16 off[3][8] = {
		{ 0xf18, 0xf38, 0x618, 0x620, 0x628, 0x6a0, 0x6a8, 0x6b0 },
		{ 0x6b8, 0x1510, 0x1550, 0xc28, 0x408, 0x470, 0x4a0, 0x130 },
		{ 0x8238, 0x1040, 0x8388, 0x4070, 0xfd8, 0xfc0, 0x138, 0x130 },	/* request 49: the pipe selectors and the 0x1040 poll register, the A9/A8 pixel-output words, the occlusion base, EVENT_CLEAR, EVENT_STATUS */
	};
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "g2x-not-state-1");
	for (i = 0; i < 8; i++)
		f3.m2[i] = readl(core_regs + off[g2x_call % 3][i]);
	g2x_call++;
	f3.m2sel = 61;
	return 0;
}

/* f3j2r (J2): flush the SLC (RGX 0x3818 <- 1, poll 0x3898), then read the output page back from RAM. m2 = out +0, +4, +8, +0xc, 0x3898, stamp +0x944, 0x130, 0x12b0. */
static int f3_j2r(void)
{
	u32 i, v = 0;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.j2)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "f3j2r-not-state-1");
	writel(1, core_regs + 0x3818);
	mb();
	for (i = 0; i < 200; i++) {
		v = readl(core_regs + 0x3898);
		if ((v & 0xff) == 0xff)
			break;
		msleep(1);
	}
	msleep(5);
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = f3_rd(F3_OUTPG);
	f3.m2[1] = f3_rd(F3_OUTPG + 4);
	f3.m2[2] = f3_rd(F3_OUTPG + 8);
	f3.m2[3] = f3_rd(F3_OUTPG + 12);
	f3.m2[4] = v;
	f3.m2[5] = f3_rd(F3_CHAN + 0x944);
	f3.m2[6] = readl(core_regs + 0x130);
	f3.m2[7] = readl(core_regs + 0x12b0);
	f3.m2sel = 45;
	f3.j2q = 0;
	return 0;
}

/* f3j2q (J2, read only): the next 8 words of the output page (call after f3j2r; each call advances by 8 words, the first returns words 0..7; page words 0..1023). Label mKg. */
static int f3_j2q(void)
{
	u32 i;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.j2 || f3.j2q >= 128)
		return -EBUSY;
	for (i = 0; i < 8; i++)
		f3.m2[i] = f3_rd(F3_OUTPG + 4 * (f3.j2q * 8 + i));
	f3.j2q++;
	f3.m2sel = 49;
	return 0;
}

/* f3j2z (J2c diagnostics, read only): zero page words 0..3 (a store through a zero address pair lands there), the argument entry in the pipeline heap page (+0x1a0, +0x1a4, +0x1a8), the stream page word 0. m2 = zp0, zp1, zp2, zp3, entry lo, entry hi, entry word 2, stream0. */
static int f3_j2z(void)
{
	if (state != ST_IDENTIFIED || !f3.loaded || !f3.j2)
		return -EBUSY;
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = f3_rd(F3_ZP);
	f3.m2[1] = f3_rd(F3_ZP + 4);
	f3.m2[2] = f3_rd(F3_ZP + 8);
	f3.m2[3] = f3_rd(F3_ZP + 12);
	f3.m2[4] = f3_rd(F3_USCPG + 0x1a0);
	f3.m2[5] = f3_rd(F3_USCPG + 0x1a4);
	f3.m2[6] = f3_rd(F3_USCPG + 0x1a8);
	f3.m2[7] = f3_rd(F3_STREAM);
	f3.m2sel = 46;
	return 0;
}

/* f3fltA / f3fltB (request 35 t2, read only, state 1): the BIF fault census. A: 0x12b0 0x12b8 0x12bc (bank 0 status, request, high), 0x12c0 0x12c8 0x12cc (bank 1), 0x12d0 (BIF_MMU_STATUS), 0x13e0 (BIF_FAULT_READ).
 * B: 0x130 (EVENT_STATUS), 0x1430 0x1438 0x143c (TEXAS bank 0), 0 0 0 0. */
static int f3_flt(int which)
{
	static const u16 off[2][8] = {{0x12b0, 0x12b8, 0x12bc, 0x12c0, 0x12c8, 0x12cc, 0x12d0, 0x13e0}, {0x130, 0x1430, 0x1438, 0x143c, 0, 0, 0, 0}};
	int i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "f3flt-not-state-1");
	memset(f3.m2, 0, sizeof(f3.m2));
	for (i = 0; i < 8; i++)
		if (off[which][i])
			f3.m2[i] = readl(core_regs + off[which][i]);
	f3.m2sel = 47 + which;
	return 0;
}

static int f3_j1p(void)
{
	u32 i, c = 0, st1 = 0;

	if (state != ST_IDENTIFIED || !f3.loaded || !f3.job)
		return -EBUSY;
	for (i = 0; i < 250; i++) {
		f3_drain();
		c = f3_rd(F3_CL_CTL);
		st1 = f3_rd(F3_CHAN + 0x944);
		if (c == f3.cl_prod && st1 == f3.seq)
			break;
		msleep(1);
	}
	f3.cl_ms += i;
	f3.wr = f3_rd(f3.ev_ctl + 0x10);
	writel(f3.wr & 0xff, f3.cpu + f3.ev_ctl);
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = c;
	f3.m2[1] = f3.cl_prod;
	f3.m2[2] = f3_rd(F3_CHAN + 0x940);
	f3.m2[3] = st1;
	f3.m2[4] = f3_rd(F3_CHAN + 0x100);
	f3.m2[5] = f3_rd(F3_CHAN + 0x140);
	f3.m2[6] = readl(core_regs + 0x130);
	f3.m2[7] = readl(core_regs + 0x12b0);
	f3.m2sel = 44;
	return 0;
}

/* f3n2 (request 22 P1): RGX 0xb08 / 0xb10 / 0xb20 before the kick, right after it, and 0xb08 / 0xb10 10 ms later. f3dcN = the doorbell with MTS_SCHEDULE <- 0 (P3, the firmware's own self-kick value). */
static int f3_n2(void)
{
	memcpy(f3.m2, f3.n2, sizeof(f3.m2));
	f3.m2sel = 32;
	return 0;
}

static int f3_bc8(void)
{
	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "f3bc8-not-state-1");
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = readl(core_regs + 0xbc8);
	writel(1, core_regs + 0xbc8);
	mb();
	f3.m2[1] = readl(core_regs + 0xbc8);
	mdelay(10);
	f3.m2[2] = readl(core_regs + 0xbc8);
	f3.m2[3] = readl(core_regs + 0xba8);
	f3.m2[4] = readl(core_regs + 0xbb0);
	f3.m2sel = 31;
	return 0;
}

/* f3mtsA / f3mtsB (request 20 M1): plain RGX reads of the MTS state, state 1 only. A: 0xb30 0xb38 (BG DM assoc thread 0/1), 0xb40 0xb48 (INT DM assoc), 0xb50 (wrapper cfg), 0xb98 0xba0 (INT/BG ctx),
 * 0xba8 (counted schedule, DM0 in bits 7:0). B: 0xbb0 (MTS int status), 0xbc8 (schedule enable), 0xb58..0xb80 (DM0..DM5 interrupt enable). Run before and after f3dcE. */
static int f3_mts(int which)
{
	static const u16 off[2][8] = {{0xb30, 0xb38, 0xb40, 0xb48, 0xb50, 0xb98, 0xba0, 0xba8}, {0xbb0, 0xbc8, 0xb58, 0xb60, 0xb68, 0xb70, 0xb78, 0xb80}};
	int i;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
		return fail(-EBUSY, "f3mts-not-state-1");
	for (i = 0; i < 8; i++)
		f3.m2[i] = readl(core_regs + off[which][i]);
	f3.m2sel = 28 + which;
	return 0;
}

/* f3dcp: poll the device-control consumer up to 250 ms per call (repeat for the 3 s deadline), draining the event ring. m2 = consumer, producer, event wr, TAG_SEEN[1], elapsed ms,
 * first event record type, MMU_ROOT[0] low, MMU_ROOT[1] low. */
static int f3_dc_poll(void)
{
	u32 i, c = 0;

	if (state != ST_IDENTIFIED || !f3.loaded)
		return -EBUSY;
	for (i = 0; i < 250; i++) {
		c = f3_rd(F3_DC_CTL);
		if (c == f3.dc_prod)
			break;
		msleep(1);
	}
	f3.dc_ms += i;
	f3.wr = f3_rd(f3.ev_ctl + 0x10);
	writel(f3.wr & 0xff, f3.cpu + f3.ev_ctl);
	memset(f3.m2, 0, sizeof(f3.m2));
	f3.m2[0] = c;
	f3.m2[1] = f3.dc_prod;
	f3.m2[2] = f3.wr;
	f3.m2[3] = f3_rd(F3_TAG_SEEN + 4);
	f3.m2[4] = f3.dc_ms;
	f3.m2[5] = f3_rd(f3.ev_buf);
	f3.m2[6] = f3_rd(F3_MMU_ROOT);
	f3.m2[7] = f3_rd(F3_MMU_ROOT + 8);
	f3.m2sel = 27;
	return 0;
}

static ssize_t f3_img_write(struct file *file, struct kobject *kobj, const struct bin_attribute *attr, char *buf, loff_t off, size_t count)
{
	if (!f3.cpu || f3.loaded || off < 0 || off + count > F3_IMGMAX)
		return -EINVAL;
	memcpy(f3.cpu + off, buf, count);
	return count;
}
static const BIN_ATTR_WO(f3_img, F3_IMGMAX);

/* f3_tgt (read-only binary attribute, h118): the render target's bytes (up to 256 KiB), so that the host can copy a big target to /dev/fb0 (the console layer keeps what is written through /dev/fb0) */
static ssize_t f3_tgt_read(struct file *file, struct kobject *kobj, const struct bin_attribute *attr, char *buf, loff_t off, size_t count)
{
	size_t len = f3_host_on ? (size_t)f3_host_np << 12 : f3_tgt_huge ? 0x100000 : f3_tgt_big ? 0x40000 : 0x4000;

	if (!f3.cpu || !f3.gfx || off < 0 || (size_t)off >= len)
		return 0;
	if (count > len - off)
		count = len - off;
	if (f3_host_on && f3_host) {
		if (!off)
			f3_host_sync_cpu();
		memcpy(buf, (u8 *)f3_host + off, count);
		return count;
	}
	memcpy(buf, f3.cpu + f3_tgt_off + off, count);
	return count;
}
static const BIN_ATTR_RO(f3_tgt, 0x1000000);

/* f3_heap (read-only binary attribute, h124): the first 1 MiB of the DMA region = the firmware heap (fwaddr 0xc0000000 + offset), read-only CPU reads of our own coherent memory. For the ring-lane stride probe (request 93: LOG_CTL lanes at heap 0x50000, a producer at +0x30 means a 0x20 stride, at +0x40 means 0x30) and any later heap look without a new dump step. */
static ssize_t f3_heap_read(struct file *file, struct kobject *kobj, const struct bin_attribute *attr, char *buf, loff_t off, size_t count)
{
	if (!f3.cpu || off < 0 || off >= 0x100000)
		return 0;
	if (count > 0x100000 - off)
		count = 0x100000 - off;
	memcpy(buf, f3.cpu + off, count);
	return count;
}
static const BIN_ATTR_RO(f3_heap, 0x100000);

static int step_h(int n, int mode)
{
	int i;
	u32 v = 0;

	if (state != ST_IDENTIFIED || !(wr.w2a_done || h_nowr) || hs.next != n)
		return -EBUSY;
	if (n == 7)
		hs.f2 = mode;
	if (n == 8)
		hs.skip20000 = mode == 3;
	hs.next = n + 1;
	if (n == 3 && mode == 20)
		return step_at();
	if (n == 6 && mode >= 10) {	/* boot 26 (research request 7): h6+h7+h8 in ONE call, no sleep, Apple's order. mode 10 empty list, 11 h7d entry. Load-backs after every store except +0x20000. */
		hs.f2 = mode;
		hs.next = 9;
		cfg_n = 0;
		writel(0x40000000, gpc_regs);
		(void)readl(gpc_regs);
		cfg_readback = true;
		if (mode == 11) {
			cfg_put(0x3808 | 0xff << 16);
			cfg_put(0);
		}
		cfg_put(0xffff0000);
		cfg_readback = false;
		wmb();
		writel(0, gpc_regs + 0x20000);
		return 0;
	}
	switch (n) {
	case 0:
		if ((readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
			return fail(-EBUSY, "h-gpc-not-state-1");
		/* byte-identical to g0 (the passing run): no framebuffer writes in this call; run z0 before h0 for crumbs */
		writel(0x10, gpc_regs + GPC_STATE);
		return 0;
	case 1:
		hs.r1 = readl(gpc_regs + GPC_STATE);
		h_obs(0);
		return 0;
	case 2:
		for (i = 0; i < 200000; i++) {
			v = readl(gpc_regs + GPC_STATE);
			if (!(v & 0x10))
				break;
			udelay(10);
		}
		return i == 200000 ? fail(-ETIMEDOUT, "h2-poll-timeout") : 0;
	case 3:
		if (mode == 8 || mode == 12) {	/* h3pb (mode 12) = h3p plus bridge re-apply (boot 30); h3p (research request 6): Apple power-cycles GFX between the first wake and the stream. Off, read PS only, on, 2nd state-0 request. */
			int ret;

			ret = pm_runtime_put_sync(consumer);
			hs.ps_off = readl(pmgr + PM_GFX_PS);
			if (ret < 0)
				return fail(ret, "h3p-runtime-put");
			ret = pm_runtime_get_sync(consumer);
			hs.ps_on = readl(pmgr + PM_GFX_PS);
			if (ret < 0)
				return fail(ret, "h3p-runtime-get");
			if (hs.ps_on != 0x3ff)
				return fail(-EIO, "h3p-gfx-not-active");
			if (mode == 12) {	/* Apple re-applies bridge-settings-9/10 (66 stores) after every GFX power-on (request 9); the runner did it only once in batch */
				int t;

				for (t = 0; t < 2; t++)
					for (i = 0; i < 33; i++) {
						writel(bridge_plan[t][i][1], bridge_regs[t] + bridge_plan[t][i][0]);
						mb();
					}
			}
			for (i = 0; i < 200000; i++) {	/* Apple setter: poll busy, store 0x10, one load */
				if (!(readl(gpc_regs + GPC_STATE) & 0x10))
					break;
				udelay(10);
			}
			if (i == 200000)
				return fail(-ETIMEDOUT, "h3p-pre-poll");
			writel(0x10, gpc_regs + GPC_STATE);
			(void)readl(gpc_regs + GPC_STATE);
			for (i = 0; i < 200000; i++) {
				if (!(readl(gpc_regs + GPC_STATE) & 0x10))
					break;
				udelay(10);
			}
			if (i == 200000)
				return fail(-ETIMEDOUT, "h3p-post-poll");
		}
		msleep(100);
		hs.r3 = readl(gpc_regs + 0x10);
		return 0;
	case 4:
		writel(0, gpc_regs + 0x10);
		return 0;
	case 5:
		hs.r5 = readl(gpc_regs + 0x10);
		h_obs(1);
		return hs.r5 ? fail(-EIO, "h5-int-enable-not-zero") : 0;
	case 6:
		if (mode == 9) {	/* boot 25 (research request 7): read the override's reset value once, >=1 ms after the last Fender access */
			udelay(2000);
			hs.x[0] = readl(gpc_regs + 0x20000);
			udelay(2000);
		}
		writel(0x40000000, gpc_regs);
		return 0;
	case 7:
		cfg_n = 0;
		if (hs.f2 == 1) {
			cfg_put64(0x3800, 0x0003550000300001ULL);
			cfg_put(0x3808 | 0xff << 16);
			cfg_put(1);
		} else if (hs.f2 == 13) {	/* h7s (boot A, request 10): Apple's SLC_CTRL_MISC entry alone, 64-bit: 0x3800 <- 0x00035500_00300001 (decode mode 0x32 -> 0x30) */
			cfg_put64(0x3800, 0x0003550000300001ULL);
		} else if (hs.f2 == 14) {	/* h7m (boot D, request 10): META_BOOT 0x0bf8 <- 1 alone, 32-bit entry, each store loaded back. A change outside the SLC; read 0xbf8 in state 1 afterwards */
			cfg_readback = true;
			cfg_put(0x0bf8 | 0xff << 16);
			cfg_put(1);
		} else if (hs.f2 == 15) {	/* h7r (boot C, request 10): Apple's SLC framing: SOFT_RESET x3, SLC pair (0x3800, 0x3808<-1, both 64-bit), SOFT_RESET <- 0. No META_BOOT, no BIF. */
			cfg_put64(0x100, 0x00e7fffffffffc1dULL);
			cfg_put64(0x100, 0x00e7fe071ffffc1dULL);
			cfg_put64(0x100, 0x0000000100000000ULL);
			cfg_put64(0x3800, 0x0003550000300001ULL);
			cfg_put64(0x3808, 1);
			cfg_put64(0x100, 0);
		} else if (hs.f2 == 16) {	/* h7z (run 34 follow-up (1)): SOFT_RESET release alone, 64-bit 0x100 <- 0 (the current value, a no-op write) */
			cfg_put64(0x100, 0);
		} else if (hs.f2 == 17) {	/* h7y (run 34/35 follow-up (3)): SOFT_RESET x3 asserts + release, NO SLC entries */
			cfg_put64(0x100, 0x00e7fffffffffc1dULL);
			cfg_put64(0x100, 0x00e7fe071ffffc1dULL);
			cfg_put64(0x100, 0x0000000100000000ULL);
			cfg_put64(0x100, 0);
		} else if (hs.f2 == 18) {	/* h7q (R1, request 11): GARTEN-only assert (Apple's third value) + release */
			cfg_put64(0x100, 0x0000000100000000ULL);
			cfg_put64(0x100, 0);
		} else if (hs.f2 == 19) {	/* h7p (R2): SLC-only assert (bit 27, the value Apple's stop path writes) + release */
			cfg_put64(0x100, 0x0000000008000000ULL);
			cfg_put64(0x100, 0);
		} else if (hs.f2 == 21) {	/* h7k (X1, request 12): run 36's four SOFT_RESET entries, META_BOOT 0x0bf8 <- 1 last (loaded back). Use with h8n: no state-0 release, the 0->1 request applies the list */
			cfg_put64(0x100, 0x00e7fffffffffc1dULL);
			cfg_put64(0x100, 0x00e7fe071ffffc1dULL);
			cfg_put64(0x100, 0x0000000100000000ULL);
			cfg_put64(0x100, 0);
			cfg_readback = true;
			cfg_put(0x0bf8 | 0xff << 16);
			cfg_put(1);
		} else if (hs.f2 == 22) {	/* h7l (X4, request 12): X1's four SOFT_RESET entries, then the SLC pair (0x3800, 0x3808 <- 1, 64-bit), META_BOOT last (loaded back). Use with h8n; expect 0x3800/0x3808 changed at h11 */
			cfg_put64(0x100, 0x00e7fffffffffc1dULL);
			cfg_put64(0x100, 0x00e7fe071ffffc1dULL);
			cfg_put64(0x100, 0x0000000100000000ULL);
			cfg_put64(0x100, 0);
			cfg_put64(0x3800, 0x0003550000300001ULL);
			cfg_put64(0x3808, 1);
			cfg_readback = true;
			cfg_put(0x0bf8 | 0xff << 16);
			cfg_put(1);
		} else if (hs.f2 == 23) {	/* h7a (run 41 follow-up): Apple's exact order, SOFT_RESET x3 asserts, SLC pair (0x3800, 0x3808 <- 1), SOFT_RESET release, then META_BOOT last (loaded back). Use with h8n; does 0x3808 read 1 at h11? */
			cfg_put64(0x100, 0x00e7fffffffffc1dULL);
			cfg_put64(0x100, 0x00e7fe071ffffc1dULL);
			cfg_put64(0x100, 0x0000000100000000ULL);
			cfg_put64(0x3800, 0x0003550000300001ULL);
			cfg_put64(0x3808, 1);
			cfg_put64(0x100, 0);
			cfg_readback = true;
			cfg_put(0x0bf8 | 0xff << 16);
			cfg_put(1);
		} else if (hs.f2 == 24 || hs.f2 == 25) {	/* h7f1 / h7f2 (F3a): the blob's ConfigRAM list; f1 omits the final SOFT_RESET release (5 words incl. terminator), META stays in reset */
			u32 k, nw = hs.f2 == 24 ? f3.rel_idx : f3.nwords - 1;

			if (!f3.loaded)
				return fail(-EBUSY, "h7f-not-loaded");
			cfg_readback = true;
			for (k = 0; k < nw; k++)
				cfg_put(f3_rd(F3_HDR + 0x40 + 4 * k));
		} else if (hs.f2 == 7) {	/* h7g: Apple's SOFT_RESET framing (3 asserts, no META_BOOT/BIF) around the 0x3808 no-op, then release */
			cfg_put64(0x100, 0x00e7fffffffffc1dULL);
			cfg_put64(0x100, 0x00e7fe071ffffc1dULL);
			cfg_put64(0x100, 0x0000000100000000ULL);
			cfg_put64(0x3808, 0);
			cfg_put64(0x100, 0);
		} else if (hs.f2 == 6) {	/* h7f: Apple's exact 64-bit encoding of the 0x3808 no-op (0x3808 <- 0): {reg+4, hi, reg|ff, lo} */
			cfg_put64(0x3808, 0);
		} else if (hs.f2 == 5) {	/* h7e: as h7d (no-op entry) but every store is loaded back, Apple-style */
			cfg_readback = true;
			cfg_put(0x3808 | 0xff << 16);
			cfg_put(0);
		} else if (hs.f2 == 4) {	/* h7d: ONE entry writing the CURRENT value (SLC 0x3808 <- 0) */
			cfg_put(0x3808 | 0xff << 16);
			cfg_put(0);
		} else if (hs.f2 == 2) {	/* h7c: ONE 32-bit entry only (SLC 0x3808 <- 1) */
			cfg_put(0x3808 | 0xff << 16);
			cfg_put(1);
		}
		cfg_put(0xffff0000);
		cfg_readback = false;
		if (hs.f2 == 9) {	/* boot 25: empty list (run 11 sequence), then +0 (bit 29 = Fender timer sleep?) and GPC_STATE, >=1 ms apart */
			msleep(100);
			hs.x[1] = readl(gpc_regs);
			udelay(2000);
			hs.x[2] = readl(gpc_regs + GPC_STATE);
		}
		return 0;
	case 8:
		wmb();
		msleep(100);
		if (!hs.skip20000)	/* h8n: no core-word store (runs 12/13: any non-empty list hung at this store) */
			writel(0, gpc_regs + 0x20000);
		return 0;	/* no PMGR/RGX read after the store: h_obs(2) now runs at the end of h9, after the Fender poll */
	case 9:
		for (i = 0; i < 200000; i++) {
			v = readl(gpc_regs + GPC_STATE);
			if (!(v & 0x10))
				break;
			udelay(10);
		}
		if (i == 200000)
			return fail(-ETIMEDOUT, "h9-poll-timeout");
		h_obs(2);
		return 0;
	case 10:
		msleep(100);
		writel(0x11, gpc_regs + GPC_STATE);
		h_obs(3);
		return 0;
	case 11:
		for (i = 0; i < 200000; i++) {
			v = readl(gpc_regs + GPC_STATE);
			if (!(v & 0x10))
				break;
			udelay(10);
		}
		h_obs(4);
		if (i == 200000 || (v & 0x1f) != 0x01)
			return fail(-EIO, "h11-state1-not-reached");
		udelay(20);
		hs.p5 = readl(pmgr + PM_PAGE5_4);
		if (!(hs.p5 & 0x40000000))
			return fail(-EIO, "h11-pll-lock-clear");
		hs.x[0] = readl(core_regs + 0xbf8);	/* boot D: META_BOOT after the walk (state 1) */
		hs.s0 = readl(core_regs + 0x3800);
		hs.s4 = readl(core_regs + 0x3804);
		hs.s8 = readl(core_regs + 0x3808);
		hs.core = readl(core_regs + 0x20);
		return hs.core != res.core ? fail(-EIO, "h11-core-mismatch") : 0;
	case 12:
		/* only from state 1 with PLL locked (h11 passed): release the ConfigRAM walk, then re-read SLC and core */
		if (hs.p5 != 0x40000000 || (readl(gpc_regs + GPC_STATE) & 0x1f) != 0x01)
			return fail(-EBUSY, "h12-not-state-1");
		msleep(100);
		writel(0, gpc_regs + 0x20000);
		for (i = 0; i < 200000; i++) {
			v = readl(gpc_regs + GPC_STATE);
			if (!(v & 0x10))
				break;
			udelay(10);
		}
		hs.r5 = v;
		if (mode == 1)	/* h12s (X2, request 12): store + poll only, no RGX read after the release */
			return i == 200000 ? fail(-ETIMEDOUT, "h12-poll-timeout") : 0;
		hs.s0 = readl(core_regs + 0x3800);
		hs.s4 = readl(core_regs + 0x3804);
		hs.s8 = readl(core_regs + 0x3808);
		hs.x[0] = readl(core_regs + 0xbf8);	/* W1S: META_BOOT after a walk released in state 1 */
		/* SOFT_RESET read removed: it hung h12 in run 38 */
		hs.core = readl(core_regs + 0x20);
		return i == 200000 ? fail(-ETIMEDOUT, "h12-poll-timeout") : 0;
	}
	return -EINVAL;
}

/*
 * Z-steps: isolate what the passing g-run did not do. Repeatable, no hardware access except the named one.
 *   z0  blank the crumb row and draw mark 1 (framebuffer writes only)
 *   z1  msleep(100) only
 *   z2  draw mark 2 (framebuffer write only)
 *   z3  read GPC +0x1000 ten times back-to-back (no delay), recorded in status
 */
static u32 z_last[10];
static bool z3_done;

static int step_z(int n)
{
	int i;

	if (state != ST_IDENTIFIED || !wr.w2a_done)
		return -EBUSY;
	switch (n) {
	case 0:
		fb_crumb_clear();
		fb_crumb_mark(1);
		return 0;
	case 1:
		msleep(100);
		return 0;
	case 2:
		fb_crumb_mark(2);
		return 0;
	case 3:
		for (i = 0; i < 10; i++)
			z_last[i] = readl(gpc_regs + GPC_STATE);
		z3_done = true;
		return 0;
	}
	return -EINVAL;
}

/* f3rearm (multi-shot, h86): after a shot, power the GFX domain off and put the module back in the state step_pmgr leaves (ST_PMGR_DONE), so the host can run `activate`, `batch` and a whole new shot (f3upload, f3load, ...) in the same boot.
 * The PMGR stores of step_pmgr stay in place: h3pb already power-cycles the domain with them applied, and `batch` ran after them in the first shot too. Software state is reset (all one-shot flags, h/g/f/wr/res records, call counters); the f3 DMA buffer is kept
 * and zeroed, so the next blob must be uploaded again (and f3alloc must NOT be repeated: the buffer exists). Only from ST_IDENTIFIED: after a failure the hardware state is unknown and the host must stop. A hang here resets the iPad like any hang. */
static int step_rearm(void)
{
	void *cpu = f3.cpu;
	dma_addr_t dma = f3.dma;
	bool show = f3.show;
	u32 ps;
	int ret, i;

	if (state != ST_IDENTIFIED)
		return -EBUSY;
	ret = pm_runtime_put_sync(consumer);
	ps = PR(PM_GFX_PS);
	if (ret < 0)
		return fail(ret, "rearm-runtime-put");
	if (ps & 0xf0)
		return fail(-EIO, "rearm-gfx-not-off");
	vfree(f3.snap);
	if (cpu)
		memset(cpu, 0, F3_SIZE);
	memset(&f3, 0, sizeof(f3));
	f3.cpu = cpu;
	f3.dma = dma;
	f3.show = show;
	memset(&res, 0, sizeof(res));
	memset(&wr, 0, sizeof(wr));
	memset(fr, 0, sizeof(fr));
	memset(&gs, 0, sizeof(gs));
	memset(&hs, 0, sizeof(hs));
	for (i = 0; i < 3; i++)
		atomic_set(&f_attempted[i], 0);
	atomic_set(&w1_attempted, 0);
	atomic_set(&w2a_attempted, 0);
	atomic_set(&activate_attempted, 0);
	atomic_set(&batch_attempted, 0);
	cfg_n = 0;
	cfg_readback = false;
	autopm_done = false;
	h_nowr = false;
	z3_done = false;
	peek_valid = false;
	meta_valid = false;
	g2s_call = 0;
	g2x_call = 0;
	g2ctx_call = 0;
	g2tgt_call = 0;
	g1pd_at = 0;
	g1rd_at = 0;
	g1ax_at = 0;
	g1rg_at = 0;
	g1pf_at = 0;
	g3clk_at = 0;
	memset(rgn0_snap, 0, sizeof(rgn0_snap));
	memset(tpc0_snap, 0, sizeof(tpc0_snap));
	memset(rgn_snap, 0, sizeof(rgn_snap));
	memset(tpc_snap, 0, sizeof(tpc_snap));
	res.gfx_ps = ps;
	strscpy(reason, "-", sizeof(reason));
	state = ST_PMGR_DONE;
	return 0;
}

static ssize_t step_store(struct device *dev, struct device_attribute *attr, const char *buf, size_t count)
{
	int ret;

	mutex_lock(&lock);
	if (sysfs_streq(buf, "precheck"))
		ret = step_precheck();
	else if (sysfs_streq(buf, "pmgr"))
		ret = step_pmgr();
	else if (sysfs_streq(buf, "activate"))
		ret = step_activate();
	else if (sysfs_streq(buf, "batch"))
		ret = step_batch();
	else if (sysfs_streq(buf, "f3rearm"))
		ret = step_rearm();
	else if (sysfs_streq(buf, "w1"))
		ret = step_w1();
	else if (sysfs_streq(buf, "hn"))
		ret = step_hn();
	else if (sysfs_streq(buf, "pa"))
		ret = step_pa();
	else if (sysfs_streq(buf, "w2a"))
		ret = step_w2a();
	else if (sysfs_streq(buf, "z0"))
		ret = step_z(0);
	else if (sysfs_streq(buf, "z1"))
		ret = step_z(1);
	else if (sysfs_streq(buf, "z2"))
		ret = step_z(2);
	else if (sysfs_streq(buf, "z3"))
		ret = step_z(3);
	else if (sysfs_streq(buf, "g0"))
		ret = step_g(0);
	else if (sysfs_streq(buf, "g1"))
		ret = step_g(1);
	else if (sysfs_streq(buf, "g2"))
		ret = step_g(2);
	else if (sysfs_streq(buf, "g3"))
		ret = step_g(3);
	else if (sysfs_streq(buf, "g4"))
		ret = step_g(4);
	else if (sysfs_streq(buf, "h0"))
		ret = step_h(0, 0);
	else if (sysfs_streq(buf, "h1"))
		ret = step_h(1, 0);
	else if (sysfs_streq(buf, "h2"))
		ret = step_h(2, 0);
	else if (sysfs_streq(buf, "h3"))
		ret = step_h(3, 0);
	else if (sysfs_streq(buf, "h4"))
		ret = step_h(4, 0);
	else if (sysfs_streq(buf, "h5"))
		ret = step_h(5, 0);
	else if (sysfs_streq(buf, "h6"))
		ret = step_h(6, 0);
	else if (sysfs_streq(buf, "h7"))
		ret = step_h(7, 0);
	else if (sysfs_streq(buf, "h8"))
		ret = step_h(8, 0);
	else if (sysfs_streq(buf, "h8n"))
		ret = step_h(8, 3);
	else if (sysfs_streq(buf, "h9"))
		ret = step_h(9, 0);
	else if (sysfs_streq(buf, "h10"))
		ret = step_h(10, 0);
	else if (sysfs_streq(buf, "h11"))
		ret = step_h(11, 0);
	else if (sysfs_streq(buf, "h12"))
		ret = step_h(12, 0);
	else if (sysfs_streq(buf, "h12s"))
		ret = step_h(12, 1);
	else if (sysfs_streq(buf, "h7k"))
		ret = step_h(7, 21);
	else if (sysfs_streq(buf, "h7l"))
		ret = step_h(7, 22);
	else if (sysfs_streq(buf, "h7a"))
		ret = step_h(7, 23);
	else if (sysfs_streq(buf, "h7f1"))
		ret = step_h(7, 24);
	else if (sysfs_streq(buf, "h7f2"))
		ret = step_h(7, 25);
	else if (sysfs_streq(buf, "f3alloc"))
		ret = f3_alloc();
	else if (sysfs_streq(buf, "f3load"))
		ret = f3_load();
	else if (sysfs_streq(buf, "f3poll"))
		ret = f3_poll();
	else if (sysfs_streq(buf, "f3bif"))
		ret = f3_bif();
	else if (sysfs_streq(buf, "f3sum"))
		ret = f3_sum();
	else if (sysfs_streq(buf, "f3chg"))
		ret = f3_chg();
	else if (sysfs_streq(buf, "f3pc"))
		ret = f3_pc();
	else if (sysfs_streq(buf, "f3regA"))
		ret = f3_reg(0);
	else if (sysfs_streq(buf, "f3regB"))
		ret = f3_reg(1);
	else if (sysfs_streq(buf, "f3regC"))
		ret = f3_reg(2);
	else if (sysfs_streq(buf, "f3pch"))
		ret = f3_pch();
	else if (sysfs_streq(buf, "f3tb"))
		ret = f3_tb();
	else if (sysfs_streq(buf, "f3usc"))
		ret = f3_usc();
	else if (sysfs_streq(buf, "f3halt"))
		ret = f3_halt();
	else if (sysfs_streq(buf, "f3t1"))
		ret = f3_t1();
	else if (sysfs_streq(buf, "f3kick"))
		ret = f3_kick();
	else if (sysfs_streq(buf, "f3slc"))
		ret = f3_slc();
	else if (sysfs_streq(buf, "f3dcE"))
		ret = f3_dc_empty();
	else if (sysfs_streq(buf, "f3dcS"))
		ret = f3_dc_slot();
	else if (sysfs_streq(buf, "f3dcp"))
		ret = f3_dc_poll();
	else if (sysfs_streq(buf, "f3dcK"))
		ret = f3_dcK(0x10);
	else if (sysfs_streq(buf, "f3dcN"))
		ret = f3_dcK(0);
	else if (sysfs_streq(buf, "f3dcQ"))
		ret = f3_dcQ();
	else if (sysfs_streq(buf, "f3dcN1"))
		ret = f3_dcK(1);
	else if (sysfs_streq(buf, "f3dcN2"))
		ret = f3_dcK(2);
	else if (sysfs_streq(buf, "f3dcM"))
		ret = f3_dcK(0x30);
	else if (sysfs_streq(buf, "f3x1c"))
		ret = f3_x1c();
	else if (sysfs_streq(buf, "f3j0"))
		ret = f3_j0();
	else if (sysfs_streq(buf, "f3fb"))
		ret = f3_fb();
	else if (sysfs_streq(buf, "f3fbi"))
		ret = f3_fbi();
	else if (sysfs_streq(buf, "f3fbw"))
		ret = f3_fbw();
	else if (sysfs_streq(buf, "f3fbc"))
		ret = f3_fbc();
	else if (sysfs_streq(buf, "f3fbr"))
		ret = f3_fbr();
	else if (sysfs_streq(buf, "f3j1"))
		ret = f3_j1();
	else if (sysfs_streq(buf, "f3fltA"))
		ret = f3_flt(0);
	else if (sysfs_streq(buf, "f3fltB"))
		ret = f3_flt(1);
	else if (sysfs_streq(buf, "f3j2z"))
		ret = f3_j2z();
	else if (sysfs_streq(buf, "f3j2r"))
		ret = f3_j2r();
	else if (sysfs_streq(buf, "f3j2q"))
		ret = f3_j2q();
	else if (sysfs_streq(buf, "g0r"))
		ret = f3_g0();
	else if (sysfs_streq(buf, "g1pm"))
		ret = f3_g1pm();
	else if (sysfs_streq(buf, "g1ta"))
		ret = f3_g1ta();
	else if (sysfs_streq(buf, "g1p"))
		ret = f3_g1p();
	else if (sysfs_streq(buf, "g2fr"))
		ret = f3_g2fr();
	else if (sysfs_streq(buf, "g2p"))
		ret = f3_g2p();
	else if (sysfs_streq(buf, "g2r"))
		ret = f3_g2r();
	else if (sysfs_streq(buf, "g2t"))
		ret = f3_g2t();
	else if (sysfs_streq(buf, "g2x"))
		ret = f3_g2x();
	else if (sysfs_streq(buf, "g2ev"))
		ret = f3_g2ev();
	else if (sysfs_streq(buf, "g2ev2"))
		ret = f3_g2ev2();
	else if (sysfs_streq(buf, "g2ctx"))
		ret = f3_g2ctx();
	else if (sysfs_streq(buf, "g2rgn"))
		ret = f3_g2rgn();
	else if (sysfs_streq(buf, "g2x4"))
		ret = f3_g2x4();
	else if (sysfs_streq(buf, "g1mk"))
		ret = f3_g1mk();
	else if (sysfs_streq(buf, "g1pb"))
		ret = f3_g1pb();
	else if (sysfs_streq(buf, "g1pd"))
		ret = f3_g1pd();
	else if (sysfs_streq(buf, "g1pf"))
		ret = f3_g1pf();
	else if (sysfs_streq(buf, "g3clk"))
		ret = f3_g3clk();
	else if (sysfs_streq(buf, "g3clkw"))
		ret = f3_g3clkw();
	else if (sysfs_streq(buf, "g3clkr"))
		ret = f3_g3clkr();
	else if (sysfs_streq(buf, "g1mt"))
		ret = f3_g1mt();
	else if (sysfs_streq(buf, "g2mr"))
		ret = f3_g2mr();
	else if (sysfs_streq(buf, "g2evd"))
		ret = f3_g2evd();
	else if (sysfs_streq(buf, "g2rgd"))
		ret = f3_g2rgd();
	else if (sysfs_streq(buf, "g2evx"))
		ret = f3_g2evx();
	else if (sysfs_streq(buf, "g2wd"))
		ret = f3_g2wd();
	else if (sysfs_streq(buf, "g2pq"))
		ret = f3_g2pq();
	else if (sysfs_streq(buf, "g2pm"))
		ret = f3_g2pm();
	else if (sysfs_streq(buf, "g2pr"))
		ret = f3_g2pr();
	else if (sysfs_streq(buf, "g2is"))
		ret = f3_g2is();
	else if (sysfs_streq(buf, "g2sr"))
		ret = f3_g2sr();
	else if (sysfs_streq(buf, "g2rr"))
		ret = f3_g2rr();
	else if (sysfs_streq(buf, "g2evr"))
		ret = f3_g2evr();
	else if (sysfs_streq(buf, "g1ax"))
		ret = f3_g1ax();
	else if (sysfs_streq(buf, "g1rg"))
		ret = f3_g1rg();
	else if (sysfs_streq(buf, "g1rd"))
		ret = f3_g1rd();
	else if (sysfs_streq(buf, "g2tgt"))
		ret = f3_g2tgt();
	else if (sysfs_streq(buf, "g2kick"))
		ret = f3_g2kick();
	else if (sysfs_streq(buf, "g2s"))
		ret = f3_g2s();
	else if (sysfs_streq(buf, "g2pc"))
		ret = f3_g2pc();
	else if (sysfs_streq(buf, "f3jn"))
		ret = f3_jn();
	else if (sysfs_streq(buf, "f3draw3"))
		ret = f3_draw3();
	else if (sysfs_streq(buf, "f3draw"))
		ret = f3_draw();
	else if (sysfs_streq(buf, "f3trc"))
		ret = f3_rings(false);
	else if (sysfs_streq(buf, "f3drn"))
		ret = f3_rings(true);
	else if (sysfs_streq(buf, "f3j1p"))
		ret = f3_j1p();
	else if (sysfs_streq(buf, "f3j0p"))
		ret = f3_j0p();
	else if (sysfs_streq(buf, "f3ctl"))
		ret = f3_ctl();
	else if (sysfs_streq(buf, "f3clr"))
		ret = f3_clr();
	else if (sysfs_streq(buf, "f3x1a"))
		ret = f3_x1(0);
	else if (sysfs_streq(buf, "f3x1b"))
		ret = f3_x1(1);
	else if (sysfs_streq(buf, "f3c1"))
		ret = f3_c1();
	else if (sysfs_streq(buf, "f3s1a"))
		ret = f3_s1a();
	else if (sysfs_streq(buf, "f3s1b"))
		ret = f3_s1b();
	else if (sysfs_streq(buf, "f3s2"))
		ret = f3_s2();
	else if (sysfs_streq(buf, "f3b08w"))
		ret = f3_b08w();
	else if (sysfs_streq(buf, "f3b08p"))
		ret = f3_b08p();
	else if (sysfs_streq(buf, "f3n2"))
		ret = f3_n2();
	else if (sysfs_streq(buf, "f3n1"))
		ret = f3_n1();
	else if (sysfs_streq(buf, "f3bc8"))
		ret = f3_bc8();
	else if (sysfs_streq(buf, "f3mtsA"))
		ret = f3_mts(0);
	else if (sysfs_streq(buf, "f3mtsB"))
		ret = f3_mts(1);
	else if (sysfs_streq(buf, "f3t1start"))
		ret = f3_t1start();
	else if (sysfs_streq(buf, "f3coreA"))
		ret = f3_core(0);
	else if (sysfs_streq(buf, "f3coreB"))
		ret = f3_core(1);
	else if (sysfs_streq(buf, "f3coreC"))
		ret = f3_core(2);
	else if (sysfs_streq(buf, "f3coreD"))
		ret = f3_core(3);
	else if (sysfs_streq(buf, "f3coreE"))
		ret = f3_core(4);
	else if (sysfs_streq(buf, "f3coreF"))
		ret = f3_core(5);
	else if (sysfs_streq(buf, "f3timer"))
		ret = f3_timer();
	else if (sysfs_streq(buf, "f3meta"))
		ret = f3_meta();
	else if (sysfs_streq(buf, "f3metaA"))
		ret = f3_meta2(0);
	else if (sysfs_streq(buf, "f3metaB"))
		ret = f3_meta2(1);
	else if (sysfs_streq(buf, "f3metaD"))
		ret = f3_meta2(2);
	else if (sysfs_streq(buf, "f3metaC"))
		ret = f3_meta3();
	else if (sysfs_streq(buf, "h7b"))
		ret = step_h(7, 1);
	else if (sysfs_streq(buf, "h7e"))
		ret = step_h(7, 5);
	else if (sysfs_streq(buf, "h6m"))
		ret = step_h(6, 10);
	else if (sysfs_streq(buf, "h6md"))
		ret = step_h(6, 11);
	else if (sysfs_streq(buf, "h6x"))
		ret = step_h(6, 9);
	else if (sysfs_streq(buf, "h7x"))
		ret = step_h(7, 9);
	else if (sysfs_streq(buf, "h3pb"))
		ret = step_h(3, 12);
	else if (sysfs_streq(buf, "h3p"))
		ret = step_h(3, 8);
	else if (sysfs_streq(buf, "h7g"))
		ret = step_h(7, 7);
	else if (sysfs_streq(buf, "h7f"))
		ret = step_h(7, 6);
	else if (sysfs_streq(buf, "h7s"))
		ret = step_h(7, 13);
	else if (sysfs_streq(buf, "h7m"))
		ret = step_h(7, 14);
	else if (sysfs_streq(buf, "h7r"))
		ret = step_h(7, 15);
	else if (sysfs_streq(buf, "h7z"))
		ret = step_h(7, 16);
	else if (sysfs_streq(buf, "h7y"))
		ret = step_h(7, 17);
	else if (sysfs_streq(buf, "h7q"))
		ret = step_h(7, 18);
	else if (sysfs_streq(buf, "h7p"))
		ret = step_h(7, 19);
	else if (sysfs_streq(buf, "h3at"))
		ret = step_h(3, 20);
	else if (sysfs_streq(buf, "h7d"))
		ret = step_h(7, 4);
	else if (sysfs_streq(buf, "h7c"))
		ret = step_h(7, 2);
	else if (sysfs_streq(buf, "f1a"))
		ret = step_f(2);
	else if (sysfs_streq(buf, "f1"))
		ret = step_f(0);
	else if (sysfs_streq(buf, "f2"))
		ret = step_f(1);
	else
		ret = -EINVAL;
	mutex_unlock(&lock);
	return ret ? ret : count;
}
static DEVICE_ATTR_WO(step);

static ssize_t status_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	ssize_t n;
	/*
	 * The host supervisor (boot/gpu-watchdog-supervisor.c) reads each stage line into char line[512]; a longer line is never
	 * forwarded and the watchdog is no longer fed. That, not a bus hang, ended the F1/f1a/z3/h0 runs of 2026-11-22..24 (lines of
	 * 558-700 bytes). Once an f/h/z3 step has output, the status is compact, and it is capped below 500 bytes in any case.
	 */
	bool compact = hs.next || autopm_done || z3_done || fr[0].done || fr[1].done || fr[2].done;

	mutex_lock(&lock);
	n = sysfs_emit(buf, "state=%s reason=%s skip_pll1=%d skip_pll4=%d crumb=%s crumb_last=%u", st_name[state], reason, skip_pll1, skip_pll4, fb_crumb_state(), fb_crumb_dev.last);
	if (state >= ST_ACTIVE)
		n += sysfs_emit_at(buf, n, " gfx_ps=0x%08x gfx_vid=0x%08x", res.gfx_ps, res.vid);
	if (res.batch_done && !compact)
		n += sysfs_emit_at(buf, n,
				   " core=0x%08x id=0x%08x hi=0x%08x bvnc_rev=%u.%u.%u.%u gpc=0x%08x polls=%u page5=0x%08x bridge_ns=%llu poll_to_core_ns=%llu core_read_ns=%llu",
				   res.core, res.id, res.hi, (res.core >> 24) & 0xff, (res.core >> 16) & 0xff,
				   (res.core >> 8) & 0xff, res.core & 0xff, res.gpc_raw, res.polls, res.page5,
				   res.bridge_ns, res.poll_to_core_ns, res.core_read_ns);
	if (wr.w1_done && !compact)
		n += sysfs_emit_at(buf, n, " w1_before=0x%08x w1_after=0x%08x", wr.w1_before, wr.w1_after);
	if (z3_done)
		n += sysfs_emit_at(buf, n, " z3=%08x,%08x,%08x,%08x,%08x,%08x,%08x,%08x,%08x,%08x", z_last[0], z_last[1], z_last[2], z_last[3], z_last[4], z_last[5], z_last[6], z_last[7], z_last[8], z_last[9]);
	if (gs.next && !compact)
		n += sysfs_emit_at(buf, n, " g_next=%d g_r1=0x%08x g_poll_state=0x%08x g_perr=%d g_p5=0x%08x", gs.next, gs.r1, gs.polls_state, gs.perr, gs.p5);
	{
		static const char *const fn[3] = { "f1", "f2", "f1a" };
		int k;

		for (k = 0; k < 3; k++)
			if (fr[k].done)
				n += sysfs_emit_at(buf, n, " %s_err=%d %s_where=%s %s_gpc=0x%08x/0x%08x/0x%08x/0x%08x %s_p5=0x%08x %s_rgx_read=%d %s_core=0x%08x %s_slc=0x%08x/0x%08x/0x%08x",
						   fn[k], fr[k].err, fn[k], fr[k].where ? fr[k].where : "-", fn[k], fr[k].g_start, fr[k].g_after0,
						   fr[k].g_after20000, fr[k].g_after1, fn[k], fr[k].p5, fn[k], fr[k].rgx_read, fn[k], fr[k].core, fn[k], fr[k].s0, fr[k].s4, fr[k].s8);
	}
	if (autopm_done)
		n += sysfs_emit_at(buf, n, " pa=%08x,%08x", pa_x[0], pa_x[1]);
	if (f3.show) {
		n += sysfs_emit_at(buf, n, " f3=%llx,%u,w%u,s%08x,pc%08x%08x,n%u,e%u,%08x/%08x,%08x,%08x,%08x,bif%d:%08x", (u64)f3.dma, f3.loaded, f3.walk, f3.sum, f3.pw[0], f3.pw[1], f3.nwords, f3.polls, f3.wr, f3.ev_ctl, f3.rec[0], f3.rec[1], f3.rec[2], f3.fault_valid, f3.fault);
		if (f3.mc1v)
			n += sysfs_emit_at(buf, n, " mc1=%08x", f3.mc1);
		if (f3.chgsel)
			n += sysfs_emit_at(buf, n, " chg@%u=%x:%08x,%x:%08x,%x:%08x,%x:%08x", f3.chgsel - 1, f3.chg4[0], f3.chg4[1], f3.chg4[2], f3.chg4[3], f3.chg4[4], f3.chg4[5], f3.chg4[6], f3.chg4[7]);
		else if (f3.late)
			n += sysfs_emit_at(buf, n, " f3x=c%u,%x:%08x,%x:%08x,%x:%08x,s%08x m=%08x,%08x,%08x,%08x,%08x,%08x", f3.chg, f3.chg_off[0], f3.chg_val[0], f3.chg_off[1], f3.chg_val[1], f3.chg_off[2], f3.chg_val[2], f3.sum2,
					   f3.meta[0], f3.meta[1], f3.meta[2], f3.meta[3], f3.meta[4], f3.meta[5]);
		if (f3.m2sel == 10)
			n += sysfs_emit_at(buf, n, " mH%u=%08x*%u,%08x*%u,%08x*%u,%08x*%u,%08x*%u,%08x*%u", f3.hn, f3.hpc[0], f3.hcnt[0], f3.hpc[1], f3.hcnt[1], f3.hpc[2], f3.hcnt[2], f3.hpc[3], f3.hcnt[3], f3.hpc[4], f3.hcnt[4], f3.hpc[5], f3.hcnt[5]);
		else if (f3.m2sel >= 30 && f3.m2sel <= 44)
			n += sysfs_emit_at(buf, n, " m%s=%08x,%08x,%08x,%08x,%08x,%08x,%08x,%08x", f3.m2sel == 30 ? "N1" : f3.m2sel == 31 ? "BC" : f3.m2sel == 33 ? "B8" : f3.m2sel == 34 ? "S1" : f3.m2sel == 35 ? "SB" : f3.m2sel == 36 ? "S2" : f3.m2sel == 37 ? "C1" : f3.m2sel == 38 ? "XA" : f3.m2sel == 39 ? "XB" : f3.m2sel == 40 ? "XC" : f3.m2sel == 41 ? "CL" : f3.m2sel == 42 ? "CT" : f3.m2sel == 43 ? "J0" : f3.m2sel == 44 ? "J1" : f3.m2sel == 45 ? "J2" : f3.m2sel == 46 ? "JZ" : f3.m2sel == 47 ? "FA" : f3.m2sel == 48 ? "FB" : "N2", f3.m2[0], f3.m2[1], f3.m2[2], f3.m2[3], f3.m2[4], f3.m2[5], f3.m2[6], f3.m2[7]);
		else if (f3.m2sel == 28 || f3.m2sel == 29)
			n += sysfs_emit_at(buf, n, " mM%c=%08x,%08x,%08x,%08x,%08x,%08x,%08x,%08x", f3.m2sel == 28 ? 'A' : 'B', f3.m2[0], f3.m2[1], f3.m2[2], f3.m2[3], f3.m2[4], f3.m2[5], f3.m2[6], f3.m2[7]);
		else if (f3.m2sel == 27)
			n += sysfs_emit_at(buf, n, " mDC=%08x,%08x,%08x,%08x,%u,%08x,%08x,%08x", f3.m2[0], f3.m2[1], f3.m2[2], f3.m2[3], f3.m2[4], f3.m2[5], f3.m2[6], f3.m2[7]);
		else if (f3.m2sel == 26)
			n += sysfs_emit_at(buf, n, " mSL=%08x,%08x,%08x,%08x,%u,%08x,%08x,%u", f3.m2[0], f3.m2[1], f3.m2[2], f3.m2[3], f3.m2[4], f3.m2[5], f3.m2[6], f3.m2[7]);
		else if (f3.m2sel == 25)
			n += sysfs_emit_at(buf, n, " mS1=%08x,%08x,%08x,%08x,%08x,%08x,%08x", f3.m2[0], f3.m2[1], f3.m2[2], f3.m2[3], f3.m2[4], f3.m2[5], f3.m2[6]);
		else if (f3.m2sel == 23)
			n += sysfs_emit_at(buf, n, " mT1=%08x,%08x,%08x,%08x", f3.m2[0], f3.m2[1], f3.m2[2], f3.m2[3]);
		else if (f3.m2sel == 24)
			n += sysfs_emit_at(buf, n, " mKK=%08x,%08x,%08x,%08x", f3.m2[0], f3.m2[1], f3.m2[2], f3.m2[3]);
		else if (f3.m2sel == 22)
			n += sysfs_emit_at(buf, n, " mHL=%08x,%08x,%08x,%08x,%08x", f3.m2[0], f3.m2[1], f3.m2[2], f3.m2[3], f3.m2[4]);
		else if (f3.m2sel == 20 || f3.m2sel == 21)
			n += sysfs_emit_at(buf, n, " m%s=%08x,%08x,%08x,%08x,%08x,%08x,%08x,%08x", f3.m2sel == 20 ? "TB" : "US", f3.m2[0], f3.m2[1], f3.m2[2], f3.m2[3], f3.m2[4], f3.m2[5], f3.m2[6], f3.m2[7]);
		else if (f3.m2sel >= 73 && f3.m2sel <= 95)
			n += sysfs_emit_at(buf, n, " m%s=%08x,%08x,%08x,%08x,%08x,%08x,%08x,%08x", f3.m2sel == 73 ? "PD" : f3.m2sel == 74 ? "RD" : f3.m2sel == 75 ? "AX" : f3.m2sel == 76 ? "RG" : f3.m2sel == 77 ? "PF" : f3.m2sel == 78 ? "CK" : f3.m2sel == 80 ? "CR" : f3.m2sel == 81 ? "MT" : f3.m2sel == 82 ? "EV" : f3.m2sel == 83 ? "MR" : f3.m2sel == 84 ? "ED" : f3.m2sel == 85 ? "RH" : f3.m2sel == 86 ? "SR" : f3.m2sel == 87 ? "RR" : f3.m2sel == 88 ? "EX" : f3.m2sel == 89 ? "WD" : f3.m2sel == 90 ? "PQ" : f3.m2sel == 91 ? "FB" : f3.m2sel == 92 ? "FI" : f3.m2sel == 93 ? "PM" : f3.m2sel == 94 ? "PR" : f3.m2sel == 95 ? "IS" : "CW", f3.m2[0], f3.m2[1], f3.m2[2], f3.m2[3], f3.m2[4], f3.m2[5], f3.m2[6], f3.m2[7]);
		else if (f3.m2sel >= 11)
			n += sysfs_emit_at(buf, n, " mK%c=%08x,%08x,%08x,%08x,%08x,%08x,%08x,%08x", 'A' + f3.m2sel - 11, f3.m2[0], f3.m2[1], f3.m2[2], f3.m2[3], f3.m2[4], f3.m2[5], f3.m2[6], f3.m2[7]);
		else if (f3.m2sel)
			n += sysfs_emit_at(buf, n, " m%c=%08x,%08x,%08x,%08x,%08x,%08x,%08x,%08x k%02x", f3.m2sel == 1 ? 'A' : f3.m2sel == 2 ? 'B' : f3.m2sel == 3 ? 'C' : f3.m2sel == 4 ? 'D' : f3.m2sel == 5 ? 'P' : f3.m2sel == 7 ? 'X' : f3.m2sel == 8 ? 'Y' : f3.m2sel == 9 ? 'Z' : 'T', f3.m2[0], f3.m2[1], f3.m2[2], f3.m2[3], f3.m2[4], f3.m2[5], f3.m2[6], f3.m2[7], f3.m2match);
		else if (hs.next)
			n += sysfs_emit_at(buf, n, " h_x=%08x h_next=%d h_f2=%d h_p5=%08x h_slc=%08x/%08x/%08x h_core=%08x", hs.x[0], hs.next, hs.f2, hs.p5, hs.s0, hs.s4, hs.s8, hs.core);
	} else if (hs.next)
		n += sysfs_emit_at(buf, n, " h_x=%08x,%08x,%08x h_ps=%08x,%08x h_next=%d h_f2=%d h_r1=%08x h_r3=%08x h_r5=%08x h_p5=%08x h_slc=%08x/%08x/%08x h_core=%08x h_obs=%08x,%08x,%08x/%08x,%08x,%08x/%08x,%08x,%08x/%08x,%08x,%08x/%08x,%08x,%08x h_pll=%08x,%08x,%08x,%08x,%08x",
				   hs.x[0], hs.x[1], hs.x[2], hs.ps_off, hs.ps_on, hs.next, hs.f2, hs.r1, hs.r3, hs.r5, hs.p5, hs.s0, hs.s4, hs.s8, hs.core,
				   hs.obs[0][0], hs.obs[0][1], hs.obs[0][2], hs.obs[1][0], hs.obs[1][1], hs.obs[1][2], hs.obs[2][0], hs.obs[2][1], hs.obs[2][2],
				   hs.obs[3][0], hs.obs[3][1], hs.obs[3][2], hs.obs[4][0], hs.obs[4][1], hs.obs[4][2],
				   hs.pll[0], hs.pll[1], hs.pll[2], hs.pll[3], hs.pll[4]);
	if (wr.w2a_done && !compact)
		n += sysfs_emit_at(buf, n, " w2a_set=0x%016llx w2a_clear=0x%016llx w2a_core=0x%08x", wr.w2a_set, wr.w2a_clear, wr.w2a_core);
	if (n > 480)
		n = 480;	/* cap: see above; the tail (newest fields) is cut, never the newline */
	n += sysfs_emit_at(buf, n, "\n");
	mutex_unlock(&lock);
	return n;
}
static DEVICE_ATTR_RO(status);

/* peek: write an allow-listed offset, read the value back. One register per write so a supervisor sees where a hang happens. */
static ssize_t peek_store(struct device *dev, struct device_attribute *attr, const char *buf, size_t count)
{
	unsigned int i;
	u32 off;
	int ret = -EINVAL;

	if (kstrtou32(buf, 0, &off))
		return -EINVAL;
	mutex_lock(&lock);
	if (state != ST_IDENTIFIED) {
		ret = -EBUSY;
		goto out;
	}
	for (i = 0; i < ARRAY_SIZE(peek_list); i++)
		if (peek_list[i].off == off) {
			peek_off = off;
			peek_val = readl(core_regs + off);
			peek_valid = true;
			ret = count;
			break;
		}
out:
	mutex_unlock(&lock);
	return ret;
}

static ssize_t peek_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	unsigned int i;
	const char *name = "?";
	ssize_t n;

	mutex_lock(&lock);
	if (!peek_valid) {
		n = sysfs_emit(buf, "no-peek\n");
	} else {
		for (i = 0; i < ARRAY_SIZE(peek_list); i++)
			if (peek_list[i].off == peek_off)
				name = peek_list[i].name;
		n = sysfs_emit(buf, "offset=0x%04x name=%s value=0x%08x\n", peek_off, name, peek_val);
	}
	mutex_unlock(&lock);
	return n;
}
static DEVICE_ATTR_RW(peek);

static int meta_wait_ready(u32 *ctrl1)
{
	unsigned int i;

	for (i = 0; i < 1000; i++) {
		*ctrl1 = readl(core_regs + MSLVCTRL1);
		if ((*ctrl1 & MSLV_READY_IDLE) == MSLV_READY_IDLE)
			return 0;
		udelay(1);
	}
	return -ETIMEDOUT;
}

/* meta: write an allow-listed META address (hex), read the value back. Slave-port read sequence, bounded waits. */
static ssize_t meta_store(struct device *dev, struct device_attribute *attr, const char *buf, size_t count)
{
	unsigned int i;
	u32 addr, c1;
	int ret = -EINVAL;

	if (kstrtou32(buf, 0, &addr))
		return -EINVAL;
	mutex_lock(&lock);
	if (state != ST_IDENTIFIED) {
		ret = -EBUSY;
		goto out;
	}
	for (i = 0; i < ARRAY_SIZE(meta_list); i++)
		if (meta_list[i].addr == addr)
			break;
	/* Also the first 64 words of the coremem code (0x80000000) and data (0x82000000) windows, read-only, word aligned. */
	if (i == ARRAY_SIZE(meta_list) &&
	    !(!(addr & 3) && ((addr - 0x80000000U) < 0x100 || (addr - 0x82000000U) < 0x100)))
		goto out;
	ret = meta_wait_ready(&c1);
	if (ret)
		goto out;
	writel(addr | 1U, core_regs + MSLVCTRL0); /* address select + RD_EN */
	mb();
	(void)readl(core_regs + MSLVCTRL0);
	ret = meta_wait_ready(&c1);
	if (ret)
		goto out;
	meta_addr = addr;
	meta_ctrl1 = c1;
	meta_val = readl(core_regs + MSLVDATAX);
	meta_valid = true;
	ret = count;
out:
	mutex_unlock(&lock);
	return ret;
}

static ssize_t meta_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	unsigned int i;
	const char *name = "?";
	ssize_t n;

	mutex_lock(&lock);
	if (!meta_valid) {
		n = sysfs_emit(buf, "no-meta-read\n");
	} else {
		for (i = 0; i < ARRAY_SIZE(meta_list); i++)
			if (meta_list[i].addr == meta_addr)
				name = meta_list[i].name;
		if (!strcmp(name, "?"))
			name = (meta_addr - 0x80000000U) < 0x100 ? "coremem_code" : "coremem_data";
		n = sysfs_emit(buf, "addr=0x%08x name=%s value=0x%08x mslvctrl1=0x%08x\n", meta_addr, name, meta_val, meta_ctrl1);
	}
	mutex_unlock(&lock);
	return n;
}
static DEVICE_ATTR_RW(meta);

static int __init j81_gpu_init(void)
{
	struct device_node *gfx;
	struct of_phandle_args domain = { .args_count = 0 };
	struct platform_device *provider;
	bool bound;
	u32 cells;
	int ret = -ENODEV, i;

	if (PAGE_SIZE != 0x1000 || !of_machine_is_compatible("apple,j81"))
		return -ENODEV;
	gfx = of_find_node_by_path(GFX_NODE);
	if (!gfx)
		return -ENODEV;
	if (!of_device_is_available(gfx) || !of_device_is_compatible(gfx, "apple,t7000-pmgr-pwrstate") ||
	    of_property_read_bool(gfx, "power-domains") ||
	    of_property_read_u32(gfx, "#power-domain-cells", &cells) || cells)
		goto out_node;
	provider = of_find_device_by_node(gfx);
	if (!provider)
		goto out_node;
	device_lock(&provider->dev);
	bound = device_is_bound(&provider->dev);
	device_unlock(&provider->dev);
	put_device(&provider->dev);
	if (!bound)
		goto out_node;

	pmgr = ioremap_np(PMGR_BASE, PMGR_SIZE);
	gpc_regs = ioremap_np(GPC_BASE, GPC_SIZE);
	core_regs = ioremap_np(CORE_BASE, CORE_SIZE);
	bridge_regs[0] = ioremap_np(bridge_base[0], BRIDGE_SIZE);
	bridge_regs[1] = ioremap_np(bridge_base[1], BRIDGE_SIZE);
	if (!pmgr || !gpc_regs || !core_regs || !bridge_regs[0] || !bridge_regs[1]) {
		ret = -ENOMEM;
		goto unmap;
	}
	fb_crumb_init();
	consumer = root_device_register("j81-gpu");
	if (IS_ERR(consumer)) {
		ret = PTR_ERR(consumer);
		goto unmap;
	}
	ret = device_create_file(consumer, &dev_attr_step);
	if (!ret)
		ret = device_create_file(consumer, &dev_attr_status);
	if (!ret)
		ret = device_create_file(consumer, &dev_attr_peek);
	if (!ret)
		ret = device_create_file(consumer, &dev_attr_meta);
	if (!ret)
		ret = device_create_bin_file(consumer, &bin_attr_f3_img);
	if (!ret)
		ret = device_create_bin_file(consumer, &bin_attr_f3_tgt);
	if (!ret)
		ret = device_create_bin_file(consumer, &bin_attr_f3_heap);
	if (!ret)
		ret = pm_runtime_set_suspended(consumer);
	if (ret)
		goto out_dev;
	domain.np = gfx;
	ret = of_genpd_add_device(&domain, consumer);
	if (ret)
		goto out_dev;
	pm_runtime_enable(consumer);
	of_node_put(gfx);
	/* No exit path: mappings and the final runtime-PM reference stay until reboot. */
	__module_get(THIS_MODULE);
	return 0;
out_dev:
	root_device_unregister(consumer);
unmap:
	for (i = 0; i < 2; i++)
		if (bridge_regs[i])
			iounmap(bridge_regs[i]);
	if (core_regs)
		iounmap(core_regs);
	if (gpc_regs)
		iounmap(gpc_regs);
	if (pmgr)
		iounmap(pmgr);
out_node:
	of_node_put(gfx);
	return ret;
}
module_init(j81_gpu_init);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("J81 GPU bring-up step 1: power, bus, identity");
