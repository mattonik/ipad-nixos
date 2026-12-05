
/* An A8 form: the A9's one-instruction length rule is not established for it */
static unsigned finish_g4p(uint8_t *out, const uint8_t *raw, unsigned n)
{
   memcpy(out, raw, n);
   g5p_usc_error = NULL;
   return n;
}

/*
 * The A8 varying iterator: 0x18, (count % 4) << 3 | 1, the destination half,
 * 0x81 (0xa1 for four components), slot << 2, then 0 (32-bit) or, for the
 * narrow (16-bit) form, 01 04 00. Apple's A8 output (a8-shadercap, iOS 12.4):
 * 18 09 04 81 10 00 (one f32 component at slot 4 into half 4), 18 11 00 81 04
 * 00 (two f32), 18 19 00 81 04 01 04 00 (three f16), 18 01 00 a1 04 01 04 00
 * (four f16), where the A9 writes 08 0b 04 08, 08 13 00 03 00 80, 0a 1b 00 02
 * and 0a 03 00 02. Only those shapes are accepted; the narrow form only at
 * slot 1, the one captured (its 0x04 may be the slot or a constant).
 */
static unsigned iterator_g4p(uint8_t *out, unsigned dst_half, unsigned slot, unsigned count, bool narrow,
                             bool saturate, unsigned flags)
{
   /* by name: the mode a refused shader needs */
   CHECK(!saturate, "A8 saturating iterator not captured");
   CHECK(!(flags & G5P_ITER_LINEAR), "A8 no-perspective iterator not captured");
   CHECK(!(flags & G5P_ITER_CENTROID), "A8 centroid iterator not captured");
   CHECK(!(flags & G5P_ITER_DRC1), "A8 iterator on the second dependent-read counter not captured");
   CHECK(narrow ? (count == 3 || count == 4) : (count == 1 || count == 2),
         "A8 iterator: only 1-2 f32 or 3-4 f16 components are captured");
   CHECK(!narrow || slot == 1, "A8 narrow iterator captured at slot 1 only");
   CHECK(dst_half < 256 && slot < 64, "A8 iterator destination/slot range");
