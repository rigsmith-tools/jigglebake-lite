# SPDX-License-Identifier: GPL-3.0-or-later
"""A small mannequin with a ponytail, ears and a tail, and a clip in which nothing of it moves yet."""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

CYCLE = 48
SPINE = [("Hips", 0.88, 1.00), ("Spine", 1.00, 1.25), ("Chest", 1.25, 1.45), ("Neck", 1.45, 1.55), ("Head", 1.55, 1.72)]
PARTS = {  # name: (parent, start, step, count, r0, r1)
    "Pony": ("Head", (0.0, 0.07, 1.70), (0.0, 0.045, -0.105), 4, 0.042, 0.010),
    "EarL": ("Head", (0.065, 0.0, 1.755), (0.014, 0.0, 0.03), 3, 0.042, 0.005),
    "EarR": ("Head", (-0.065, 0.0, 1.755), (-0.014, 0.0, 0.03), 3, 0.042, 0.005),
    "Tail": ("Spine", (0.0, 0.115, 1.0), (0.0, 0.075, -0.035), 5, 0.036, 0.008),
}


def _rig(coll, loc):
    data = bpy.data.armatures.new("JBL_DemoRig")
    arm = bpy.data.objects.new("JBL_DemoRig", data)
    coll.objects.link(arm)
    arm.location = loc
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    prev = None
    for name, a, b in SPINE:
        e = data.edit_bones.new(name)
        e.head, e.tail = (0, 0, a), (0, 0, b)
        e.parent, e.use_connect = prev, prev is not None
        prev = e
    for name, (parent, start, step, count, _, _) in PARTS.items():
        prev = data.edit_bones[parent]
        head = Vector(start)
        for i in range(count):
            e = data.edit_bones.new(f"{name}{i}")
            e.head, e.tail = head, head + Vector(step)
            e.parent, e.use_connect = prev, i > 0
            prev, head = e, head + Vector(step)
    bpy.ops.object.mode_set(mode='OBJECT')
    return arm


def _mannequin(coll, arm):
    """Simple capsule body: legs, torso, neck and head, skinned along the spine by height."""
    bm = bmesh.new()
    parts = [  # (radius x, radius y, z0, z1)
        (0.16, 0.11, 0.08, 0.95),   # hips + legs block
        (0.17, 0.11, 0.95, 1.45),   # torso
        (0.05, 0.05, 1.42, 1.56),   # neck
    ]
    for rx, ry, z0, z1 in parts:
        r = bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=1, radius2=1, depth=z1 - z0)
        bmesh.ops.transform(bm, verts=r["verts"], matrix=Matrix.Translation((0, 0, (z0 + z1) / 2))
                            @ Matrix.Diagonal((rx, ry, 1, 1)))
    head = bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=0.11)
    bmesh.ops.transform(bm, verts=head["verts"], matrix=Matrix.Translation((0, 0, 1.64)) @ Matrix.Diagonal((0.9, 1.0, 1.05, 1)))
    me = bpy.data.meshes.new("JBL_DemoBody")
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    body = bpy.data.objects.new("JBL_DemoBody", me)
    coll.objects.link(body)
    body.parent = arm
    groups = {n: body.vertex_groups.new(name=n) for n, _, _ in SPINE}
    for v in me.vertices:
        z = v.co.z
        for i, (n, a, b) in enumerate(SPINE):
            if z <= b or i == len(SPINE) - 1:
                groups[n].add([v.index], 1.0, 'REPLACE')
                break
    body.modifiers.new("Armature", 'ARMATURE').object = arm
    return body


def _tube(coll, arm, prefix, start, step, count, r0, r1):
    seg, per = 12, 4
    verts, faces, weights = [], [], []
    d = Vector(step).normalized()
    u = d.orthogonal().normalized()
    w = d.cross(u)
    rings = count * per + 1
    for k in range(rings):
        t = k / (rings - 1)
        c = Vector(start) + Vector(step) * (k / per)
        r = r0 + (r1 - r0) * t
        for s in range(seg):
            a = 2 * math.pi * s / seg
            verts.append(tuple(c + (u * math.cos(a) + w * math.sin(a)) * r))
            fi = k / per - 0.5
            i = max(0, min(count - 1, int(math.floor(fi))))
            frac = max(0.0, min(1.0, fi - i))
            weights.append((i, 1 - frac, min(i + 1, count - 1), frac))
    for k in range(rings - 1):
        for s in range(seg):
            a, b = k * seg + s, k * seg + (s + 1) % seg
            faces.append((a, b, b + seg, a + seg))
    verts.append(tuple(Vector(start) + Vector(step) * count + d * 0.004))
    tip = len(verts) - 1
    weights.append((count - 1, 1.0, count - 1, 0.0))
    for s in range(seg):
        faces.append(((rings - 1) * seg + s, (rings - 1) * seg + (s + 1) % seg, tip))
    me = bpy.data.meshes.new(f"JBL_Demo{prefix}")
    me.from_pydata(verts, [], faces)
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(f"JBL_Demo{prefix}", me)
    coll.objects.link(ob)
    ob.parent = arm
    ob.modifiers.new("Armature", 'ARMATURE').object = arm
    groups = [ob.vertex_groups.new(name=f"{prefix}{i}") for i in range(count)]
    for vi, (a, wa, b, wb) in enumerate(weights):
        groups[a].add([vi], wa, 'REPLACE')
        if wb > 0:
            groups[b].add([vi], wb, 'ADD')


def _sway(arm):
    act = bpy.data.actions.new("JBL_DemoIdle")
    arm.animation_data_create().action = act
    for name in ("Spine", "Chest"):
        arm.pose.bones[name].rotation_mode = 'XYZ'
    for f in range(1, CYCLE + 2):
        t = 2 * math.pi * ((f - 1) % CYCLE) / CYCLE
        sp, ch = arm.pose.bones["Spine"], arm.pose.bones["Chest"]
        sp.rotation_euler = (math.radians(2) * math.sin(2 * t), 0, math.radians(7) * math.sin(t))
        ch.rotation_euler = (0, 0, math.radians(5) * math.sin(t - 0.5))
        sp.keyframe_insert("rotation_euler", frame=f)
        ch.keyframe_insert("rotation_euler", frame=f)


def build(context):
    """In a new collection at the 3D cursor. Returns the rig."""
    scene = context.scene
    if context.object and context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for ob in context.selected_objects:
        ob.select_set(False)
    coll = bpy.data.collections.new("JiggleBake Lite Demo")
    scene.collection.children.link(coll)
    arm = _rig(coll, scene.cursor.location.copy())
    _mannequin(coll, arm)
    for name, (_, start, step, count, r0, r1) in PARTS.items():
        _tube(coll, arm, name, start, step, count, r0, r1)
    _sway(arm)
    scene.frame_start, scene.frame_end = 1, CYCLE + 1
    context.view_layer.objects.active = arm
    arm.select_set(True)
    return arm
