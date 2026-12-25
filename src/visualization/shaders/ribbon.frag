#version 330 core
in vec3 v_color;
in float v_alpha;
out vec4 frag_color;
void main() { frag_color = vec4(v_color * 1.3, v_alpha); }
