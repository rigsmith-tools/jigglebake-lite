# SPDX-License-Identifier: GPL-3.0-or-later
"""Finds the loose parts of a rig, bakes one of them, and measures what is still wrong in the clip."""

import math
import re

import numpy as np

from . import rig, spring

HAIR = {"hair", "bang", "bangs", "ahoge", "fringe", "sidehair", "backhair", "fronthair", "kami"}
SWING = {"ponytail": "Ponytail", "pony": "Ponytail", "twintail": "Ponytail", "pigtail": "Ponytail", "braid": "Braid",
         "tail": "Tail", "ear": "Ear", "ears": "Ear"} | {w: "Hair strand" for w in HAIR}
CLOTH = {"skirt", "ribbon", "cape", "scarf", "strap"}
NEVER = {"ctrl", "ctl", "ik", "fk", "pole", "target", "mch", "org", "twist", "socket", "end", "collider"}
MARK = "jigglebake_lite"  # on a baked clip: where it came from and how the chain stood before
MAX_ANGLE = float(np.float32(math.radians(80)))  # as a Blender property keeps it
SETTLE = 20
LONGEST = 3000  # frames
TURNS = ("location", "rotation_quaternion", "rotation_euler", "rotation_axis_angle", "scale")


class NotReady(Exception):
    """It cannot go on; the text is for the user."""


def words(name):
    return [w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])", name)]


def _kind(b):
    ws = words(b.name)
    if NEVER & set(ws) or not b.use_deform:
        return None
    if "髪" in b.name:
        return "Hair strand"
    return next((SWING[w] for w in ws if w in SWING), "" if CLOTH & set(ws) else None)


def rig_from(ob):
    """The rig of what is selected: the rig itself, a mesh on it, or anything parented to it."""
    while ob is not None:
        if ob.type == "ARMATURE":
            return ob
        if ob.type == "MESH":
            found = next((m.object for m in ob.modifiers if m.type == "ARMATURE" and m.object), None)
            if found:
                return found
        ob = ob.parent
    return None


def _never(b):
    return bool(NEVER & set(words(b.name))) or not b.use_deform


def _down(b):
    """b and everything below it that belongs to it, parents first."""
    out = [b.name]
    for c in b.children:
        if not _never(c) and _kind(c) in (None, _kind(b)):
            out += _down(c)
    return out


def loose(arm):
    """[(what it is, bone names)] of all loose parts. Many strands on one bone are many parts. Cloth has no name."""
    out = []

    def walk(b, inside):
        k = _kind(b)
        if k is None and not inside:
            for c in b.children:
                walk(c, "")
            return
        k = inside if k is None else k
        kids = [c for c in b.children if not _never(c)]
        if len(kids) > 2:  # a hub, every strand on it swings for itself
            for c in kids:
                walk(c, k or "")
            return
        names = _down(b)
        out.append((k, names))
        for n in names:  # an ear on a hair bone is its own part
            for c in arm.data.bones[n].children:
                if c.name not in names and not _never(c):
                    walk(c, "")

    for b in arm.data.bones:
        if b.parent is None:
            walk(b, "")
    return out


def length(arm, names):
    return sum(arm.data.bones[n].length for n in names)


def choices(arm):
    """The parts the Lite can bake, the longest ponytail or tail first."""
    first = {"Ponytail": 0, "Braid": 0, "Tail": 1}
    return sorted((c for c in loose(arm) if c[0]), key=lambda c: (first.get(c[0], 2), -length(arm, c[1])))


def chosen(context, arm, name=""):
    """(what it is, bone names): the bone he has selected, else the one from the list, else the first."""
    found = choices(arm)
    pb = context.active_pose_bone if context.mode == "POSE" else None
    if pb is not None and pb.id_data == arm and pb.parent:
        own = next((c for c in found if pb.name in c[1]), None)
        if own or not found:
            return own or (pb.name, _line(pb.bone))
    return next((c for c in found if c[1][0] == name), found[0] if found else None)


def _line(b):
    out = [b.name]
    while len(b.children) == 1:
        b = b.children[0]
        out.append(b.name)
    return out


def clip_of(arm):
    """(clip, the clip before the Lite baked into it)"""
    ad = arm.animation_data
    act = ad.action if ad else None
    was = act.get(MARK) if act else None
    return act, (was.get("from") if was else None) or act


def _how(pb):
    """How a bone stands, to the last digit: (rotation mode, its numbers)"""
    return pb.rotation_mode, [tuple(getattr(pb, k)) for k in TURNS]


def _stand(pb, mode, numbers):
    pb.rotation_mode = mode
    for k, v in zip(TURNS, numbers):
        setattr(pb, k, v)


def _back(arm):
    """A second bake starts from his own clip again, not from the baked one."""
    ad = arm.animation_data
    act, src = clip_of(arm)
    if src is act:
        return
    for n, was in act[MARK]["bones"].items():
        pb = arm.pose.bones.get(n)
        if pb:
            _stand(pb, was["mode"], [was[k] for k in TURNS])
    slot = getattr(ad, "action_slot", None)
    name = slot.identifier if slot else ""
    ad.action = src
    if hasattr(ad, "action_slot"):
        new = next((s for s in src.slots if s.identifier == name), None)
        if new:
            ad.action_slot = new


def bake(context, arm, kind, names, stiffness, damping, gravity):
    """Yields a line for the status bar after every frame; returns what was measured."""
    ad, sc = arm.animation_data, context.scene
    act, src = clip_of(arm)
    if act is None or ad.use_tweak_mode:
        raise NotReady(f"{arm.name} has no clip. Give it an action, then press again")
    a, b = src.frame_range
    start, end = int(math.floor(a)), int(math.ceil(b))
    if end - start < 2:
        raise NotReady(f"{src.name} has only {end - start + 1} frame. Pick a clip that moves")
    if end - start > LONGEST:
        raise NotReady(f"{src.name} has {end - start + 1:,} frames. Use a clip of up to {LONGEST:,}")
    now, sub, position = sc.frame_current, sc.frame_subframe, arm.data.pose_position
    others = [n for _, c in loose(arm) for n in c if n not in names]
    all_loose = {n for _, c in loose(arm) for n in c} | set(names)
    slot = getattr(ad, "action_slot", None)
    done = False
    before = {pb.name: _how(pb) for pb in arm.pose.bones}
    try:
        _back(arm)
        arm.data.pose_position = "POSE"
        pbs = [arm.pose.bones[n] for n in names]
        orig = {pb.name: pb.matrix_basis.copy() for pb in pbs}
        stood = {pb.name: _how(pb) for pb in pbs}
        animated, dirs = rig.animated_bones(arm), rig.real_directions(pbs)
        frames = list(range(start, end + 1))
        look = set(np.linspace(start, end, min(16, len(frames))).astype(int).tolist())
        inputs, turns, ends = [], [], []
        for f in frames:
            rig.restore_rest_basis(pbs, orig, animated)
            sc.frame_set(f)
            inputs.append(rig.frame_input(arm, pbs, dirs))
            if f in look:
                turns.append([_turn(arm.pose.bones[n]) for n in others])
            if f in (start, end):
                ends.append((np.array(arm.matrix_world), {p.name: np.array(p.matrix) for p in arm.pose.bones
                                                         if p.name not in all_loose and p.bone.use_deform}))
            yield f"reading frame {f} of {end}"
        how = spring.Spring(stiffness, damping, gravity, MAX_ANGLE)
        job = spring.play(inputs, how, 1.0 / (sc.render.fps / sc.render.fps_base), rig.gravity_vector(arm), SETTLE)
        while True:
            try:
                f = next(job)
            except StopIteration as last:
                quats = rig.turn_quats_back(last.value, dirs)
                break
            yield f"swing {100 * f // len(frames)}%"
        rig.restore_rest_basis(pbs, orig, animated)
        new = rig.write_rotation_keys(arm, pbs, frames, quats)
        new[MARK] = {"from": src, "bones": {n: {"mode": m, **dict(zip(TURNS, v))} for n, (m, v) in stood.items()}}
        done = True
    finally:
        if not done:
            ad.action = act
            if slot is not None:
                ad.action_slot = slot
            arm.data.pose_position = position
            sc.frame_set(now, subframe=sub)
            for n, how in before.items():
                _stand(arm.pose.bones[n], *how)
    stiff = 0
    if others:
        q = np.array(turns)
        stiff = int((np.abs(np.einsum("fbi,bi->fb", q, q[0])).min(axis=0) > math.cos(math.radians(0.5) / 2)).sum())
    out = {"kind": kind, "bones": len(names), "frames": len(frames), "stiff": stiff, "jump": 0.0, "clip": new.name,
           "start": start, "end": end}
    if _same(ends, arm):
        tip = []
        for f in (start, end):
            sc.frame_set(f)
            tip.append(arm.matrix_world @ arm.pose.bones[_tip(arm, names)].tail)
        size = arm.matrix_world.to_scale()
        out["loops"] = True
        out["jump"] = (tip[0] - tip[1]).length * sc.unit_settings.scale_length * 1000
        if (tip[0] - tip[1]).length < 0.03 * length(arm, names) * max(map(abs, size)):
            out["jump"] = 0.0
    sc.frame_set(now, subframe=sub)
    return out


def _tip(arm, names):
    """The end of the longest way down."""
    far = {}
    for n in names:
        b = arm.data.bones[n]
        far[n] = b.length + (far.get(b.parent.name, 0) if b.parent else 0)
    return max(far, key=far.get)


def _turn(pb):
    """How a bone is turned against its parent, constraints included."""
    m = pb.matrix if pb.parent is None else pb.parent.matrix.inverted_safe() @ pb.matrix
    return tuple(m.to_quaternion())


def _same(ends, arm):
    """The clip ends in the pose it starts with, and in the same place."""
    size = max(max((b.head_local.length for b in arm.data.bones), default=1.0), 1e-9)
    (w0, p0), (w1, p1) = ends
    ok = np.abs(w0 - w1).max() < 1e-3
    for n in p0:
        d = np.abs(p0[n] - p1[n])
        ok = ok and d[:3, :3].max() < 5e-3 and d[:3, 3].max() < 2e-3 * size
    return bool(ok)
