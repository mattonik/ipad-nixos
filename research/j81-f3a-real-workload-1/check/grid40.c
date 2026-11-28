/* Request 40: the new encoders from Orchard's C (g9p_isa.h, A8 mode) for a diff against the library. */
#include <stdio.h>
#include "g9p_isa.h"   /* OrchardLinux/mesa 7df85604e5 src/imagination/g9p/g9p_isa.h */
bool g5p_usc_g4p = true;
static struct g9p_code C;
static void start(void) { C.n = 0; C.error = NULL; C.fragment = false; C.a9_stack = true; }
static void show(const char *n) { printf("%s", n); for (unsigned i = 0; i < C.n; i++) printf(" %04x", C.w[i]); printf("%s\n", C.error ? " ERROR" : ""); }
int main(void) {
   start(); g9p_alu2(&C, G9P_IMUL, 4, 4, 5, false); show("imul445");
   start(); g9p_alu2(&C, G9P_IMUL, 8, 4, 4, false); show("imul844");
   start(); g9p_alu2(&C, G9P_IMUL, 7, 7, 12, false); show("imul7712");
   start(); g9p_alu2(&C, G9P_ISHR, 4, 4, 5, false); show("ishr445");
   start(); g9p_shift_imm(&C, 4, 4, 12, true); show("lsr4412");
   start(); g9p_shift_imm(&C, 9, 9, 31, true); show("lsr9931");
   start(); g9p_shift_imm(&C, 6, 1, 4, true); show("lsr614");
   start(); g9p_cmp_reg(&C, G9P_SLT, 4, 5, false); show("cmpslt45");
   start(); g9p_cmp_reg(&C, G9P_ULT, 4, 5, false); show("cmpult45");
   start(); g9p_sel(&C, G9P_SLT, 2, 4, 5, 6); show("selslt2456");
   start(); g9p_movf(&C, 2, 1); show("movf21");
   start(); g9p_add_imm(&C, 2, 1, 0); show("mov21");
   start(); g9p_cmp_imm(&C, G9P_EQ, 8, 0); show("cmpeq80");
   return 0;
}
