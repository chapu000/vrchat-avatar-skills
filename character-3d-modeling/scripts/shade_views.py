"""Look at a model from 12 sides in plain grey shading (steps, dents, holes) or in its own colours.

  blender -b --factory-startup -P shade_views.py -- MODEL.blend OUT.png [--show REGEX] [--hide REGEX]
          [--mode grey|colour] [--focus x,y,z] [--size 1.2] [--frame N] [--pose rest|pose] [--px 420] [--persp] [--film]

Front is -Y, up is +Z (the Blender front view). Rows: 8 level sides, then front/side from above, front/side from
below. --focus and --size (blend units) close in on one part; do this for every part, the full figure hides flaws.
The .blend is only read. Outline shells (Solidify) are switched off in grey mode; run it again with --film to see them
as the Blender window does: a shell whose thickness changes abruptly shows as a step.
"""
import argparse, math, os, re, sys, tempfile
import bpy, numpy as np
from mathutils import Matrix, Vector

p = argparse.ArgumentParser(); p.add_argument("blend"); p.add_argument("out"); p.add_argument("--show"); p.add_argument("--hide"); p.add_argument("--film", action="store_true", help="keep the outline shells, as Solid view in the Blender window shows them")
p.add_argument("--mode", default="grey", choices=("grey", "colour")); p.add_argument("--focus"); p.add_argument("--size", type=float); p.add_argument("--frame", type=int)
p.add_argument("--pose", choices=("rest", "pose")); p.add_argument("--px", type=int, default=420); p.add_argument("--persp", action="store_true")
raw = sys.argv[sys.argv.index("--") + 1:]
a = p.parse_args([f"--focus={raw[i + 1]}" if v == "--focus" else v for i, v in enumerate(raw) if i == 0 or raw[i - 1] != "--focus"])
bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.blend), load_ui=False); sc = bpy.context.scene
if a.frame is not None: sc.frame_set(a.frame)
if a.pose:
    for o in sc.objects:
        if o.type == "ARMATURE": o.data.pose_position = a.pose.upper()
obs = []
for o in sc.objects:
    if o.type not in ("MESH", "CURVE", "SURFACE", "FONT"): o.hide_render = True; continue
    if (a.show and not re.search(a.show, o.name)) or (a.hide and re.search(a.hide, o.name)): o.hide_render = True
    elif a.show: o.hide_render = False
    if a.mode == "grey":
        for m in o.modifiers:
            if m.type == "SOLIDIFY" and not a.film: m.show_render = m.show_viewport = False
    if not o.hide_render: obs.append(o)
if not obs: raise SystemExit("nothing to draw: check --show / --hide")
bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); pts = []
for o in obs:
    e = o.evaluated_get(dg); pts += [e.matrix_world @ Vector(c) for c in e.bound_box]
q = np.array([tuple(v) for v in pts]); lo, hi = q.min(0), q.max(0); ce = Vector(((lo + hi) / 2).tolist()) if not a.focus else Vector([float(v) for v in a.focus.split(",")])
size = a.size or float(np.linalg.norm(hi - lo)) * 1.02
s = sc.display.shading
if a.mode == "grey": sc.render.engine = "BLENDER_WORKBENCH"; s.light = "STUDIO"; s.color_type = "SINGLE"; s.single_color = (.78, .78, .78); s.show_cavity = True; s.cavity_type = "WORLD"; s.show_backface_culling = False
else:  # the real materials: Workbench only shows a picture that is selected in a material and draws all others white
    en = [e.identifier for e in type(sc.render).bl_rna.properties["engine"].enum_items]; sc.render.engine = next((e for e in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT") if e in en), "BLENDER_EEVEE")
    if hasattr(sc.eevee, "taa_render_samples"): sc.eevee.taa_render_samples = 16
    for o in sc.objects:
        if o.type == "LIGHT": o.hide_render = True
    used = {i for o in obs for l in o.material_slots if l.material and l.material.node_tree for i in (n.image for n in l.material.node_tree.nodes if n.type == "TEX_IMAGE") if i}
    lost = sorted(i.name for i in used if i.source == "FILE" and not i.packed_file and not os.path.exists(bpy.path.abspath(i.filepath, library=i.library)))
    if lost: print("VIEWS pictures not found (those parts come out pink):", ", ".join(lost[:12]))
sc.render.film_transparent = a.mode == "colour"; sc.render.resolution_x = sc.render.resolution_y = a.px; sc.render.resolution_percentage = 100; sc.view_settings.view_transform = "Standard"; sc.render.use_compositing = False; sc.render.use_sequencer = False
w = sc.world or bpy.data.worlds.new("w"); sc.world = w; w.color = (.35, .4, .5); sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
if a.mode == "colour": w = bpy.data.worlds.new("plain"); sc.world = w; w.use_nodes = True; g = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); g.inputs[0].default_value = (1, 1, 1, 1); g.inputs[1].default_value = .55
cam = bpy.data.objects.new("view_cam", bpy.data.cameras.new("view_cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = "PERSP" if a.persp else "ORTHO"; cam.data.ortho_scale = size; cam.data.angle = math.radians(35); cam.data.clip_start = size * .01; cam.data.clip_end = size * 40
if a.mode == "colour": sun = bpy.data.objects.new("view_sun", bpy.data.lights.new("view_sun", "SUN")); sun.data.energy = 1.6; sun.data.use_shadow = False; sc.collection.objects.link(sun)  # shines from the camera
dist = size / 2 / math.tan(math.radians(17.5)) if a.persp else size * 4
views = [(k * 45, 0) for k in range(8)] + [(0, 50), (90, 50), (0, -35), (90, -35)]; sheet = np.zeros((3 * a.px, 4 * a.px, 4), "f"); d = tempfile.mkdtemp()
for i, (az, el) in enumerate(views):
    A, E = math.radians(az), math.radians(el); z = Vector((math.sin(A) * math.cos(E), -math.cos(A) * math.cos(E), math.sin(E))); x = Vector((math.cos(A), math.sin(A), 0)); y = z.cross(x)
    m = Matrix((x, y, z)).transposed().to_4x4(); m.translation = ce + z * dist; cam.matrix_world = m
    if a.mode == "colour": sun.matrix_world = m
    sc.render.filepath = os.path.join(d, f"{i}.png"); bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(sc.render.filepath); b = np.empty(a.px * a.px * 4, "f"); im.pixels.foreach_get(b); b = b.reshape(-1, 4)
    if a.mode == "colour": al = b[:, 3:]; b[:, :3] = b[:, :3] * al + np.array((.63, .67, .74)) * (1 - al); b[:, 3] = 1
    r, c = divmod(i, 4); sheet[(2 - r) * a.px:(3 - r) * a.px, c * a.px:(c + 1) * a.px] = b.reshape(a.px, a.px, 4)
im = bpy.data.images.new("sheet", 4 * a.px, 3 * a.px); im.pixels.foreach_set(sheet.ravel()); im.filepath_raw = os.path.abspath(a.out); im.file_format = "PNG"; im.save()
print("VIEWS", "drew", len(obs), "objects, size", round(size, 3), "->", a.out); print("VIEWS row 1: 0 45 90 135 | row 2: 180 225 270 315 | row 3: 0 above, 90 above, 0 below, 90 below")
