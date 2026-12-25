#version 330 core
in vec3 v_color;
in float v_alpha;
in vec2 v_corner;
out vec4 frag_color;
void main() {
    float d = length(v_corner) * 0.5;
    if (d > 0.5) discard;
    float soft = smoothstep(0.5, 0.08, d);
    frag_color = vec4(v_color, v_alpha * soft);
}
