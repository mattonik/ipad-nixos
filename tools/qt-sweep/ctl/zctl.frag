#version 440
layout(location = 0) noperspective in vec2 vuv;
layout(binding = 1) uniform sampler2D tex;
layout(location = 0) out vec4 fragColor;
void main() { fragColor = texelFetch(tex, ivec2(vuv), 2) + textureOffset(tex, vuv, ivec2(1, -1)) + textureGrad(tex, vuv, dFdx(vuv), dFdy(vuv)); }
