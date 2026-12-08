"""OR IVOIRE - procedural scene build + baked 280-frame scroll animation.

    blender -b --factory-startup -P scripts/build_scene.py

Everything is generated here: geometry, PBR shaders, lights, camera and the
baked animation (keyframes on every frame), then saved to or_ivoire.blend.

Storyboard (frames):
  S1 L'origine        1-56   pod emerges from darkness, slow spin
  S2 Le tresor       57-112  pod splits in two shells, beans explode outward
  S3 La transformation 113-168 beans spiral, roast, melt into a chocolate ribbon
  S4 L'excellence   169-224  ribbon lays down and turns into bar segments
  S5 La signature   225-280  bar turns, black & gold sleeve folds around it
"""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector, noise

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX = os.path.join(ROOT, "textures")
FONTS = os.path.join(ROOT, "fonts")
NF = 280

# ----------------------------------------------------------------------------- utils


def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def sstep(e0, e1, x):
    t = clamp((x - e0) / (e1 - e0))
    return t * t * (3 - 2 * t)


def ease(t):
    t = clamp(t)
    return 4 * t * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def remap(f, f0, f1):
    return clamp((f - f0) / (f1 - f0))


def lerp(a, b, t):
    return a + (b - a) * t


def vlerp(a, b, t):
    return a.lerp(b, t)


def srgb(h, a=1.0):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (*lin, a)


def catmull(p0, p1, p2, p3, t):
    t2, t3 = t * t, t * t * t
    return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)


def path_eval(keys, f):
    """keys: list of (frame, Vector). Catmull-Rom through keys."""
    fs = [k[0] for k in keys]
    if f <= fs[0]:
        return keys[0][1].copy()
    if f >= fs[-1]:
        return keys[-1][1].copy()
    i = max(j for j in range(len(fs) - 1) if fs[j] <= f)
    t = (f - fs[i]) / (fs[i + 1] - fs[i])
    t = t * t * (3 - 2 * t) * 0.35 + t * 0.65  # soften key boundaries
    p1, p2 = keys[i][1], keys[i + 1][1]
    p0 = keys[i - 1][1] if i > 0 else p1 - (p2 - p1)
    p3 = keys[i + 2][1] if i + 2 < len(keys) else p2 + (p2 - p1)
    return catmull(p0, p1, p2, p3, t)


def scalar_eval(keys, f):
    return path_eval([(k, Vector((v, 0, 0))) for k, v in keys], f).x


def rot(axis, deg):
    return Matrix.Rotation(math.radians(deg), 4, axis)


# ----------------------------------------------------------------------------- scene reset

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "OR_IVOIRE"
scene.frame_start, scene.frame_end = 1, NF
scene.render.fps = 30
col_main = scene.collection


def link(obj, coll=None):
    (coll or col_main).objects.link(obj)
    return obj


def new_coll(name):
    c = bpy.data.collections.new(name)
    col_main.children.link(c)
    return c


C_POD = new_coll("01_Pod")
C_BEANS = new_coll("02_Beans")
C_CHOC = new_coll("03_Chocolate")
C_PACK = new_coll("04_Packaging")
C_RIG = new_coll("00_Camera_Lights")

# ----------------------------------------------------------------------------- material helpers


def new_mat(name):
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (900, 0)
    return m, nt, out


def N(nt, typ, loc=(0, 0), **kw):
    n = nt.nodes.new(typ)
    n.location = loc
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def L(nt, a, b):
    nt.links.new(a, b)


def ramp(nt, stops, loc=(0, 0)):
    n = N(nt, "ShaderNodeValToRGB", loc)
    els = n.color_ramp.elements
    while len(els) < len(stops):
        els.new(0.5)
    for el, (pos, col) in zip(els, stops):
        el.position = pos
        el.color = srgb(col) if isinstance(col, str) else col
    return n


def mixc(nt, a, b, fac, blend="MIX", loc=(0, 0)):
    m = N(nt, "ShaderNodeMix", loc, data_type="RGBA", blend_type=blend)
    ins = {i.identifier: i for i in m.inputs}
    for sock, val in ((ins["Factor_Float"], fac), (ins["A_Color"], a), (ins["B_Color"], b)):
        if isinstance(val, (float, int)):
            sock.default_value = val
        elif isinstance(val, tuple):
            sock.default_value = val
        else:
            L(nt, val, sock)
    return {o.identifier: o for o in m.outputs}["Result_Color"]


def math_node(nt, op, a, b=None, loc=(0, 0), clamp_=False):
    m = N(nt, "ShaderNodeMath", loc, operation=op, use_clamp=clamp_)
    for sock, val in zip(m.inputs, (a, b)):
        if val is None:
            continue
        if isinstance(val, (float, int)):
            sock.default_value = val
        else:
            L(nt, val, sock)
    return m.outputs[0]


def maprange(nt, val, a, b, c=0.0, d=1.0, loc=(0, 0), interp="SMOOTHSTEP"):
    m = N(nt, "ShaderNodeMapRange", loc, interpolation_type=interp)
    L(nt, val, m.inputs["Value"])
    m.inputs["From Min"].default_value = a
    m.inputs["From Max"].default_value = b
    m.inputs["To Min"].default_value = c
    m.inputs["To Max"].default_value = d
    return m.outputs["Result"]


def tex_noise(nt, vec, scale, detail=4.0, rough=0.5, loc=(0, 0), dist=0.0):
    n = N(nt, "ShaderNodeTexNoise", loc)
    if vec is not None:
        L(nt, vec, n.inputs["Vector"])
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    n.inputs["Distortion"].default_value = dist
    return n


def obj_coords(nt, loc=(-1400, 0)):
    return N(nt, "ShaderNodeTexCoord", loc).outputs["Object"]


def mapping(nt, vec, scale=(1, 1, 1), loc=(0, 0)):
    m = N(nt, "ShaderNodeMapping", loc)
    L(nt, vec, m.inputs["Vector"])
    m.inputs["Scale"].default_value = scale
    return m.outputs["Vector"]


def bump(nt, height, strength, distance=0.02, normal=None, loc=(0, 0)):
    b = N(nt, "ShaderNodeBump", loc)
    L(nt, height, b.inputs["Height"])
    b.inputs["Strength"].default_value = strength
    b.inputs["Distance"].default_value = distance
    if normal is not None:
        L(nt, normal, b.inputs["Normal"])
    return b.outputs["Normal"]


def principled(nt, loc=(500, 0), **vals):
    p = N(nt, "ShaderNodeBsdfPrincipled", loc)
    for k, v in vals.items():
        name = k.replace("_", " ")
        sock = p.inputs[name]
        if hasattr(v, "is_linked") or hasattr(v, "node"):
            L(nt, v, sock)
        else:
            sock.default_value = v
    return p


def attr(nt, name, kind="GEOMETRY", loc=(-1400, 300)):
    a = N(nt, "ShaderNodeAttribute", loc, attribute_type=kind, attribute_name=name)
    return a


# ----------------------------------------------------------------------------- MATERIALS


def mat_pod_skin():
    m, nt, out = new_mat("Pod_Skin")
    a = attr(nt, "pdata")
    sep = N(nt, "ShaderNodeSeparateColor", (-1200, 300))
    L(nt, a.outputs["Color"], sep.inputs[0])
    lob, u = sep.outputs[0], sep.outputs[1]
    oc = obj_coords(nt)
    nl = tex_noise(nt, oc, 2.4, 5, 0.55, (-1100, -100))
    patch = tex_noise(nt, oc, 1.3, 3, 0.5, (-1100, -300))
    nfine = tex_noise(nt, oc, 22, 10, 0.6, (-1100, -500))
    vor = N(nt, "ShaderNodeTexVoronoi", (-1100, -700), feature="F1")
    L(nt, oc, vor.inputs["Vector"])
    vor.inputs["Scale"].default_value = 26
    spk = tex_noise(nt, oc, 55, 2, 0.5, (-1100, -900))

    t = math_node(nt, "MULTIPLY", lob, 0.75, (-900, 300))
    t2 = math_node(nt, "ADD", t, math_node(nt, "MULTIPLY", nl.outputs["Fac"], 0.35), (-800, 300))
    base = ramp(nt, [(0.28, "#6A2406"), (0.5, "#BC5E14"), (0.72, "#E29C22"), (0.95, "#F4C63C")], (-650, 300))
    L(nt, math_node(nt, "SUBTRACT", t2, 0.12), base.inputs[0])
    pm = maprange(nt, patch.outputs["Fac"], 0.55, 0.72, 0, 0.55, (-650, 0))
    c1 = mixc(nt, base.outputs[0], srgb("#8A7428"), pm, loc=(-450, 200))
    sm = maprange(nt, spk.outputs["Fac"], 0.66, 0.70, 0, 0.75, (-650, -200))
    c2 = mixc(nt, c1, srgb("#3A1F0D"), sm, loc=(-300, 200))
    # stem + tip browning driven by u
    stem = maprange(nt, u, 0.885, 0.905, 0, 1, (-650, -400))
    tip = maprange(nt, u, 0.0, 0.06, 0.6, 0, (-650, -600))
    c3 = mixc(nt, c2, srgb("#5B3A1C"), tip, loc=(-150, 200))
    c4 = mixc(nt, c3, srgb("#3E2613"), stem, loc=(0, 200))
    rough = math_node(nt, "ADD", maprange(nt, lob, 0, 1, 0.62, 0.36, (-300, -100)),
                      math_node(nt, "MULTIPLY", stem, 0.35), (-100, -100))
    wart = math_node(nt, "SUBTRACT", 1.0, vor.outputs["Distance"], (-800, -700))
    h = math_node(nt, "ADD", math_node(nt, "MULTIPLY", wart, 0.55), math_node(nt, "MULTIPLY", nfine.outputs["Fac"], 0.6))
    bn = bump(nt, h, 0.55, 0.014, loc=(100, -300))
    p = principled(nt, Base_Color=c4, Roughness=rough, Normal=bn, Coat_Weight=0.18, Coat_Roughness=0.32,
                   Specular_IOR_Level=0.55)
    L(nt, p.outputs[0], out.inputs[0])
    return m


def mat_pod_cut():
    m, nt, out = new_mat("Pod_CutFace")
    a = attr(nt, "pdata")
    sep = N(nt, "ShaderNodeSeparateColor", (-1200, 300))
    L(nt, a.outputs["Color"], sep.inputs[0])
    u, cut = sep.outputs[1], sep.outputs[2]
    oc = obj_coords(nt)
    fib = tex_noise(nt, mapping(nt, oc, (26, 26, 2.2)), 3.0, 8, 0.65, (-1000, -200))
    blot = tex_noise(nt, oc, 6, 4, 0.5, (-1000, -400))
    r = ramp(nt, [(0.0, "#B9651A"), (0.06, "#DE9E3A"), (0.16, "#EAC67E"), (0.45, "#F1DFB9"), (1.0, "#F6EEDC")], (-700, 300))
    cmix = math_node(nt, "ADD", cut, math_node(nt, "MULTIPLY", fib.outputs["Fac"], 0.08))
    L(nt, cmix, r.inputs[0])
    col = mixc(nt, r.outputs[0], srgb("#D8C49A"), maprange(nt, blot.outputs["Fac"], 0.45, 0.7, 0, 0.35), loc=(-450, 300))
    stem = maprange(nt, u, 0.885, 0.905, 0, 1, (-650, -600))
    col = mixc(nt, col, srgb("#6E4A28"), stem, loc=(-250, 300))
    bn = bump(nt, fib.outputs["Fac"], 0.25, 0.01, loc=(100, -300))
    p = principled(nt, Base_Color=col, Roughness=0.46, Normal=bn, Subsurface_Weight=0.22,
                   Subsurface_Radius=(1.0, 0.7, 0.45), Subsurface_Scale=0.012, Coat_Weight=0.12, Coat_Roughness=0.2)
    L(nt, p.outputs[0], out.inputs[0])
    return m


def mat_pod_inner():
    m, nt, out = new_mat("Pod_Cavity")
    oc = obj_coords(nt)
    fib = tex_noise(nt, mapping(nt, oc, (30, 30, 3)), 2.5, 8, 0.6, (-1000, -100))
    lump = tex_noise(nt, oc, 9, 6, 0.55, (-1000, -400))
    col = mixc(nt, srgb("#E6D2A6"), srgb("#CFAF72"), maprange(nt, lump.outputs["Fac"], 0.4, 0.7, 0, 0.7), loc=(-500, 200))
    pk = N(nt, "ShaderNodeTexVoronoi", (-1000, -700), feature="SMOOTH_F1")
    L(nt, mapping(nt, oc, (1.0, 1.0, 0.75)), pk.inputs["Vector"])
    pk.inputs["Scale"].default_value = 5.5
    h = math_node(nt, "ADD", fib.outputs["Fac"], math_node(nt, "MULTIPLY", lump.outputs["Fac"], 1.2))
    h = math_node(nt, "ADD", h, math_node(nt, "MULTIPLY", pk.outputs["Distance"], 4.0))
    bn = bump(nt, h, 0.45, 0.02, loc=(100, -300))
    p = principled(nt, Base_Color=col, Roughness=0.32, Normal=bn, Subsurface_Weight=0.2,
                   Subsurface_Radius=(1.0, 0.8, 0.6), Subsurface_Scale=0.01, Coat_Weight=0.35, Coat_Roughness=0.12)
    L(nt, p.outputs[0], out.inputs[0])
    return m


def mat_bean():
    """Fresh pulp-coated -> fermented/dried -> roasted, driven by object prop 'roast'."""
    m, nt, out = new_mat("Cocoa_Bean")
    ro = attr(nt, "roast", "OBJECT", (-1400, 500)).outputs["Fac"]
    oc = obj_coords(nt)
    # fresh pulp
    pn = tex_noise(nt, oc, 14, 6, 0.6, (-1000, 600))
    fresh_col = mixc(nt, srgb("#E8DCC6"), srgb("#D2BE98"), maprange(nt, pn.outputs["Fac"], 0.4, 0.75, 0, 0.7), loc=(-700, 600))
    fresh_bn = bump(nt, tex_noise(nt, oc, 7, 3, 0.5, (-1000, 400)).outputs["Fac"], 0.25, 0.01, loc=(-500, 400))
    fresh = principled(nt, (-200, 600), Base_Color=fresh_col, Roughness=0.16, Normal=fresh_bn, Coat_Weight=0.8,
                       Coat_Roughness=0.04, Subsurface_Weight=0.3, Subsurface_Radius=(1.0, 0.85, 0.7),
                       Subsurface_Scale=0.02)
    # fermented / dried
    dn = tex_noise(nt, oc, 18, 8, 0.6, (-1000, 100))
    dried_col = mixc(nt, srgb("#7C4630"), srgb("#5A2F22"), dn.outputs["Fac"], loc=(-700, 100))
    dried = principled(nt, (-200, 150), Base_Color=dried_col, Roughness=0.55,
                       Normal=bump(nt, dn.outputs["Fac"], 0.4, 0.01, loc=(-500, -50)))
    # roasted, cracked shell
    vor = N(nt, "ShaderNodeTexVoronoi", (-1100, -300), feature="DISTANCE_TO_EDGE")
    L(nt, mapping(nt, oc, (1.0, 1.6, 1.6)), vor.inputs["Vector"])
    vor.inputs["Scale"].default_value = 26
    vor.inputs["Randomness"].default_value = 1.0
    crack = maprange(nt, vor.outputs["Distance"], 0.0, 0.03, 0.75, 0, (-850, -300), "LINEAR")
    rn = tex_noise(nt, oc, 30, 10, 0.65, (-1100, -550))
    flake = maprange(nt, tex_noise(nt, oc, 9, 3, 0.5, (-1100, -750)).outputs["Fac"], 0.55, 0.68, 0, 1)
    rc = mixc(nt, srgb("#3E2415"), srgb("#2A160B"), rn.outputs["Fac"], loc=(-700, -300))
    rc = mixc(nt, rc, srgb("#6B4429"), math_node(nt, "MULTIPLY", flake, 0.55), loc=(-550, -300))
    rc = mixc(nt, rc, srgb("#120804"), crack, loc=(-400, -300))
    rh = math_node(nt, "SUBTRACT", math_node(nt, "MULTIPLY", rn.outputs["Fac"], 0.4), math_node(nt, "MULTIPLY", crack, 0.6))
    roasted = principled(nt, (-200, -300), Base_Color=rc,
                         Roughness=maprange(nt, flake, 0, 1, 0.34, 0.6), Coat_Weight=0.35, Coat_Roughness=0.18,
                         Normal=bump(nt, rh, 0.6, 0.01, loc=(-400, -600)))
    f1 = maprange(nt, ro, 0.0, 0.5, 0, 1, (0, 400))
    f2 = maprange(nt, ro, 0.5, 1.0, 0, 1, (0, -100))
    m1 = N(nt, "ShaderNodeMixShader", (300, 300))
    L(nt, f1, m1.inputs[0])
    L(nt, fresh.outputs[0], m1.inputs[1])
    L(nt, dried.outputs[0], m1.inputs[2])
    m2 = N(nt, "ShaderNodeMixShader", (550, 100))
    L(nt, f2, m2.inputs[0])
    L(nt, m1.outputs[0], m2.inputs[1])
    L(nt, roasted.outputs[0], m2.inputs[2])
    L(nt, m2.outputs[0], out.inputs[0])
    return m


def mat_chocolate():
    """Dark chocolate. Object props: 'cr' roughness, 'coat' gloss coat, 'micro' satin micro-bump."""
    m, nt, out = new_mat("Dark_Chocolate_72")
    cr = attr(nt, "cr", "OBJECT", (-1400, 400)).outputs["Fac"]
    coat = attr(nt, "coat", "OBJECT", (-1400, 200)).outputs["Fac"]
    micro = attr(nt, "micro", "OBJECT", (-1400, 0)).outputs["Fac"]
    oc = obj_coords(nt)
    n1 = tex_noise(nt, oc, 3, 4, 0.5, (-1000, 300))
    col = mixc(nt, srgb("#241008"), srgb("#1A0A04"), n1.outputs["Fac"], loc=(-600, 300))
    mn = tex_noise(nt, oc, 140, 6, 0.6, (-1000, -100))
    rough = math_node(nt, "ADD", cr, math_node(nt, "MULTIPLY", math_node(nt, "SUBTRACT", mn.outputs["Fac"], 0.5), 0.08))
    bn = bump(nt, mn.outputs["Fac"], 0.06, 0.004, loc=(-300, -200))
    bstr = bn.node.inputs["Strength"]
    L(nt, math_node(nt, "MULTIPLY", micro, 0.08), bstr)
    p = principled(nt, Base_Color=col, Roughness=rough, Normal=bn, Coat_Weight=coat, Coat_Roughness=0.05,
                   Subsurface_Weight=0.1, Subsurface_Radius=(1.0, 0.45, 0.2), Subsurface_Scale=0.015,
                   Specular_IOR_Level=0.55)
    L(nt, p.outputs[0], out.inputs[0])
    return m


def mat_pack(name, mask_file):
    m, nt, out = new_mat(name)
    uv = N(nt, "ShaderNodeTexCoord", (-1400, 0)).outputs["UV"]
    im = N(nt, "ShaderNodeTexImage", (-1100, 200))
    im.image = bpy.data.images.load(os.path.join(TEX, mask_file))
    im.image.colorspace_settings.name = "Non-Color"
    im.interpolation = "Cubic"
    L(nt, uv, im.inputs[0])
    imb = N(nt, "ShaderNodeTexImage", (-1100, -100))
    imb.image = bpy.data.images.load(os.path.join(TEX, mask_file.replace(".png", "_bump.png")))
    imb.image.colorspace_settings.name = "Non-Color"
    L(nt, uv, imb.inputs[0])
    oc = obj_coords(nt, (-1400, -400))
    gn = tex_noise(nt, mapping(nt, oc, (60, 4, 60)), 4, 6, 0.6, (-1100, -400))
    paper = tex_noise(nt, oc, 90, 8, 0.7, (-1100, -650))
    hb = math_node(nt, "ADD", imb.outputs["Color"], math_node(nt, "MULTIPLY", paper.outputs["Fac"], 0.08))
    bn = bump(nt, hb, 0.45, 0.004, loc=(-500, -300))
    black = principled(nt, (100, 300), Base_Color=srgb("#0A0706"), Roughness=0.5, Sheen_Weight=0.1,
                       Sheen_Roughness=0.4, Normal=bn, Specular_IOR_Level=0.3)
    gold = principled(nt, (100, -200), Base_Color=srgb("#D7AE62"), Metallic=1.0,
                      Roughness=maprange(nt, gn.outputs["Fac"], 0.3, 0.7, 0.16, 0.3), Normal=bn,
                      Anisotropic=0.3)
    mx = N(nt, "ShaderNodeMixShader", (600, 0))
    L(nt, maprange(nt, im.outputs["Color"], 0.35, 0.65, 0, 1, interp="LINEAR"), mx.inputs[0])
    L(nt, black.outputs[0], mx.inputs[1])
    L(nt, gold.outputs[0], mx.inputs[2])
    L(nt, fade_mix(nt, mx.outputs[0]), out.inputs[0])
    return m


def fade_mix(nt, shader):
    """Object prop 'fade' (0 = invisible, 1 = solid) for assembling packaging panels."""
    fd = attr(nt, "fade", "OBJECT", (300, -500)).outputs["Fac"]
    tr = N(nt, "ShaderNodeBsdfTransparent", (500, -400))
    mf = N(nt, "ShaderNodeMixShader", (750, -100))
    L(nt, fd, mf.inputs[0])
    L(nt, tr.outputs[0], mf.inputs[1])
    L(nt, shader, mf.inputs[2])
    return mf.outputs[0]


def mat_pack_inner():
    m, nt, out = new_mat("Pack_Inner_Black")
    p = principled(nt, Base_Color=srgb("#100D0B"), Roughness=0.7)
    L(nt, fade_mix(nt, p.outputs[0]), out.inputs[0])
    return m


M_SKIN, M_CUT, M_CAV = mat_pod_skin(), mat_pod_cut(), mat_pod_inner()
M_BEAN, M_CHOC = mat_bean(), mat_chocolate()
M_TOP = mat_pack("Pack_Top_Foil", "pack_top_mask.png")
M_SIDE = mat_pack("Pack_Side_Foil", "pack_side_mask.png")
M_END = mat_pack("Pack_End_Foil", "pack_end_mask.png")
M_PIN = mat_pack_inner()

# ----------------------------------------------------------------------------- POD GEOMETRY
POD_L, POD_R, RS, STEM_LEN = 2.5, 0.6, 0.075, 0.24
A_EXP, B_EXP = 0.95, 0.45
_PM = (A_EXP / (A_EXP + B_EXP)) ** A_EXP * (B_EXP / (A_EXP + B_EXP)) ** B_EXP
U_MAX = 1 + STEM_LEN / POD_L


def body_base(u):
    u = clamp(u, 0, 1)
    return POD_R * (u ** A_EXP) * ((1 - u) ** B_EXP) / _PM


def r_outer_base(u):
    if u >= 1:
        t = (u - 1) / (U_MAX - 1)
        return RS * (1.15 - 0.25 * t)
    b = body_base(u)
    return math.sqrt(b * b + (RS * 1.15 * sstep(0.72, 1.0, u)) ** 2)


def r_inner(u):
    return max(0.8 * body_base(u) - 0.01 * sstep(0.85, 1, u), 0.004)


def centre(u):
    z = -POD_L / 2 + u * POD_L
    y = -0.2 * max(0.0, 1 - u) ** 3
    return Vector((0.0, y, z))


def lobe(v, u):
    vv = v - 0.45 * u
    s = abs(math.sin(5 * vv))
    lob = s ** 0.5
    depth = 0.09 * (0.62 + 0.38 * math.cos(5 * vv))
    w = sstep(0.0, 0.1, u) * (1 - sstep(0.86, 0.99, u))
    return lob, depth * w


def outer_pt(u, v):
    lob, dep = lobe(v, u)
    r = r_outer_base(u) * (1 - dep * (1 - lob))
    c = centre(u)
    d = Vector((math.cos(v), math.sin(v), 0))
    p = c + d * r
    if u < 1:
        q = p * 3.2
        disp = (0.011 * noise.noise(q) + 0.009 * lob * noise.noise(p * 9.0)
                + 0.0045 * noise.noise(p * 21.0) + 0.006 * lob * max(0.0, noise.noise(p * 15.0 + Vector((4, 4, 4)))))
        disp *= sstep(0.0, 0.08, u)
        p += d * disp
    return p, lob


def inner_pt(u, v):
    c = centre(u)
    d = Vector((math.cos(v), math.sin(v), 0))
    r = r_inner(u)
    p = c + d * r
    p += d * (0.008 * noise.noise(p * 5.0 + Vector((7, 3, 1))))
    return p


def build_pod_half(name, side):
    """side=+1 -> x>=0 half (v in [-pi/2, pi/2]); side=-1 -> other half."""
    v0, v1 = (-math.pi / 2, math.pi / 2) if side > 0 else (math.pi / 2, 3 * math.pi / 2)
    NV_O, NV_I, NCUT = 110, 64, 7
    us = []
    nu = 230
    for i in range(nu + 1):
        t = i / nu
        us.append(0.0025 + (1 - 0.0025) * (0.5 - 0.5 * math.cos(math.pi * t)) * 0.5 + (1 - 0.0025) * t * 0.5)
    for i in range(1, 9):
        us.append(1 + (U_MAX - 1) * i / 8)

    bm = bmesh.new()
    lay = bm.verts.layers.float_color.new("pdata")
    rows, types = [], None
    for u in us:
        loop, tlist = [], []
        outs = []
        for j in range(NV_O + 1):
            v = v0 + (v1 - v0) * j / NV_O
            p, lob = outer_pt(u, v)
            outs.append((p, lob))
        ins = [inner_pt(u, v1 + (v0 - v1) * j / NV_I) for j in range(NV_I + 1)]
        for p, lob in outs:
            loop.append((p, (lob, u / U_MAX, 0.0)))
            tlist.append("O")
        o_end, i_start = outs[-1][0], ins[0]
        for k in range(1, NCUT):
            f = k / NCUT
            loop.append((o_end.lerp(i_start, f), (0.5, u / U_MAX, f)))
            tlist.append("C")
        for p in ins:
            loop.append((p, (0.5, u / U_MAX, 1.0)))
            tlist.append("I")
        i_end, o_start = ins[-1], outs[0][0]
        for k in range(1, NCUT):
            f = k / NCUT
            loop.append((i_end.lerp(o_start, f), (0.5, u / U_MAX, 1 - f)))
            tlist.append("C")
        vs = []
        for p, dat in loop:
            bv = bm.verts.new(p)
            bv[lay] = (dat[0], dat[1], dat[2], 1.0)
            vs.append(bv)
        rows.append(vs)
        types = tlist
    n = len(types)
    for r in range(len(rows) - 1):
        a, b = rows[r], rows[r + 1]
        for j in range(n):
            k = (j + 1) % n
            f = bm.faces.new((a[j], a[k], b[k], b[j]))
            tj, tk = types[j], types[k]
            f.material_index = 0 if (tj == "O" and tk == "O") else 2 if (tj == "I" and tk == "I") else 1
    bm.faces.new(rows[0]).material_index = 0
    bm.faces.new(list(reversed(rows[-1]))).material_index = 0
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0004)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(42))
    for mt in (M_SKIN, M_CUT, M_CAV):
        me.materials.append(mt)
    ob = bpy.data.objects.new(name, me)
    ob.rotation_mode = "QUATERNION"
    return link(ob, C_POD)


POD_R_HALF = build_pod_half("Pod_Half_R", +1)
POD_L_HALF = build_pod_half("Pod_Half_L", -1)

# ----------------------------------------------------------------------------- BEANS


def build_bean_mesh(name, seed):
    rnd = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=56, v_segments=36, radius=1.0)
    off = Vector((rnd.uniform(0, 50), rnd.uniform(0, 50), rnd.uniform(0, 50)))
    a, b, c = 0.155 * rnd.uniform(0.93, 1.07), 0.1 * rnd.uniform(0.92, 1.06), 0.062 * rnd.uniform(0.9, 1.1)
    for v in bm.verts:
        x, y, z = v.co
        taper = 1 - 0.2 * max(0.0, -x) ** 1.6
        p = Vector((x * a, y * b * taper, z * c * taper))
        p.z += 0.018 * (x * x) - 0.006  # gentle kidney curve
        nrm = Vector((x / a, y / b, z / c)).normalized()
        wr = noise.noise(Vector((x * 2.2, y * 7.0, z * 7.0)) + off)
        p += nrm * (0.0045 * wr + 0.0018 * noise.noise(Vector((x, y, z)) * 14 + off))
        # raphe groove along the narrow edge
        p -= nrm * 0.004 * math.exp(-((y - 1.0) ** 2) / 0.02) * (1 - x * x)
        v.co = p
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.shade_smooth()
    me.materials.append(M_BEAN)
    return me


BEAN_MESHES = [build_bean_mesh(f"Bean_Mesh_{k}", 11 + k) for k in range(4)]

# cluster layout inside the pod: 5 columns x 7 rows
BEANS = []
CLUSTER = []  # pod-local matrices
rnd = random.Random(7)
ROWS, COLS = 7, 5
for r in range(ROWS):
    u = 0.33 + r * (0.58 / (ROWS - 1))
    z = -POD_L / 2 + u * POD_L
    rho = max(0.14, min(0.24, r_inner(u) - 0.075))
    for c in range(COLS):
        ang = (c + 0.5 * (r % 2)) * 2 * math.pi / COLS + rnd.uniform(-0.08, 0.08)
        ce = centre(u)
        pos = Vector((ce.x + rho * math.cos(ang), ce.y + rho * math.sin(ang), z))
        radial = Vector((math.cos(ang), math.sin(ang), 0))
        tangent = Vector((-math.sin(ang), math.cos(ang), 0))
        tilt = rnd.uniform(-0.25, 0.25)
        xa = (tangent * math.cos(tilt) + Vector((0, 0, 1)) * math.sin(tilt)).normalized()
        za = radial
        ya = za.cross(xa).normalized()
        za = xa.cross(ya)
        R = Matrix((xa, ya, za)).transposed().to_4x4()
        CLUSTER.append(Matrix.Translation(pos) @ R)
NB = len(CLUSTER)
for i in range(NB):
    ob = bpy.data.objects.new(f"Bean_{i:02d}", BEAN_MESHES[i % 4])
    ob.rotation_mode = "QUATERNION"
    ob["roast"] = 0.0
    sub = ob.modifiers.new("Subdiv", "SUBSURF")
    sub.levels, sub.render_levels = 0, 1
    BEANS.append(link(ob, C_BEANS))

# ----------------------------------------------------------------------------- CHOCOLATE BAR
PITCH, BASE_H, TOP_H, TOP_HS = 0.5, 0.075, 0.165, 0.205
BAR_COLS, BAR_ROWS = 6, 3


def frustum(bm, cx, cy, hx, hy, thx, thy):
    """Segment block: straight base slab, then drafted top. centre cx,cy."""
    def ring(z, ax, ay):
        return [bm.verts.new((cx + sx * ax, cy + sy * ay, z)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    r0, r1, r2 = ring(0.0, hx, hy), ring(BASE_H, hx, hy), ring(TOP_H, thx, thy)
    bm.faces.new(list(reversed(r0)))
    for a, b in ((r0, r1), (r1, r2)):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(r2)


def lozenge(bm, cx, cy, z, size, h):
    """Raised Ivorian lozenge with a smaller inner lozenge stepped above it."""
    for sz, z0, hh in ((size, z - 0.004, h), (size * 0.42, z + h - 0.002, h * 0.8)):
        pts = [(cx + sz, cy), (cx, cy + sz * 0.62), (cx - sz, cy), (cx, cy - sz * 0.62)]
        bot = [bm.verts.new((x, y, z0)) for x, y in pts]
        top = [bm.verts.new((x, y, z0 + hh + 0.004)) for x, y in pts]
        bm.faces.new(list(reversed(bot)))
        bm.faces.new(top)
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((bot[i], bot[j], top[j], top[i]))


def bar_piece(name, w_cells):
    bm = bmesh.new()
    hx = PITCH * w_cells / 2
    frustum(bm, 0, 0, hx, PITCH / 2, hx - (PITCH / 2 - TOP_HS), TOP_HS)
    if w_cells == 1:
        lozenge(bm, 0, 0, TOP_H, 0.085, 0.008)
    else:  # plaque border frame
        for (x0, x1, y0, y1) in ((-0.43, 0.43, -0.175, -0.165), (-0.43, 0.43, 0.165, 0.175),
                                 (-0.43, -0.42, -0.175, 0.175), (0.42, 0.43, -0.175, 0.175)):
            b = bmesh.ops.create_cube(bm, size=1.0)["verts"]
            for v in b:
                v.co.x = (x0 + x1) / 2 + v.co.x * (x1 - x0)
                v.co.y = (y0 + y1) / 2 + v.co.y * (y1 - y0)
                v.co.z = TOP_H + 0.002 + v.co.z * 0.012
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M_CHOC)
    ob = bpy.data.objects.new(name, me)
    bv = ob.modifiers.new("Bevel", "BEVEL")
    bv.width, bv.segments, bv.limit_method, bv.angle_limit = 0.011, 3, "ANGLE", math.radians(25)
    bv.harden_normals = True
    bv.use_clamp_overlap = True
    me.shade_smooth()
    ob.rotation_mode = "QUATERNION"
    ob["cr"], ob["coat"], ob["micro"] = 0.3, 0.12, 1.0
    return link(ob, C_CHOC)


BAR_ROOT = link(bpy.data.objects.new("Bar_Root", None), C_CHOC)
BAR_ROOT.rotation_mode = "QUATERNION"
BAR_ROOT.empty_display_size = 0.5

PIECES = []  # (obj, local slot matrix, serpentine param placeholder)
for r in range(BAR_ROWS):
    c = 0
    while c < BAR_COLS:
        if r == 1 and c == 2:
            ob = bar_piece("Bar_Plaque", 2)
            cx = -PITCH * BAR_COLS / 2 + PITCH * (c + 1)
            c += 2
        else:
            ob = bar_piece(f"Bar_Seg_{r}{c}", 1)
            cx = -PITCH * BAR_COLS / 2 + PITCH * (c + 0.5)
            c += 1
        cy = -PITCH * BAR_ROWS / 2 + PITCH * (r + 0.5)
        ob.parent = BAR_ROOT
        PIECES.append([ob, Matrix.Translation((cx, cy, 0)), r, cx])

# embossed brand text on plaque
fcu = bpy.data.curves.new("Emboss_Text", "FONT")
fcu.body = "OR IVOIRE"
fcu.font = bpy.data.fonts.load(os.path.join(FONTS, "Cinzel-Medium.ttf"))
fcu.size = 0.15
fcu.space_character = 1.05
fcu.align_x, fcu.align_y = "CENTER", "CENTER"
fcu.extrude = 0.009
fcu.bevel_depth = 0.0016
fcu.bevel_resolution = 2
tob = bpy.data.objects.new("Emboss_Text_tmp", fcu)
link(tob)
bpy.context.view_layer.update()
deps = bpy.context.evaluated_depsgraph_get()
tme = bpy.data.meshes.new_from_object(tob.evaluated_get(deps))
tme.name = "Emboss_Text_Mesh"
bpy.data.objects.remove(tob)
for v in tme.vertices:
    v.co.z += TOP_H + 0.008
tme.materials.clear()
tme.materials.append(M_CHOC)
tme.shade_smooth()
plaque = [p for p in PIECES if p[0].name == "Bar_Plaque"][0][0]
emb = link(bpy.data.objects.new("Bar_Emboss_OR_IVOIRE", tme), C_CHOC)
emb.parent = plaque
emb["cr"], emb["coat"], emb["micro"] = 0.22, 0.3, 1.0

# ----------------------------------------------------------------------------- RIBBON
NR = 140
prof = bpy.data.curves.new("Ribbon_Profile", "CURVE")
sp = prof.splines.new("POLY")
NPF = 28
sp.points.add(NPF - 1)
for i in range(NPF):
    t = i / NPF * 2 * math.pi
    c_, s_ = math.cos(t), math.sin(t)
    x = 0.135 * math.copysign(abs(c_) ** 0.7, c_)
    y = 0.042 * math.copysign(abs(s_) ** 0.85, s_) * (1 - 0.25 * c_ * c_)
    sp.points[i].co = (x, y, 0, 1)
sp.use_cyclic_u = True
prof_ob = link(bpy.data.objects.new("Ribbon_Profile", prof), C_CHOC)
prof_ob.hide_render = True
prof_ob.hide_viewport = True

rcu = bpy.data.curves.new("Chocolate_Ribbon", "CURVE")
rcu.dimensions = "3D"
rcu.bevel_mode = "OBJECT"
rcu.bevel_object = prof_ob
rcu.use_fill_caps = True
rcu.bevel_factor_mapping_start = "SPLINE"
rcu.bevel_factor_mapping_end = "SPLINE"
rcu.twist_mode = "MINIMUM"
rcu.twist_smooth = 4
rcu.resolution_u = 5
rsp = rcu.splines.new("NURBS")
rsp.points.add(NR - 1)
rsp.order_u = 4
rsp.use_endpoint_u = True
rcu.materials.append(M_CHOC)
RIBBON = link(bpy.data.objects.new("Chocolate_Ribbon", rcu), C_CHOC)
RIBBON["cr"], RIBBON["coat"], RIBBON["micro"] = 0.1, 0.6, 0.0

# ----------------------------------------------------------------------------- PACKAGING
SL_X0, SL_X1 = 0.56, 1.64
SL_L = SL_X1 - SL_X0
SL_CX = (SL_X0 + SL_X1) / 2
PT = 0.016  # board thickness
IN_W = PITCH * BAR_ROWS + 0.05  # inner width
Z_BOT, Z_TOP = -0.014, TOP_H + 0.03
WH = IN_W / 2 + PT / 2
SIDE_H = (Z_TOP + PT / 2) - (Z_BOT - PT / 2)


def panel(name, w, h, mat, origin_shift=(0, 0), flip_u=False, flip_v=False):
    """Plane spanning w (local x) by h (local y), solidified. origin_shift moves geometry."""
    me = bpy.data.meshes.new(name)
    ox, oy = origin_shift
    verts = [(-w / 2 + ox, -h / 2 + oy, 0), (w / 2 + ox, -h / 2 + oy, 0), (w / 2 + ox, h / 2 + oy, 0), (-w / 2 + ox, h / 2 + oy, 0)]
    me.from_pydata(verts, [], [(0, 1, 2, 3)])
    uvl = me.uv_layers.new(name="UVMap")
    uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]
    for li, loop in enumerate(me.loops):
        u_, v_ = uvs[loop.vertex_index]
        uvl.data[li].uv = (1 - u_ if flip_u else u_, 1 - v_ if flip_v else v_)
    me.materials.append(mat)
    me.materials.append(M_PIN)
    ob = bpy.data.objects.new(name, me)
    so = ob.modifiers.new("Board", "SOLIDIFY")
    so.thickness = PT
    so.offset = 0.0
    so.material_offset = 1
    so.material_offset_rim = 1
    bvl = ob.modifiers.new("Edge", "BEVEL")
    bvl.width, bvl.segments = 0.003, 2
    ob.rotation_mode = "QUATERNION"
    return link(ob, C_PACK)


PK_B = panel("Pack_Bottom", SL_L, IN_W + 2 * PT, M_PIN)
PK_F = panel("Pack_Front", SL_L, SIDE_H, M_SIDE, origin_shift=(0, SIDE_H / 2))  # hinge at local y=0
PK_K = panel("Pack_Back", SL_L, SIDE_H, M_PIN, origin_shift=(0, SIDE_H / 2))
PK_T = panel("Pack_Top", SL_L, IN_W + 2 * PT, M_TOP, origin_shift=(0, -(IN_W + 2 * PT) / 2))
PK_E = panel("Pack_End", IN_W + 2 * PT, SIDE_H, M_END, origin_shift=(0, SIDE_H / 2))
for o in (PK_B,):
    o.parent = BAR_ROOT
PK_F.parent = PK_B
PK_K.parent = PK_B
PK_E.parent = PK_B
PK_T.parent = PK_K

# Rest (closed) local matrices.  Panel planes are built in their local XY.
# Bottom: lies in bar XY plane.
M_B_CLOSED = Matrix.Translation((SL_CX, 0, Z_BOT - PT / 2))
# Front wall: hinge at bottom-front edge, plane rotated to XZ, rising +z.
M_F_HINGE = Matrix.Translation((0, -WH, 0)) @ rot("X", 90)
M_K_HINGE = Matrix.Translation((0, WH, 0)) @ rot("X", 90)
# Top: hinge at the top of back wall (back wall local y = SIDE_H)
M_T_HINGE = Matrix.Translation((0, SIDE_H, 0)) @ rot("X", -90)
M_E_HINGE = Matrix.Translation((SL_L / 2, 0, 0)) @ rot("Z", 90) @ rot("X", 90)

# ----------------------------------------------------------------------------- WORLD, LIGHTS, CAMERA
world = bpy.data.worlds.new("Studio")
scene.world = world
try:
    world.use_nodes = True
except Exception:
    pass
wnt = world.node_tree
wnt.nodes.clear()
wout = wnt.nodes.new("ShaderNodeOutputWorld")
env = wnt.nodes.new("ShaderNodeTexEnvironment")
env.image = bpy.data.images.load(os.path.join(TEX, "studio_small_09.hdr"))
wmap = wnt.nodes.new("ShaderNodeMapping")
wtc = wnt.nodes.new("ShaderNodeTexCoord")
wnt.links.new(wtc.outputs["Generated"], wmap.inputs["Vector"])
wmap.inputs["Rotation"].default_value = (0, 0, math.radians(110))
wnt.links.new(wmap.outputs["Vector"], env.inputs["Vector"])
wbg = wnt.nodes.new("ShaderNodeBackground")
wnt.links.new(env.outputs["Color"], wbg.inputs["Color"])
wbg.inputs["Strength"].default_value = 0.08
# keep the HDRI for reflections, but make the camera see pure black
lp = wnt.nodes.new("ShaderNodeLightPath")
wmix = wnt.nodes.new("ShaderNodeMixShader")
wblack = wnt.nodes.new("ShaderNodeBackground")
wblack.inputs["Color"].default_value = (0, 0, 0, 1)
wnt.links.new(lp.outputs["Is Camera Ray"], wmix.inputs[0])
wnt.links.new(wbg.outputs[0], wmix.inputs[1])
wnt.links.new(wblack.outputs[0], wmix.inputs[2])
wnt.links.new(wmix.outputs[0], wout.inputs[0])
WORLD_STRENGTH = wbg.inputs["Strength"]


def area_light(name, loc, target, size, color, power, shape="RECTANGLE", size_y=None):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = shape
    ld.size = size
    if size_y:
        ld.size_y = size_y
    ld.color = color
    ld.energy = power
    ob = link(bpy.data.objects.new(name, ld), C_RIG)
    ob.location = loc
    d = (Vector(target) - Vector(loc)).normalized()
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return ob


WARM = (1.0, 0.78, 0.55)
GOLD = (1.0, 0.68, 0.33)
L_KEY = area_light("Key_Softbox", (-4.2, -5.2, 4.6), (0, 0, 0), 2.6, WARM, 420, size_y=3.4)
L_RIM_R = area_light("Rim_Gold_R", (4.6, 3.2, 2.0), (0, 0, 0.1), 0.9, GOLD, 650, size_y=4.0)
L_RIM_L = area_light("Rim_Warm_L", (-4.8, 3.0, 1.2), (0, 0, 0.1), 0.9, (1.0, 0.85, 0.7), 380, size_y=4.0)
L_FILL = area_light("Fill_Low", (1.5, -6.5, -2.5), (0, 0, 0), 4.0, (1.0, 0.9, 0.8), 45)
L_TOP = area_light("Top_Spot", (0.3, 2.6, 6.2), (0, 0, 0), 1.2, (1.0, 0.75, 0.45), 420, shape="DISK")
L_TOP.data.spread = math.radians(40)
LIGHT_BASE = {o: o.data.energy for o in (L_KEY, L_RIM_R, L_RIM_L, L_FILL, L_TOP)}

# Light-background edition: an invisible studio backdrop that only records the
# soft shadows of the objects (composited over ivory in post).
bm_ = bmesh.new()
bmesh.ops.create_grid(bm_, x_segments=1, y_segments=1, size=30)
cat_me = bpy.data.meshes.new("Backdrop_ShadowCatcher")
bm_.to_mesh(cat_me)
bm_.free()
CATCHER = link(bpy.data.objects.new("Backdrop_ShadowCatcher", cat_me), C_RIG)
CATCHER.is_shadow_catcher = True
CATCHER.visible_shadow = False
CATCHER.visible_glossy = False
CATCHER.visible_transmission = False
CATCHER.visible_diffuse = False
CATCHER.rotation_mode = "QUATERNION"
CATCHER_DIST = 2.4

cam_d = bpy.data.cameras.new("Camera")
cam_d.lens = 50
cam_d.sensor_width = 36
cam_d.clip_start = 0.1
cam_d.clip_end = 100
CAM = link(bpy.data.objects.new("Camera", cam_d), C_RIG)
CAM.rotation_mode = "QUATERNION"
scene.camera = CAM

# ----------------------------------------------------------------------------- ANIMATION LOGIC
LEAN = 16.0  # pod lean in screen plane (deg)

CAM_POS = [(1, Vector((0.0, -9.2, 0.2))), (56, Vector((0.45, -8.4, 0.4))), (100, Vector((0.0, -11.0, 0.35))),
           (140, Vector((-0.3, -9.0, 1.5))), (192, Vector((0.0, -7.6, 3.1))), (236, Vector((-1.2, -8.4, 2.8))),
           (280, Vector((-3.0, -9.7, 2.5)))]
CAM_TGT = [(1, Vector((0, 0, 0.05))), (56, Vector((0, 0, 0.0))), (100, Vector((0, 0, -0.2))),
           (140, Vector((0, 0, 0.0))), (192, Vector((0, 0, -0.42))), (236, Vector((-0.3, 0.05, -0.25))),
           (280, Vector((-0.78, 0.22, -0.12)))]


def cam_matrix(f):
    p, t = path_eval(CAM_POS, f), path_eval(CAM_TGT, f)
    q = (t - p).normalized().to_track_quat("-Z", "Y")
    return Matrix.Translation(p) @ q.to_matrix().to_4x4()


def pod_matrix(f):
    spin = lerp(-110, 0, ease_out(remap(f, 1, 64)))
    rise = lerp(-0.3, 0.0, ease_out(remap(f, 1, 50)))
    bob = 0.03 * math.sin(f * 0.08)
    return Matrix.Translation((0, 0, rise + bob)) @ rot("Y", LEAN) @ rot("Z", spin)


def halves(f):
    sep = 1.32 * ease(remap(f, 60, 96))
    opn = 36 * ease(remap(f, 62, 98))
    exit_ = ease(remap(f, 102, 136))
    M = pod_matrix(f)
    res = []
    for ob, s in ((POD_R_HALF, 1), (POD_L_HALF, -1)):
        ml = (Matrix.Translation((s * (sep + 3.2 * exit_), 1.6 * exit_, 0.0))
              @ rot("Z", s * (opn + 35 * exit_)) @ rot("Y", s * 10 * exit_))
        res.append((ob, M @ ml))
    return res


def bar_matrix(f):
    rx = lerp(52, 44, ease(remap(f, 169, 224)))
    rz = lerp(-6, -2, ease(remap(f, 169, 224)))
    # S5: turn to a 3/4 hero angle
    t5 = ease(remap(f, 226, 278))
    rz += lerp(0, -24, t5)
    rx += lerp(0, -10, t5)
    loc = Vector((0, 0, -0.1)) + Vector((0.15, 0.0, 0.05)) * t5
    loc.z += 0.025 * math.sin(f * 0.07) * remap(f, 200, 230)
    return Matrix.Translation(loc) @ rot("X", rx) @ rot("Z", rz)


# helix used by beans + ribbon in S3
HELIX_TURNS, HELIX_R, HELIX_H = 1.85, 0.98, 2.35


def helix_spin(f):
    return 0.016 * (f - 113) + 0.6 * ease(remap(f, 113, 170))


def helix_pt(s, f, rad_scale=1.0):
    a = 2 * math.pi * HELIX_TURNS * s + helix_spin(f) + 0.9
    r = HELIX_R * rad_scale * (1 + 0.06 * math.sin(7 * math.pi * s - f * 0.12))
    z = HELIX_H / 2 - HELIX_H * s + 0.05 * math.sin(5 * math.pi * s + f * 0.1)
    return Vector((r * math.cos(a), r * math.sin(a) * 0.82, z))


def serp_points():
    """Boustrophedon path over the bar cells (bar-local), resampled by arc length."""
    ctrl = [Vector((-2.15, -0.5, 0.0))]
    for r in range(BAR_ROWS):
        y = -PITCH * BAR_ROWS / 2 + PITCH * (r + 0.5)
        xs = [-PITCH * BAR_COLS / 2 + PITCH * (c + 0.5) for c in range(BAR_COLS)]
        if r % 2:
            xs = xs[::-1]
        for x in xs:
            ctrl.append(Vector((x, y, 0.0)))
        ctrl.append(Vector((xs[-1] + (0.42 if r % 2 == 0 else -0.42), y + 0.25, 0.0)))
    ctrl[-1] = Vector((2.15, 0.5, 0.0))
    dense = []
    for i in range(len(ctrl) - 1):
        p0 = ctrl[i - 1] if i > 0 else ctrl[0]
        p3 = ctrl[i + 2] if i + 2 < len(ctrl) else ctrl[-1]
        for k in range(20):
            dense.append(catmull(p0, ctrl[i], ctrl[i + 1], p3, k / 20))
    dense.append(ctrl[-1])
    acc = [0.0]
    for i in range(1, len(dense)):
        acc.append(acc[-1] + (dense[i] - dense[i - 1]).length)
    total = acc[-1]
    out, j = [], 0
    for k in range(NR):
        target = total * k / (NR - 1)
        while j < len(acc) - 2 and acc[j + 1] < target:
            j += 1
        t = (target - acc[j]) / max(1e-9, acc[j + 1] - acc[j])
        out.append(dense[j].lerp(dense[j + 1], t))
    return out, acc, dense, total


SERP, _acc, _dense, _tot = serp_points()


def serp_param(p):
    best, bi = 1e9, 0
    for i, q in enumerate(SERP):
        d = (q - p).length
        if d < best:
            best, bi = d, i
    return bi / (NR - 1)


for pc in PIECES:
    pc.append(serp_param(pc[1].to_translation()))
rnd = random.Random(3)
for pc in PIECES:
    pc.append(Quaternion(Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))).normalized(),
                         rnd.uniform(1.2, 2.4)))

S4_LAY0, S4_LAY1 = 186, 214  # ribbon consumed into segments


def ribbon_state(f):
    """Returns (world points, radii, tilts, start, end) or None when hidden."""
    if f < 134 or f > S4_LAY1 + 4:
        return None
    tip = ease(remap(f, 136, 166))
    start = ease(remap(f, S4_LAY0, S4_LAY1))
    Mb = bar_matrix(f)
    morph_t = remap(f, 168, 188)
    pts, rad, tilt = [], [], []
    for j in range(NR):
        s = j / (NR - 1)
        h = helix_pt(s, f, 0.92)
        g_local = SERP[j] + Vector((0, 0, TOP_H + 0.07 + 0.05 * math.sin(9 * s * math.pi - f * 0.2)))
        g = Mb @ g_local
        # points nearer the start (bar side) settle first
        mt = ease(clamp(morph_t * 1.5 - s * 0.5))
        p = h.lerp(g, mt)
        pts.append(p)
        r = 1.0 + 0.12 * math.sin(10 * math.pi * s - f * 0.25)
        r *= 0.15 + 0.85 * sstep(0.0, 0.05, tip - s)
        r *= 0.15 + 0.85 * sstep(0.0, 0.035, s - start)
        r *= lerp(1.0, 0.95, mt)
        rad.append(max(r, 0.05))
        tilt.append(0.9 * math.sin(6 * math.pi * s - f * 0.15) * (1 - mt) + mt * 0.45 * math.sin(4 * math.pi * s - f * 0.2))
    return pts, rad, tilt, start, max(tip, 0.001)


def bean_cluster_world(i, f):
    return pod_matrix(f) @ CLUSTER[i]


def bean_exploded(i, f):
    """Structured exploded view in pod space (radial push + axial spread), then world."""
    C = CLUSTER[i]
    pos = C.to_translation()
    radial = Vector((pos.x, pos.y, 0))
    rl = radial.length
    rdir = radial / rl if rl > 1e-6 else Vector((1, 0, 0))
    row = i // COLS
    push = 0.62 + 0.14 * (row % 2) + 0.05 * math.sin(i * 1.7)
    newp = Vector((0, 0, pos.z * 1.28 + 0.05)) + rdir * push
    newp.y *= 0.8
    drift = Vector((0.03 * math.sin(f * 0.05 + i), 0.03 * math.cos(f * 0.04 + i * 0.7), 0.035 * math.sin(f * 0.06 + i * 1.3)))
    R = C.to_3x3().to_4x4()
    axis = Vector((math.sin(i), math.cos(i * 1.3), 0.4)).normalized()
    tumble = Quaternion(axis, 0.012 * (f - 60) * (0.6 + 0.4 * math.sin(i)))
    M = Matrix.Translation(newp + drift) @ tumble.to_matrix().to_4x4() @ R
    return pod_matrix(min(f, 64)) @ M


def bean_helix(i, f):
    s = (i + 0.5) / NB
    p = helix_pt(s, f)
    a = 2 * math.pi * HELIX_TURNS * s + helix_spin(f) + 0.9
    tang = Vector((-math.sin(a), math.cos(a) * 0.82, -0.25)).normalized()
    up = Vector((0, 0, 1))
    xa = tang
    za = Vector((math.cos(a), math.sin(a), 0))
    ya = za.cross(xa).normalized()
    za = xa.cross(ya)
    R = Matrix((xa, ya, za)).transposed().to_4x4()
    wob = Quaternion(Vector((1, 0, 0)), 0.5 * math.sin(f * 0.07 + i)).to_matrix().to_4x4()
    return Matrix.Translation(p) @ R @ wob, s


S5_BEANS = [  # world positions for floating beans in the final composition
    (Vector((-0.7, -1.5, 1.45)), 1.15), (Vector((2.55, 0.4, 1.15)), 1.0), (Vector((0.4, -1.2, -1.15)), 0.9),
    (Vector((2.0, -1.2, -0.75)), 1.2), (Vector((-0.6, 1.6, 1.45)), 0.85), (Vector((0.9, -1.9, 1.25)), 1.05),
    (Vector((3.3, 1.2, 0.2)), 0.8)]


def mat_blend(Ma, Mb, t):
    la, ra, sa = Ma.decompose()
    lb, rb, sb = Mb.decompose()
    return Matrix.LocRotScale(la.lerp(lb, t), ra.slerp(rb, t), sa.lerp(sb, t))


def bean_state(i, f):
    """returns (matrix, roast, visible)"""
    s_i = (i + 0.5) / NB
    roast = sstep(118 + 16 * s_i, 136 + 16 * s_i, f)
    if f <= 66:
        return bean_cluster_world(i, f), 0.0, True
    # S2: explode (staggered by row)
    stag = (i // COLS) / ROWS
    te = ease(remap(f, 66 + 10 * stag, 98 + 8 * stag))
    M = mat_blend(bean_cluster_world(i, f), bean_exploded(i, f), te)
    if f < 112:
        return M, roast, True
    # S3: into helix
    th = ease(remap(f, 112 + 8 * s_i, 132 + 8 * s_i))
    Mh, s = bean_helix(i, f)
    M = mat_blend(M, Mh, th)
    rs = ribbon_state(f)
    melt = 0.0
    if rs is not None and f < 170:
        tip = rs[4]
        melt = sstep(s - 0.03, s + 0.06, tip)
    elif f >= 170:
        melt = 1.0
    # S5 floating beans re-appear
    k = i % len(S5_BEANS)
    if i < len(S5_BEANS) and f >= 230:
        g = ease_out(remap(f, 236 + 4 * k, 262 + 4 * k))
        pos, sc = S5_BEANS[k]
        pos = pos + Vector((0, 0, 0.06 * math.sin(f * 0.06 + k)))
        q = Quaternion(Vector((math.sin(k * 2.1), math.cos(k), 0.5)).normalized(), 0.02 * f + k)
        Mf = Matrix.LocRotScale(pos - Vector((0, 0, 0.35 * (1 - g))), q, Vector((1, 1, 1)) * max(sc * g, 0.001))
        return Mf, 1.0, g > 0.002
    if melt >= 0.999:
        return M, roast, False
    l, r_, sc = M.decompose()
    if rs is not None and melt > 0:
        j = int(round(s * (NR - 1)))
        l = l.lerp(rs[0][j], melt * 0.8)
    M = Matrix.LocRotScale(l, r_, sc * max(1 - melt, 0.001))
    return M, roast, True


def piece_state(pc, f):
    ob, slot, r, cx, s_k, q0 = pc
    if f < S4_LAY0 - 2:
        return None
    start = ease(remap(f, S4_LAY0, S4_LAY1))
    p = sstep(s_k - 0.015, s_k + 0.14, start) if f < S4_LAY1 + 12 else 1.0
    if f >= S4_LAY1 + 12:
        p = 1.0
    if p <= 0:
        return None
    j = int(round(s_k * (NR - 1)))
    spawn = SERP[j] + Vector((0, 0, TOP_H + 0.02))
    e = ease_out(p)
    loc = spawn.lerp(slot.to_translation(), e)
    loc.z += 0.18 * math.sin(math.pi * e) * (1 - e)
    q = q0.slerp(Quaternion(), e)
    sc = lerp(0.38, 1.0, e)
    return Matrix.LocRotScale(loc, q, Vector((sc, sc, sc)))


PACK_TIMES = {"B": (226, 248), "F": (232, 254), "K": (234, 256), "E": (240, 260), "T": (246, 270)}


def pack_state(f):
    """Exploded-view assembly: each panel converges onto the bar along its normal."""
    def k(name):
        a, b = PACK_TIMES[name]
        return ease_out(remap(f, a, b)), sstep(a, a + 10, f)
    out = {}
    e, fd = k("B")
    out["B"] = (Matrix.Translation((0, 0, -0.95 * (1 - e))) @ M_B_CLOSED @ rot("Y", 8 * (1 - e)), fd)
    e, fd = k("F")
    out["F"] = (Matrix.Translation((0, -0.95 * (1 - e), 0.15 * (1 - e))) @ M_F_HINGE @ rot("X", 14 * (1 - e)), fd)
    e, fd = k("K")
    out["K"] = (Matrix.Translation((0, 0.95 * (1 - e), 0.15 * (1 - e))) @ M_K_HINGE @ rot("X", -14 * (1 - e)), fd)
    e, fd = k("E")
    out["E"] = (Matrix.Translation((0.9 * (1 - e), 0, 0)) @ M_E_HINGE @ rot("Y", 12 * (1 - e)), fd)
    e, fd = k("T")  # child of the back wall: its local +y is the bar's +z (up)
    out["T"] = (Matrix.Translation((0, 1.1 * (1 - e), 0)) @ M_T_HINGE @ rot("Y", -10 * (1 - e)), fd)
    return out


def light_mult(f):
    rim = lerp(0.25, 1.0, sstep(1, 26, f))
    key = lerp(0.12, 1.0, sstep(6, 44, f))
    return rim, key


# ----------------------------------------------------------------------------- BAKE


def key_obj(ob, f, M=None, local=False):
    if M is not None:
        if local:
            ob.matrix_basis = M
        else:
            ob.matrix_world = M
    ob.keyframe_insert("location", frame=f)
    ob.keyframe_insert("rotation_quaternion", frame=f)
    ob.keyframe_insert("scale", frame=f)


def key_vis(ob, f, vis):
    ob.hide_render = not vis
    ob.hide_viewport = False
    ob.keyframe_insert("hide_render", frame=f)


def bake():
    rpts = rsp.points
    for f in range(1, NF + 1):
        scene.frame_set(f)
        # camera
        Mc = cam_matrix(f)
        key_obj(CAM, f, Mc)
        fwd = (Mc.to_quaternion() @ Vector((0, 0, -1))).normalized()
        tgt = path_eval(CAM_TGT, f)
        key_obj(CATCHER, f, Matrix.Translation(tgt + fwd * CATCHER_DIST) @ Mc.to_quaternion().to_matrix().to_4x4())
        # lights
        rim, key = light_mult(f)
        for ob, base in LIGHT_BASE.items():
            m = rim if ob in (L_RIM_R, L_RIM_L) else key
            if ob in (L_KEY, L_RIM_R, L_FILL):
                m *= lerp(1.0, 1.45, sstep(228, 262, f))
            if ob is L_TOP:
                m = max(key, 0.35 * rim) * lerp(1.0, 0.1, sstep(176, 228, f))
            ob.data.energy = base * m
            ob.data.keyframe_insert("energy", frame=f)
        WORLD_STRENGTH.default_value = 0.08 * key * lerp(1.0, 0.45, sstep(190, 240, f))
        WORLD_STRENGTH.keyframe_insert("default_value", frame=f)
        # pod
        for ob, M in halves(f):
            key_obj(ob, f, M)
            key_vis(ob, f, f < 140)
        # beans
        for i, b in enumerate(BEANS):
            M, ro, vis = bean_state(i, f)
            key_obj(b, f, M)
            b["roast"] = ro
            b.keyframe_insert('["roast"]', frame=f)
            key_vis(b, f, vis)
        # ribbon
        rs = ribbon_state(f)
        key_vis(RIBBON, f, rs is not None)
        if rs is not None or f in (133, S4_LAY1 + 5):
            if rs is None:
                rs = ribbon_state(134 if f == 133 else S4_LAY1 + 4)
            pts, rad, tilt, st, en = rs
            for j, pt in enumerate(rpts):
                pt.co = (pts[j].x, pts[j].y, pts[j].z, 1.0)
                pt.radius = rad[j]
                pt.tilt = tilt[j]
                pt.keyframe_insert("co", frame=f)
                pt.keyframe_insert("radius", frame=f)
                pt.keyframe_insert("tilt", frame=f)
            rcu.bevel_factor_start = st
            rcu.bevel_factor_end = en
            rcu.keyframe_insert("bevel_factor_start", frame=f)
            rcu.keyframe_insert("bevel_factor_end", frame=f)
        # bar
        key_obj(BAR_ROOT, f, bar_matrix(f))
        bar_vis = f >= S4_LAY0 - 2
        for pc in PIECES:
            st = piece_state(pc, f)
            vis = st is not None
            key_obj(pc[0], f, st if vis else Matrix.Scale(0.001, 4), local=True)
            key_vis(pc[0], f, vis)
            if pc[0].name == "Bar_Plaque":
                key_vis(emb, f, vis)
            # melted sheen fades into tempered satin as segments set
            pc[0]["cr"] = lerp(0.12, 0.24, sstep(S4_LAY1 - 6, S4_LAY1 + 14, f))
            pc[0]["coat"] = lerp(0.5, 0.28, sstep(S4_LAY1 - 6, S4_LAY1 + 14, f))
            pc[0].keyframe_insert('["cr"]', frame=f)
            pc[0].keyframe_insert('["coat"]', frame=f)
        # packaging
        ps = pack_state(f)
        for name, o in (("B", PK_B), ("F", PK_F), ("K", PK_K), ("T", PK_T), ("E", PK_E)):
            M, fd = ps[name]
            key_obj(o, f, M, local=True)
            o["fade"] = fd
            o.keyframe_insert('["fade"]', frame=f)
            key_vis(o, f, fd > 0.001)
        if f % 20 == 0:
            print("baked", f)
    # per-frame keys -> linear interpolation
    for ob in bpy.data.objects:
        ad = ob.animation_data
        if ad and ad.action:
            set_linear(ad.action)
    for idb in list(bpy.data.curves) + list(bpy.data.lights):
        ad = idb.animation_data
        if ad and ad.action:
            set_linear(ad.action)


def set_linear(action):
    try:
        curves = action.fcurves
    except AttributeError:
        curves = []
        for layer in action.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    curves.extend(cb.fcurves)
    for fc in curves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


# ----------------------------------------------------------------------------- RENDER SETTINGS
def render_settings():
    r = scene.render
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y = 1920, 1080
    r.resolution_percentage = 100
    r.film_transparent = True
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGBA"
    r.image_settings.color_depth = "16"
    cy = scene.cycles
    cy.device = "CPU"
    cy.samples = 48
    cy.adaptive_threshold = 0.025
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.max_bounces = 8
    cy.diffuse_bounces = 3
    cy.glossy_bounces = 4
    cy.transmission_bounces = 4
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.blur_glossy = 0.6
    r.use_persistent_data = True
    vs = scene.view_settings
    vs.view_transform = "AgX"
    vs.look = "AgX - Medium High Contrast"
    vs.exposure = 0.0


render_settings()
bake()
scene.frame_set(1)
out = os.path.join(ROOT, "or_ivoire.blend")
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print("SAVED", out)
