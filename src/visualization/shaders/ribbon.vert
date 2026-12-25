#version 330 core
layout(location = 0) in vec3 a_pos;
layout(location = 1) in vec3 a_color;
layout(location = 2) in float a_alpha;
uniform float u_yaw;
uniform float u_pitch;
uniform float u_scale;
uniform float u_aspect;
out vec3 v_color;
out float v_alpha;
void main() {
    v_color = a_color;
    v_alpha = a_alpha;
    float cy = cos(u_yaw), sy = sin(u_yaw);
    float cp = cos(u_pitch), sp = sin(u_pitch);
    vec3 p = a_pos;
    vec3 r = vec3(p.x * cy + p.z * sy, p.y, -p.x * sy + p.z * cy);
    vec3 r2 = vec3(r.x, r.y * cp - r.z * sp, r.y * sp + r.z * cp);
    vec3 v = r2;
    v.z -= 4.4;
    float persp = 2.1 / max(0.8, -v.z);
    gl_Position = vec4(v.x * persp * u_scale / max(u_aspect, 0.2), v.y * persp * u_scale, v.z * 0.08, 1.0);
}
