#version 330 core
layout(location = 0) in vec3 a_pos;
layout(location = 1) in vec3 a_color;
uniform float u_yaw;
uniform float u_pitch;
uniform float u_scale;
out vec3 v_color;
out float v_shade;
void main() {
    v_color = a_color;
    float cy = cos(u_yaw), sy = sin(u_yaw);
    float cp = cos(u_pitch), sp = sin(u_pitch);
    vec3 p = a_pos;
    vec3 r = vec3(p.x * cy + p.z * sy, p.y, -p.x * sy + p.z * cy);
    vec3 r2 = vec3(r.x, r.y * cp - r.z * sp, r.y * sp + r.z * cp);
    v_shade = 0.55 + 0.45 * clamp(r2.y * 1.4 + 0.35, 0.0, 1.0);
    gl_Position = vec4(r2.xy * u_scale, r2.z * 0.35, 1.0);
}
