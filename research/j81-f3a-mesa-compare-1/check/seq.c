/* Emit lid4 / ldcopy4 / ldk6_4 / ldk32_4 with Orchard's encoders (g9p_isa.h, A8 mode) in the order Orchard's compute
 * compiler uses (g9p_compile.c: frame 4190-4215, buffer access 2040-2072), plus our 0900 store skip, for a diff. */
#include <stdio.h>
#include "g9p_isa.h"   /* OrchardLinux/mesa 7df85604e5 src/imagination/g9p/g9p_isa.h */
bool g5p_usc_g4p = true;
static struct g9p_code C;
static void run(const char *name, int kind) {
   C.n = 0; C.error = NULL; C.fragment = false; C.a9_stack = true;
   unsigned nb = kind ? 2 : 1, st = kind ? 6 : 4;
   g9p_prologue(&C, 4 * nb, false);
   g9p_push_init(&C, st);
   g9p_shift_imm(&C, 1, 0, 2, false);
   unsigned data = 0, out_u = 0;
   if (kind) {
      g9p_addr(&C, 2, 0, 1, 0, false);
      g9p_mem_at(&C, false, G9P_SIZE_U32, 4, 2);
      g9p_wait(&C);
      if (kind == 2) g9p_add_imm(&C, 4, 4, 0x2a);
      if (kind == 3) { g9p_mov_imm(&C, 5, 0x01008000); g9p_alu2(&C, G9P_IADD, 4, 4, 5, true); }
      data = 4; out_u = 2;
   }
   g9p_addr(&C, 2, out_u, 1, 0, false);
   G9P_EMIT(&C, 0x0900, 0x010e, 0x0000);          /* our store skip (not emitted by Mesa) */
   g9p_mem_at(&C, true, G9P_SIZE_U32, data, 2);
   g9p_pop(&C, st);
   g9p_end(&C);
   printf("%s", name);
   for (unsigned i = 0; i < C.n; i++) printf(" %04x", C.w[i]);
   printf("%s\n", C.error ? " ERROR" : "");
}
int main(void) { run("lid4", 0); run("ldcopy4", 1); run("ldk6_4", 2); run("ldk32_4", 3); return 0; }
