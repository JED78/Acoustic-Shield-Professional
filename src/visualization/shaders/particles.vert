#version 330 core
layout(location = 0) in vec3 a_pos;
layout(location = 1) in vec3 a_color;
layout(location = 2) in float a_size;
layout(location = 3) in vec2 a_corner;
uniform float u_yaw;
uniform float u_pitch;
uniform float u_scale;
uniform float u_aspect;
uniform float u_point_size;
uniform vec2 u_viewport;
out vec3 v_color;
out float v_alpha;
out vec2 v_corner;
void main() {
    v_color = a_color;
    v_corner = a_corner;
    float cy = cos(u_yaw), sy = sin(u_yaw);
    float cp = cos(u_pitch), sp = sin(u_pitch);
    vec3 p = a_pos;
    vec3 r = vec3(p.x * cy + p.z * sy, p.y, -p.x * sy + p.z * cy);
    vec3 r2 = vec3(r.x, r.y * cp - r.z * sp, r.y * sp + r.z * cp);
    vec3 v = r2;
    v.z -= 4.4;
    float persp = 2.1 / max(0.8, -v.z);
    vec4 clip = vec4(v.x * persp * u_scale / max(u_aspect, 0.2), v.y * persp * u_scale, v.z * 0.08, 1.0);
    float depth = clamp(0.65 + 0.35 * (1.0 - r2.z), 0.3, 1.4);
    float sz = clamp(u_point_size * a_size * depth, 1.0, 96.0);
    vec2 off = a_corner * sz / max(u_viewport, vec2(1.0)) * 2.0;
    gl_Position = vec4(clip.xy + off, clip.z, 1.0);
    v_alpha = clamp(0.3 + 0.7 * a_size, 0.0, 1.0);
}
