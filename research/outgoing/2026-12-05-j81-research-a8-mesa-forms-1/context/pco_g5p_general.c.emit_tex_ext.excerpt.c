                           c->vs ? vhdr(c, 0x21, rr, -1, -1) : 1), what);
}

/* textypes: Apple's general sample/read (probes.metal, textypes.md §3).
 * Operand blocks are scratch registers laid out as Apple's programs lay
 * them out:
 *  - coordinates x, y [, z] as f32 (read: u32); a 2D array's layer is a u16
 *    half after y (sample: f32 + 0.5 truncated by `89 .. 09 ..`, Apple's
 *    uint(); read: the integer's low half), the texel offset in the half
 *    after it;
 *  - level/bias as f16 in the low half of a dword (fmul by 1.0 into a
 *    result half, Apple's `89 .. 48 02`); a read's level as an integer;
 *  - gradients f32 as [dPdx.x, dPdy.x, dPdx.y, dPdy.y];
 *  - extras: the compare reference f32, then the packed offset half.
 * One result for a compare, four otherwise; integer formats return their
 * integers in the same registers (the instruction is format-blind). */
/* Apple's cube gradient conversion has a coupled register interface, not
 * independently relocatable derivative operands. Every native uniform and
 * mixed-texture control uses r0..5 derivatives, r6..8 direction; conversion
 * produces coordinates r0..2 and gradients r3..8. Reserve this exact tuple
 * for the shader, and keep all SSA values outside it. */
static void emit_fragment_cube_gradient(struct gctx *c, nir_tex_instr *t)
{
   uint8_t raw[G5P_USC_MAX];
   struct tex_bind *b = tex_for(c, t);
   nir_def *dx = nir_get_tex_src(t, nir_tex_src_ddx);
   nir_def *dy = nir_get_tex_src(t, nir_tex_src_ddy);
   nir_def *coord = nir_get_tex_src(t, nir_tex_src_coord);
   for (unsigned k = 0; k < 3; k++) {
      move_into(c, 2*k, dx, k, "cube dPdx");
      move_into(c, 2*k + 1, dy, k, "cube dPdy");
      move_into(c, 6 + k, coord, k, "cube direction");
   }
   put(c, raw, g5p_usc_cube_gradient_tuple(raw), "cube gradient conversion r0..8");
   unsigned dst = alloc_run(c, 4, "cube gradient result");
   struct g5p_tex_ext x = {
      .dst_half = 2 * dst, .image_qword = b->image / 2,
      .sampler_qword = g5p_usc_g4p ? b->sampler : b->sampler / 2, .coord_dword = 0,
      .dim = G5P_TEX_CUBE, .mask = 15, .lod = G5P_TEX_LOD_GRAD,
      .lod_dword = 3,
   };
   put(c, raw, g5p_usc_sample_ext(raw, &x), "cube gradient sample");
   put(c, raw, g5p_usc_wait(raw, 0), "wait");
   for (unsigned k = 0; k < 4; k++) {
      struct val *v = V(c, &t->def, k);
      v->state = VAL_REG; v->reg = dst + k; v->held = true;
   }
   c->p->evidence |= PCO_G5P_EV_TEX_TYPES;
}

static void emit_tex_ext(struct gctx *c, nir_tex_instr *t)
{
   if (!c->vs && t->op == nir_texop_txd && t->sampler_dim == GLSL_SAMPLER_DIM_CUBE) {
      emit_fragment_cube_gradient(c, t);
      return;
   }
   /* the A8 draws fragment textures only as its own sample (sample_g4p()): name what this one is */
   if (g5p_usc_g4p && !c->vs) {
      const int li = nir_tex_instr_src_index(t, nir_tex_src_lod);
      refuse(c, "A8 fragment %s not in a captured form: op %d, dim %d%s%s%s, %s result%s%s%s%s%s%s",
             t->op == nir_texop_txf ? "texel read" : "texture sample", (int)t->op, (int)t->sampler_dim,
             t->is_array ? " array" : "", t->is_shadow ? " shadow" : "",
             (t->backend_flags & PVR_G5P_TBO_NIR_FOLDED) ? " (texel buffer)" : "",
             nir_alu_type_get_base_type(t->dest_type) == nir_type_float ? "float" :
             nir_alu_type_get_base_type(t->dest_type) == nir_type_int ? "int" : "uint",
             li < 0 ? "" : nir_src_is_const(t->src[li].src) ? ", constant level" : ", variable level",
             nir_tex_instr_src_index(t, nir_tex_src_offset) >= 0 ? ", offset" : "",
             nir_tex_instr_src_index(t, nir_tex_src_bias) >= 0 ? ", bias" : "",
             nir_tex_instr_src_index(t, nir_tex_src_ddx) >= 0 ? ", gradient" : "",
             nir_tex_instr_src_index(t, nir_tex_src_ms_index) >= 0 ? ", sample index" : "",
             t->def.num_components != 4 ? ", not four components" : "");
