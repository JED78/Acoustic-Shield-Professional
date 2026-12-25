#version 330 core
in vec3 v_color;
in vec3 v_normal;
in vec2 v_xz;
in float v_h;
in float v_grid;
out vec4 frag_color;
void main() {
    if (v_grid > 0.5) {
        // Suelo de la ciudad: rejilla cian que se desvanece con la distancia.
        vec2 g = abs(fract(v_xz * 3.0) - 0.5);
        float line = 1.0 - smoothstep(0.44, 0.5, min(g.x, g.y));
        float rad = length(v_xz * vec2(0.4, 0.9));
        float fade = clamp(1.25 - rad * 0.5, 0.0, 1.0);
        vec3 col = vec3(0.015, 0.04, 0.08) + vec3(0.0, 0.6, 0.85) * line * fade * 0.6;
        frag_color = vec4(col, 1.0);
        return;
    }
    vec3 n = normalize(v_normal);
    float diff = 0.32 + 0.68 * max(dot(n, normalize(vec3(-0.35, 0.85, 0.55))), 0.0);
    float top = step(0.9, n.y) * step(0.02, v_h);
    vec3 col = v_color * diff * (0.5 + 1.05 * v_h);
    col += vec3(0.0, 0.4, 0.5) * top; // cima iluminada
    frag_color = vec4(col, 1.0);
}
