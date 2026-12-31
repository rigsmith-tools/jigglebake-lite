# SPDX-License-Identifier: GPL-3.0-or-later
"""Reads the clip of a rig and writes the keys of the baked chain."""
from __future__ import annotations

import math

import bpy
import numpy as np
from bpy_extras import anim_utils
from mathutils import Matrix, Vector

from . import spring


def M(m: Matrix) -> np.ndarray:
    return np.array(m, dtype=float)


def gravity_vector(arm) -> np.ndarray:
    rot = arm.matrix_world.to_3x3().normalized().inverted()
    scale = arm.matrix_world.to_scale()
    s = (abs(scale.x) + abs(scale.y) + abs(scale.z)) / 3 or 1.0
    return np.array(rot @ Vector((0.0, 0.0, -9.81))) / s


WRONG = math.radians(45)  # a tail this far off its next bone is not a direction anybody meant


def real_directions(pbs) -> list:
    """Per bone None, or (turn as 4x4, length) where the tail does not point along the chain.

    glTF files have no bone tails. Blender's importer then points them all the same way, often straight up
    while the hair hangs down, and gravity would swing it upwards. The next joint tells the real direction.
    A bone whose tail makes sense is never touched, so other rigs bake exactly as before.
    """
    names = {pb.name for pb in pbs}
    out, ways = [], {}
    for pb in pbs:
        b = pb.bone
        own = b.tail_local - b.head_local
        fixed = ways.get(pb.parent.name) if pb.parent else None  # direction of a corrected parent
        joints = [c for c in pb.children if (c.bone.head_local - b.head_local).length > 0.01 * b.length]
        next_ones = [c for c in joints if c.name in names]
        way, limit = None, WRONG
        if next_ones or joints:
            heads = [c.bone.head_local for c in next_ones or joints]
            way = sum(heads, Vector()) / len(heads) - b.head_local
            if not next_ones and fixed is None:
                limit = math.pi / 2  # some child that does not jiggle: only a clear contradiction counts
        elif fixed is not None:  # last bone of a corrected chain
            way = fixed.normalized() * min(b.length, fixed.length)
        if way is None or way.length < 0.01 * b.length or own.angle(way, 0.0) <= limit:
            out.append(None)
            continue
        ways[pb.name] = way
        local = b.matrix_local.to_3x3().inverted() @ way
        turn = Vector((0.0, 1.0, 0.0)).rotation_difference(local).to_matrix().to_4x4()
        out.append((M(turn), way.length))
    return out


def frame_input(arm, pbs, dirs=None) -> list[spring.BoneFrame]:
    """dirs: real_directions(pbs). Those bones are handed over turned, turn_back() undoes it."""
    dirs = dirs or [None] * len(pbs)
    index = {pb.name: i for i, pb in enumerate(pbs)}
    out = []
    for pb, d in zip(pbs, dirs):
        par = pb.parent
        pi = index.get(par.name, -1) if par else -1
        rest, basis, length = M(pb.bone.matrix_local), M(pb.matrix_basis), pb.bone.length
        parent_rest = M(par.bone.matrix_local) if par else None
        if d is not None:
            rest, basis, length = rest @ d[0], d[0].T @ basis @ d[0], d[1]
        if pi >= 0 and dirs[pi] is not None:
            parent_rest = parent_rest @ dirs[pi][0]
        out.append(spring.BoneFrame(
            rest=rest,
            parent_rest=parent_rest,
            basis_anim=basis,
            parent=pi,
            parent_pose=M(par.matrix) if (par and pi < 0) else None,
            length=length))
    return out


def turn_quats_back(frames, dirs):
    qs = [None if d is None else spring.mat_to_quat(d[0]) for d in dirs]
    return [[q if r is None else spring.qmul(spring.qmul(r, q), spring.qinv(r)) for q, r in zip(row, qs)] for row in frames]


def animated_bones(arm) -> set[str]:
    """Bones whose rotation/location is driven by the current action."""
    ad = arm.animation_data
    names = set()
    if not ad or not ad.action:
        return names
    fcurves = assigned_fcurves(ad)
    if fcurves is None:
        return names
    for fc in fcurves:
        p = fc.data_path
        if p.startswith('pose.bones["'):
            names.add(p.split('"')[1])
    return names


def assigned_fcurves(ad):
    """F-curves of the action assigned to ``ad`` (Blender 4.2 legacy actions and 4.4+ slotted actions)."""
    if not ad or not ad.action:
        return None
    if hasattr(anim_utils, "animdata_get_channelbag_for_assigned_slot"):  # Blender 5.0+
        cb = anim_utils.animdata_get_channelbag_for_assigned_slot(ad)
        return None if cb is None else cb.fcurves
    return ad.action.fcurves  # 4.2: legacy action; 4.4/4.5: legacy proxy for the first slot


def _new_fcurve(fcurves, data_path, index, group):
    try:
        return fcurves.new(data_path, index=index, group_name=group)  # channelbag API (5.0+)
    except TypeError:
        return fcurves.new(data_path, index=index, action_group=group)  # Action.fcurves API (4.x)


def restore_rest_basis(pbs, originals, animated):
    for pb in pbs:
        if pb.name not in animated:
            pb.matrix_basis = originals[pb.name]


def write_rotation_keys(arm, pbs, frames: list[int], quats) -> bpy.types.Action:
    """Copy the current action (or make one) and key jiggle rotations into it."""
    ad = arm.animation_data_create()
    src = ad.action
    act = src.copy() if src else bpy.data.actions.new(arm.name + "Action")
    act.name = (src.name if src else arm.name) + "_Jiggle"
    slotted = hasattr(act, "slots") and hasattr(anim_utils, "action_ensure_channelbag_for_slot")
    slot = None
    if slotted and src and getattr(ad, "action_slot", None):
        slot = next((s for s in act.slots if s.identifier == ad.action_slot.identifier), None)
    ad.action = act
    if slotted:
        if slot is None:
            slot = act.slots[0] if len(act.slots) else act.slots.new(id_type='OBJECT', name=arm.name)
        ad.action_slot = slot
        fcurves = anim_utils.action_ensure_channelbag_for_slot(act, slot).fcurves
    else:
        fcurves = act.fcurves
    for pb in pbs:
        for path in ("rotation_quaternion", "rotation_euler", "rotation_axis_angle"):
            dp = f'pose.bones["{pb.name}"].{path}'
            for fc in [f for f in fcurves if f.data_path == dp]:
                fcurves.remove(fc)
        pb.rotation_mode = 'QUATERNION'
    n = len(frames)
    for bi, pb in enumerate(pbs):
        dp = f'pose.bones["{pb.name}"].rotation_quaternion'
        for c in range(4):
            fc = _new_fcurve(fcurves, dp, c, pb.name)
            fc.keyframe_points.add(n)
            co = np.empty(2 * n)
            co[0::2] = frames
            co[1::2] = [quats[f][bi][c] for f in range(n)]
            fc.keyframe_points.foreach_set("co", co)
            fc.keyframe_points.foreach_set("interpolation", [1] * n)  # 1 = LINEAR
            fc.update()
    return act
