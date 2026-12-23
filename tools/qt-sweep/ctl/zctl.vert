#version 440
layout(location = 0) in vec4 pos;
layout(location = 1) in vec2 uv;
layout(location = 0) noperspective out vec2 vuv;
void main() { vuv = uv; gl_Position = pos; }
