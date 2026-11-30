#include "kpf.h"
#include <string.h>
static unsigned count;
static uint32_t *match;
static bool found(xnu_pf_patch_t *patch, uint32_t *where) { (void)patch; count++; match=where; return true; }
static void find(xnu_pf_patchset_t *set) {
    uint64_t pattern[]={0xf0ff89e8,0xfd466d00,0xfd001be0,0x9100c3e8};
    uint64_t mask[]={0xffffffff,0xffffffff,0xffffffff,0xffffffff};
    xnu_pf_maskmatch(set,"j81_argument",pattern,mask,4,false,(void*)found);
}
static bool image_matches(struct mach_header_64 *hdr) {
    static const unsigned char uuid[16]={0xcc,0x26,0xbe,0x6a,0x29,0x2b,0x37,0x59,0x9e,0xd0,0x29,0x0b,0xcf,0x18,0xb0,0x90};
    uint8_t *p=(uint8_t *)(hdr+1), *end=p+hdr->sizeofcmds;
    for(uint32_t i=0; i<hdr->ncmds && (size_t)(end-p)>=sizeof(struct load_command); i++) {
        struct load_command *lc=(struct load_command *)p;
        if(lc->cmdsize<sizeof(*lc) || lc->cmdsize>(size_t)(end-p)) return false;
        if(lc->cmd==LC_UUID && lc->cmdsize>=sizeof(struct uuid_command))
            return memcmp(((struct uuid_command *)lc)->uuid,uuid,sizeof(uuid))==0;
        p+=lc->cmdsize;
    }
    return false;
}
static void finish(struct mach_header_64 *hdr) {
    bool valid=image_matches(hdr) && gKernelVersion.darwinMajor==21 && gKernelVersion.darwinMinor==6 &&
        gKernelVersion.xnuMajor==8020 && gKernelVersion.xnuMinor==241 && gKernelVersion.xnuPatch==42 && gKernelVersion.xnuRun==8 &&
        count==1 && match && match[0]==0xf0ff89e8 && match[1]==0xfd466d00 && match[2]==0xfd001be0 && match[3]==0x9100c3e8;
    printf("J81_K1_CHECK uuid=%u count=%u approved=%u\n", image_matches(hdr), count, valid);
#if defined(KPF_TEST) || defined(J81_MARKER_DEVICE_BUILD)
    if(valid) {
        match[0]=0xd2862968;
        match[1]=0x9e670100;
        printf("J81_K1_PATCH applied=1\n");
    } else printf("J81_K1_PATCH applied=0\n");
#endif
}
kpf_component_t j81_argument_k1={.finish=finish,.patches={{"com.apple.AGXG4G","__TEXT_EXEC","__text",XNU_PF_ACCESS_32BIT,find},{}}};
