/* Creates one graphics pipeline from a spec (see mkspec.py) on the first Vulkan device (the pvr drm-shim A8X). Prints PIPE-OK/PIPE-FAIL;
 * Mesa's own "G5P refuses" warnings go to stderr. Offline approximation of what Zink asks for Qt Quick's shaders (glslang SPIR-V, not Zink's). */
#include <vulkan/vulkan.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static VkShaderModule mod(VkDevice d, const char *p) {
   FILE *f = fopen(p, "rb"); if (!f) { perror(p); exit(2); }
   fseek(f, 0, SEEK_END); long n = ftell(f); rewind(f); uint32_t *b = malloc(n); fread(b, 1, n, f); fclose(f);
   VkShaderModuleCreateInfo ci = {VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO, 0, 0, n, b}; VkShaderModule m;
   if (vkCreateShaderModule(d, &ci, 0, &m)) { puts("PIPE-FAIL shader module"); exit(1); } return m;
}
int main(int argc, char **argv) {
   FILE *s = fopen(argv[1], "r"); char line[512], name[128] = "?", vs[400] = "", fs[400] = "";
   VkVertexInputAttributeDescription at[16]; int na = 0; uint32_t off = 0;
   VkDescriptorSetLayoutBinding bd[16]; int nb = 0;
   while (fgets(line, sizeof line, s)) {
      char a[64], b[400]; unsigned x, y;
      if (sscanf(line, "name %127s", name) == 1) continue;
      if (sscanf(line, "vs %399s", vs) == 1) continue;
      if (sscanf(line, "fs %399s", fs) == 1) continue;
      if (sscanf(line, "attr %u %63s", &x, a) == 2) {
         VkFormat f = !strcmp(a, "R32_SFLOAT") ? VK_FORMAT_R32_SFLOAT : !strcmp(a, "R32G32_SFLOAT") ? VK_FORMAT_R32G32_SFLOAT :
                      !strcmp(a, "R32G32B32_SFLOAT") ? VK_FORMAT_R32G32B32_SFLOAT : VK_FORMAT_R32G32B32A32_SFLOAT;
         unsigned sz = !strcmp(a, "R32_SFLOAT") ? 4 : !strcmp(a, "R32G32_SFLOAT") ? 8 : !strcmp(a, "R32G32B32_SFLOAT") ? 12 : 16;
         at[na++] = (VkVertexInputAttributeDescription){x, 0, f, off}; off += sz; continue;
      }
      if (sscanf(line, "%63s %u %u", a, &x, &y) == 3 && (!strcmp(a, "ubo") || !strcmp(a, "tex")))
         bd[nb++] = (VkDescriptorSetLayoutBinding){y, !strcmp(a, "ubo") ? VK_DESCRIPTOR_TYPE_UNIFORM_BUFFER : VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER, 1, VK_SHADER_STAGE_ALL_GRAPHICS, 0};
   }
   VkApplicationInfo ai = {VK_STRUCTURE_TYPE_APPLICATION_INFO, 0, "qtsweep", 1, "none", 1, VK_API_VERSION_1_1};
   VkInstanceCreateInfo ici = {VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, 0, 0, &ai};
   VkInstance inst; if (vkCreateInstance(&ici, 0, &inst)) { puts("PIPE-FAIL instance"); return 1; }
   uint32_t n = 1; VkPhysicalDevice pd; if (vkEnumeratePhysicalDevices(inst, &n, &pd) < 0 || !n) { puts("PIPE-FAIL no device"); return 1; }
   { VkPhysicalDeviceProperties pp; vkGetPhysicalDeviceProperties(pd, &pp); fprintf(stderr, "DEVICE %s id=0x%x vendor=0x%x\n", pp.deviceName, pp.deviceID, pp.vendorID); }
   float pr = 1; VkDeviceQueueCreateInfo q = {VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO, 0, 0, 0, 1, &pr};
   VkDeviceCreateInfo dci = {VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, 0, 0, 1, &q};
   VkDevice dev; if (vkCreateDevice(pd, &dci, 0, &dev)) { puts("PIPE-FAIL device"); return 1; }
   VkDescriptorSetLayoutCreateInfo dl = {VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO, 0, 0, nb, bd}; VkDescriptorSetLayout sl;
   vkCreateDescriptorSetLayout(dev, &dl, 0, &sl);
   VkPipelineLayoutCreateInfo pl = {VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO, 0, 0, 1, &sl}; VkPipelineLayout lay;
   vkCreatePipelineLayout(dev, &pl, 0, &lay);
   VkAttachmentDescription ad = {0, VK_FORMAT_B8G8R8A8_UNORM, VK_SAMPLE_COUNT_1_BIT, VK_ATTACHMENT_LOAD_OP_CLEAR, VK_ATTACHMENT_STORE_OP_STORE,
      VK_ATTACHMENT_LOAD_OP_DONT_CARE, VK_ATTACHMENT_STORE_OP_DONT_CARE, VK_IMAGE_LAYOUT_UNDEFINED, VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL};
   VkAttachmentReference ar = {0, VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL};
   VkSubpassDescription sp = {0, VK_PIPELINE_BIND_POINT_GRAPHICS, 0, 0, 1, &ar};
   VkRenderPassCreateInfo rpi = {VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO, 0, 0, 1, &ad, 1, &sp}; VkRenderPass rp;
   if (vkCreateRenderPass(dev, &rpi, 0, &rp)) { puts("PIPE-FAIL render pass"); return 1; }
   VkPipelineShaderStageCreateInfo st[2] = {
      {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, 0, 0, VK_SHADER_STAGE_VERTEX_BIT, mod(dev, vs), "main"},
      {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, 0, 0, VK_SHADER_STAGE_FRAGMENT_BIT, mod(dev, fs), "main"}};
   VkVertexInputBindingDescription vb = {0, off, VK_VERTEX_INPUT_RATE_VERTEX};
   VkPipelineVertexInputStateCreateInfo vi = {VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO, 0, 0, off ? 1 : 0, &vb, na, at};
   VkPipelineInputAssemblyStateCreateInfo ia = {VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO, 0, 0, VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST};
   VkPipelineViewportStateCreateInfo vp = {VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO, 0, 0, 1, 0, 1, 0};
   VkPipelineRasterizationStateCreateInfo rs = {VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO, 0, 0, 0, 0, VK_POLYGON_MODE_FILL, VK_CULL_MODE_NONE, VK_FRONT_FACE_COUNTER_CLOCKWISE, 0, 0, 0, 0, 1.0f};
   VkPipelineMultisampleStateCreateInfo ms = {VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO, 0, 0, VK_SAMPLE_COUNT_1_BIT};
   VkPipelineColorBlendAttachmentState cba = {1, VK_BLEND_FACTOR_ONE, VK_BLEND_FACTOR_ONE_MINUS_SRC_ALPHA, VK_BLEND_OP_ADD,
      VK_BLEND_FACTOR_ONE, VK_BLEND_FACTOR_ONE_MINUS_SRC_ALPHA, VK_BLEND_OP_ADD, 0xf};
   VkPipelineColorBlendStateCreateInfo cb = {VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO, 0, 0, 0, 0, 1, &cba};
   VkDynamicState dyn[2] = {VK_DYNAMIC_STATE_VIEWPORT, VK_DYNAMIC_STATE_SCISSOR};
   VkPipelineDynamicStateCreateInfo ds = {VK_STRUCTURE_TYPE_PIPELINE_DYNAMIC_STATE_CREATE_INFO, 0, 0, 2, dyn};
   VkGraphicsPipelineCreateInfo gp = {VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO, 0, 0, 2, st, &vi, &ia, 0, &vp, &rs, &ms, 0, &cb, &ds, lay, rp, 0};
   VkPipeline pipe; VkResult r = vkCreateGraphicsPipelines(dev, 0, 1, &gp, 0, &pipe);
   printf("%s %s result=%d\n", r ? "PIPE-FAIL" : "PIPE-OK", name, r); return r ? 1 : 0;
}
