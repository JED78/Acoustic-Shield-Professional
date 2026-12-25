#version 330 core
layout(location = 0) in vec3 a_pos;
layout(location = 1) in vec3 a_color;
layout(location = 2) in vec3 a_normal;
uniform float u_yaw;
uniform float u_pitch;
uniform float u_scale;
uniform float u_aspect;
uniform float u_grid;
out vec3 v_color;
out vec3 v_normal;
out vec2 v_xz;
out float v_h;
out float v_grid;
void main() {
    v_color = a_color;
    v_xz = a_pos.xz;
    v_grid = u_grid;
    v_h = clamp((a_pos.y + 0.85) / 1.7, 0.0, 1.0);
    float cy = cos(u_yaw), sy = sin(u_yaw);
    float cp = cos(u_pitch), sp = sin(u_pitch);
    vec3 p = a_pos;
    vec3 r = vec3(p.x * cy + p.z * sy, p.y, -p.x * sy + p.z * cy);
    vec3 r2 = vec3(r.x, r.y * cp - r.z * sp, r.y * sp + r.z * cp);
    vec3 n = a_normal;
    vec3 rn = vec3(n.x * cy + n.z * sy, n.y, -n.x * sy + n.z * cy);
    v_normal = vec3(rn.x, rn.y * cp - rn.z * sp, rn.y * sp + rn.z * cp);
    vec3 v = r2;
    v.z -= 4.4; // cámara perspectiva real (antes ortográfico = plano)
    float persp = 2.1 / max(0.8, -v.z);
    gl_Position = vec4(v.x * persp * u_scale / max(u_aspect, 0.2), v.y * persp * u_scale, v.z * 0.08, 1.0);
}
