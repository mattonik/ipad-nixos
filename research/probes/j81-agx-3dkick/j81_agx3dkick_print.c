/*
 * J81 19H394 AGXG4G 3D doorbell snapshot (stage 1b, printing cave): KPF component, modelled on j81_page5writer_capture.c.
 *
 * One patch: the word `mov w9, #0x11` (0x52800229) at unslid 0xfffffff006690ff8 becomes `b cave`. The cave
 * (j81_agx3dkick_print.S) reads six RGX registers, printing a marker before each read and all values at the end
 * through the kernel's IOLog (unslid 0xfffffff0076d66d4, prologue checked), then executes the doorbell store itself
 * (first, see the .S) and branches back to the instruction after the original store: the doorbell is rung exactly once.
 *
 * Refuses (prints applied=0, leaves the kernel unpatched) unless: the XNU UUID is 19H394's, Darwin 21.6 / XNU
 * 8020.241.42~8, the 6-word signature occurs exactly once in com.apple.AGXG4G __TEXT_EXEC,__text, the matched words
 * are still unchanged at finish time, and the branch is in range. Device code only with -DJ81_AGX3DKICK_DEVICE_BUILD
 * (or the KPF_TEST harness), as for the earlier probes.
 */
#include "kpf.h"
#include <string.h>

extern uint32_t j81_agx3dkick_start[], j81_agx3dkick_entry[], j81_agx3dkick_end[], j81_print_iolog_b[], j81_print_ret_b[];

#define IOLOG_VA 0xfffffff0076d66d4ULL
/* sub sp, sp, #0x170; stp x28, x27, [sp, #0x140]; stp x20, x19, [sp, #0x150]; stp x29, x30, [sp, #0x160] */
static const uint32_t iolog_prologue[4] = { 0xd105c3ff, 0xa9146ffc, 0xa9154ff4, 0xa9167bfd };

/* cbz w0, +0x2c; ldr x8, [x19, #0x1a8]; ldr x8, [x8, #0xd10]; mov w9, #0x11; str w9, [x8, #0xb00]; ldp x29, x30, [sp, #0x50] */
static const uint32_t expected[6] = { 0x34000160, 0xf940d668, 0xf9468908, 0x52800229, 0xb90b0109, 0xa9457bfd };
#define SITE_WORD 3	/* the `mov w9, #0x11` */

static uint32_t *site, *cave;
static unsigned count;
static struct mach_header_64 *kernel;
static bool armed;

static bool f_site(xnu_pf_patch_t *p, uint32_t *x)
{
	(void)p;
	count++;
	site = x;
	return true;
}

static void site_p(xnu_pf_patchset_t *s)
{
	uint64_t v[6], m[6];

	for (unsigned k = 0; k < 6; k++) {
		v[k] = expected[k];
		m[k] = 0xffffffff;
	}
	xnu_pf_maskmatch(s, "j81_agx3dkick_doorbell", v, m, 6, false, (void *)f_site);
}

static void init(struct mach_header_64 *h, xnu_pf_range_t *s)
{
	(void)s;
	kernel = h;
}

static bool uuid_ok(struct mach_header_64 *h)
{
	static const unsigned char u[] = { 0xcc, 0x26, 0xbe, 0x6a, 0x29, 0x2b, 0x37, 0x59,
					   0x9e, 0xd0, 0x29, 0x0b, 0xcf, 0x18, 0xb0, 0x90 };
	uint8_t *p = (uint8_t *)(h + 1), *end = p + h->sizeofcmds;

	for (uint32_t i = 0; i < h->ncmds && (size_t)(end - p) >= sizeof(struct load_command); i++) {
		struct load_command *c = (struct load_command *)p;

		if (c->cmdsize < sizeof(*c) || c->cmdsize > (size_t)(end - p))
			return false;
		if (c->cmd == LC_UUID && c->cmdsize >= sizeof(struct uuid_command))
			return !memcmp(((struct uuid_command *)c)->uuid, u, sizeof(u));
		p += c->cmdsize;
	}
	return false;
}

static bool target_ok(struct mach_header_64 *h)
{
	if (!uuid_ok(h) || gKernelVersion.darwinMajor != 21 || gKernelVersion.darwinMinor != 6 ||
	    gKernelVersion.xnuMajor != 8020 || gKernelVersion.xnuMinor != 241 || gKernelVersion.xnuPatch != 42 ||
	    gKernelVersion.xnuRun != 8)
		return false;
	return count == 1 && site && !memcmp(site, expected, sizeof(expected));
}

static bool branch(uint64_t from, uint64_t to, uint32_t *out)
{
	int64_t off = (int64_t)(to - from);

	if ((off & 3) || off < -0x8000000LL || off > 0x7fffffcLL)
		return false;
	*out = 0x14000000U | ((uint32_t)(off >> 2) & 0x03ffffffU);	/* b, no link: the cave never returns */
	return true;
}

static bool make_branch(uint32_t *b)
{
	return branch(xnu_ptr_to_va(site + SITE_WORD),
		      xnu_ptr_to_va(cave + (j81_agx3dkick_entry - j81_agx3dkick_start)), b);
}

static uint32_t size(void)
{
	return (uint32_t)(j81_agx3dkick_end - j81_agx3dkick_start);
}

static uint32_t emit(uint32_t *area)
{
	uint32_t b;

	cave = area;
	if (!target_ok(kernel) || !make_branch(&b)) {
		printf("J81_PRINT_EMIT prepared=0 matches=%u\n", count);
		return 0;
	}
	memcpy(area, j81_agx3dkick_start, (size_t)size() * 4);	/* position independent except the two branches fixed here */
	{
		uint64_t iolog_va = IOLOG_VA + xnu_slide_value(kernel);	/* live kernel VAs are slid; xnu_va_to_ptr wants the slid VA */
		uint32_t *iolog = xnu_va_to_ptr(iolog_va);
		uint32_t bi, br;
		uint32_t ii = (uint32_t)(j81_print_iolog_b - j81_agx3dkick_start), ri = (uint32_t)(j81_print_ret_b - j81_agx3dkick_start);

		if (!iolog || memcmp(iolog, iolog_prologue, sizeof(iolog_prologue)) ||
		    !branch(xnu_ptr_to_va(area + ii), iolog_va, &bi) ||
		    !branch(xnu_ptr_to_va(area + ri), xnu_ptr_to_va(site + SITE_WORD + 2), &br)) {
			printf("J81_PRINT_EMIT prepared=0 iolog=0\n");
			return 0;
		}
		area[ii] = bi;
		area[ri] = br;
		printf("J81_PRINT_FIXUP cave=%llx ii=%u ri=%u bi=%08x br=%08x\n", (unsigned long long)xnu_ptr_to_va(area), ii, ri, bi, br);
	}
	armed = true;
	printf("J81_PRINT_EMIT prepared=1 words=%u\n", size());
	return size();
}

static void finish(struct mach_header_64 *h)
{
	uint32_t b;
	bool ok = armed && target_ok(h) && make_branch(&b);

#if defined(KPF_TEST) || defined(J81_AGX3DKICK_DEVICE_BUILD)
	if (ok) {
		site[SITE_WORD] = b;
		printf("J81_PRINT_PATCH applied=1\n");
	} else
		printf("J81_PRINT_PATCH applied=0\n");
#else
	(void)ok;
	(void)b;
#endif
}

kpf_component_t j81_agx3dkick_print = {
	.init = init,
	.finish = finish,
	.shc_size = size,
	.shc_emit = emit,
	.patches = {
		{ "com.apple.AGXG4G", "__TEXT_EXEC", "__text", XNU_PF_ACCESS_32BIT, site_p },
		{},
	},
};
