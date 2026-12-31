"""Count triangles, find holes and torn seams, and compare a reduced model with its original, part by part.

  blender -b --factory-startup -P mesh_check.py -- MODEL.blend [--ref ORIGINAL.blend] [--limit 70000]
          [--show REGEX] [--merge 0.0001] [--top 20] [--holes]

Counts are the meshes as stored, before modifiers. A second line gives the count with modifiers applied (outline shells
and the like): that is what ships if the exporter applies them. Points that follow more than 4 bones are listed too,
because Unity cuts them to 4 by default and the motion changes a little.
"open" = edges with a face on one side only, after joining points at the same place. Clothes have open hems by
design: compare with the original, or look at the listed places, before calling one a hole.
"torn" = points at the same place whose bone weights differ: closed at rest, a gap opens when it moves.
Deviation is measured from points of the original to the surface of the reduced part, in blend units; rel = p90
divided by the middle dimension of the part, so small parts that collapsed come out on top.
"""
import argparse, re, sys
from collections import defaultdict
import bpy, numpy as np
from mathutils.bvhtree import BVHTree

p = argparse.ArgumentParser(); p.add_argument("blend"); p.add_argument("--ref"); p.add_argument("--limit", type=int); p.add_argument("--show"); p.add_argument("--merge", type=float, default=1e-4); p.add_argument("--top", type=int, default=20); p.add_argument("--holes", action="store_true")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])


EXTRA = {}


def read(path, weights):
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False); G = {}; dg = bpy.context.evaluated_depsgraph_get(); EXTRA[path] = [0, defaultdict(int)]
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or not o.data.polygons or (a.show and not re.search(a.show, o.name)): continue
        m = o.data; c = np.empty(len(m.vertices) * 3); m.vertices.foreach_get("co", c); mw = np.array(o.matrix_world); c = c.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
        bones = {b.name for r in o.modifiers if r.type == "ARMATURE" and r.object for b in r.object.data.bones}; names = [g.name in bones for g in o.vertex_groups]
        w = [{g.group: g.weight for g in v.groups if names[g.group] and g.weight > 1e-3} for v in m.vertices] if weights and any(names) else None
        if any(r.type != "ARMATURE" and r.show_viewport for r in o.modifiers): e = o.evaluated_get(dg); EXTRA[path][0] += sum(len(f.vertices) - 2 for f in e.to_mesh().polygons); e.to_mesh_clear()
        else: EXTRA[path][0] += sum(len(f.vertices) - 2 for f in m.polygons)
        if w: EXTRA[path][1][o.name] = sum(len(g) > 4 for g in w)
        G[o.name] = (c, [tuple(f.vertices) for f in m.polygons], w)
    return G


A = read(a.blend, True); tris = {n: sum(len(f) - 2 for f in fa) for n, (c, fa, w) in A.items()}; total = sum(tris.values())
print("CHECK", a.blend, "parts", len(A), "triangles", total, "" if not a.limit else f"limit {a.limit}: " + (f"{a.limit - total} left" if total <= a.limit else f"OVER by {total - a.limit}"))
ap, many = EXTRA[a.blend]; print("CHECK with modifiers applied:", ap, "triangles | points on more than 4 bones:", sum(many.values()), dict(sorted(((k, v) for k, v in many.items() if v), key=lambda r: -r[1])[:8]))


def edges(G):
    """per part: places of the edges with one face, number of torn places"""
    out = {}
    for n, (c, fa, w) in G.items():
        ids = {}; k = [ids.setdefault(tuple(np.round(v / a.merge).astype(np.int64)), len(ids)) for v in c]; E = defaultdict(int); at = {}
        for f in fa:
            for i, j in zip(f, f[1:] + f[:1]):
                if k[i] != k[j]: e = (min(k[i], k[j]), max(k[i], k[j])); E[e] += 1; at[e] = (i, j)
        op = [at[e] for e, q in E.items() if q == 1]; torn = set()
        if w:
            first = {}
            for i, q in enumerate(k):
                g = w[i]; h = first.setdefault(q, g); s, t = sum(g.values()) or 1, sum(h.values()) or 1
                if sum(abs(g.get(b, 0) / s - h.get(b, 0) / t) for b in set(g) | set(h)) > .02: torn.add(q)
        out[n] = (op, len(torn), c)
    return out


X = edges(A); rows = [(n, tris[n], *X[n]) for n in A]
print("CHECK %-28s %8s %6s %6s   (largest parts)" % ("part", "tris", "open", "torn"))
for n, t, op, torn, c in sorted(rows, key=lambda r: -r[1])[:a.top]: print("CHECK %-28s %8d %6d %6d" % (n[:28], t, len(op), torn))
bad = [r for r in rows if r[3]]; print("CHECK parts with torn seams:", ", ".join(f"{r[0]} {r[3]}" for r in sorted(bad, key=lambda r: -r[3])[:30]) or "none")
if a.holes:
    for n, t, op, torn, c in rows:
        for i, j in op[:12]: print("CHECK open edge", n, np.round((c[i] + c[j]) / 2, 4).tolist())
if a.ref:
    B = read(a.ref, True); rng = np.random.default_rng(0); R = []
    for n, (c, fa, w) in A.items():
        if n not in B: continue
        o = B[n][0][np.unique(np.concatenate([np.array(f) for f in B[n][1]]))]; T = BVHTree.FromPolygons(c.tolist(), fa); q = o[rng.choice(len(o), min(len(o), 600), replace=False)]
        d = np.array([T.find_nearest(v.tolist())[3] or 0 for v in q]); mid = max(np.sort(np.ptp(o, axis=0))[1], 1e-9); R.append((n, d.max(), np.percentile(d, 90), np.percentile(d, 90) / mid, tris[n], sum(len(f) - 2 for f in B[n][1])))
    Y = edges(B); ch = [(n, len(Y[n][0]), len(X[n][0]), Y[n][1], X[n][1], sum(len(f) - 2 for f in B[n][1]), tris[n]) for n in A if n in B]; ch = [r for r in ch if r[1] != r[2] or r[3] != r[4] or r[5] != r[6]]
    print("CHECK parts whose edges or triangles changed:", len(ch)); [print("CHECK   %-28s open %d -> %d, torn %d -> %d, tris %d -> %d" % r) for r in sorted(ch, key=lambda r: -abs(r[4] - r[3]) * 100 - abs(r[2] - r[1]))[:40]]
    print("CHECK compared with", a.ref, "| only in the original:", [n for n in B if n not in A][:40], "| only in this one:", [n for n in A if n not in B][:40])
    print("CHECK %-28s %9s %9s %6s %8s %9s" % ("part (worst rel first)", "max", "p90", "rel", "tris", "original")); [print("CHECK %-28s %9.4f %9.4f %6.3f %8d %9d" % (r[0][:28], *r[1:])) for r in sorted(R, key=lambda r: -r[3])[:a.top]]
