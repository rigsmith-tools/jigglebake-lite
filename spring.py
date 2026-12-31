# SPDX-License-Identifier: GPL-3.0-or-later
"""The spring under one chain of bones: 4x4 matrices in the space of the rig, numpy only."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

Y_AXIS = np.array([0.0, 1.0, 0.0, 1.0])


@dataclass
class Spring:
    stiffness: float  # pull toward the clip per frame, 0..1
    damping: float  # speed lost per frame, 0..1
    gravity: float  # times the gravity of the world
    max_angle: float  # radians away from the clip, 0 = no limit


@dataclass
class BoneFrame:
    rest: np.ndarray
    parent_rest: np.ndarray | None
    basis_anim: np.ndarray
    parent: int
    parent_pose: np.ndarray | None
    length: float


@dataclass
class SolverState:
    tail: list = field(default_factory=list)
    prev: list = field(default_factory=list)


def _rel(rest, parent_rest):
    return rest if parent_rest is None else np.linalg.inv(parent_rest) @ rest


def animated_pose(bones: list[BoneFrame], parents_pose: list[np.ndarray]) -> list[np.ndarray]:
    """Pose matrices the bones would have with the given (possibly jiggled) parents."""
    out = []
    for i, b in enumerate(bones):
        if b.parent >= 0:
            pp = parents_pose[b.parent]
        else:
            pp = b.parent_pose
        rel = _rel(b.rest, b.parent_rest)
        base = rel if pp is None else pp @ rel
        out.append(base @ b.basis_anim)
    return out


def _rotation_between(a, b):
    a = a / np.linalg.norm(a)
    b = b / np.linalg.norm(b)
    v = np.cross(a, b)
    c = float(np.dot(a, b))
    if c < -0.999999:
        axis = np.cross(a, [1.0, 0.0, 0.0])
        if np.linalg.norm(axis) < 1e-6:
            axis = np.cross(a, [0.0, 1.0, 0.0])
        axis /= np.linalg.norm(axis)
        k = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
        return np.eye(3) + 2 * k @ k
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + k + k @ k * (1.0 / (1.0 + c))


def _on_length_sphere(head, p, fallback, length):
    d = p - head
    n = np.linalg.norm(d)
    if n < 1e-9:
        d = fallback - head
        n = np.linalg.norm(d)
    return head + d / n * length


def _limit_angle(head, goal, p, max_angle, length):
    """Clamp the bone direction to within max_angle of the animated direction."""
    a = (goal - head) / length
    v = (p - head) / length
    c = float(np.clip(np.dot(a, v), -1.0, 1.0))
    if np.arccos(c) <= max_angle:
        return p
    perp = v - a * c
    n = np.linalg.norm(perp)
    if n < 1e-12:
        perp = np.cross(a, [1.0, 0.0, 0.0])
        if np.linalg.norm(perp) < 1e-6:
            perp = np.cross(a, [0.0, 1.0, 0.0])
        n = np.linalg.norm(perp)
    return head + (a * np.cos(max_angle) + perp / n * np.sin(max_angle)) * length


def init_state(bones: list[BoneFrame]) -> SolverState:
    st = SolverState()
    jig: list[np.ndarray] = []
    for i, b in enumerate(bones):
        m = animated_pose([b], [])[0] if b.parent < 0 else jig[b.parent] @ _rel(b.rest, b.parent_rest) @ b.basis_anim
        jig.append(m)
        t = (m @ (Y_AXIS * [1, b.length, 1, 1]))[:3]
        st.tail.append(t.copy())
        st.prev.append(t.copy())
    return st


def step(bones: list[BoneFrame], p: Spring, state: SolverState, dt: float, gravity: np.ndarray) -> list[np.ndarray]:
    """One frame further. Returns matrix_basis for every bone."""
    jig: list[np.ndarray] = []
    bases = []
    for i, b in enumerate(bones):
        rel = _rel(b.rest, b.parent_rest)
        parent_pose = jig[b.parent] if b.parent >= 0 else b.parent_pose
        target = (rel if parent_pose is None else parent_pose @ rel) @ b.basis_anim
        head = target[:3, 3]
        goal = (target @ np.array([0.0, b.length, 0.0, 1.0]))[:3]
        t, tp = state.tail[i], state.prev[i]
        vel = (t - tp) * (1.0 - p.damping)
        new = t + vel + gravity * p.gravity * dt * dt + (goal - t) * p.stiffness
        new = _on_length_sphere(head, new, goal, b.length)
        if p.max_angle > 0.0:
            new = _limit_angle(head, goal, new, p.max_angle, b.length)
        state.prev[i] = t.copy()
        state.tail[i] = new
        m = target.copy()
        m[:3, :3] = _rotation_between(goal - head, new - head) @ target[:3, :3]
        jig.append(m)
        if parent_pose is None:
            bases.append(np.linalg.inv(rel) @ m)
        else:
            bases.append(np.linalg.inv(rel) @ np.linalg.inv(parent_pose) @ m)
    return bases


def mat_to_quat(m):
    r = m[:3, :3]
    u, _, vt = np.linalg.svd(r)
    r = u @ vt
    tr = np.trace(r)
    if tr > 0:
        s = np.sqrt(tr + 1.0) * 2
        q = [0.25 * s, (r[2, 1] - r[1, 2]) / s, (r[0, 2] - r[2, 0]) / s, (r[1, 0] - r[0, 1]) / s]
    elif r[0, 0] > r[1, 1] and r[0, 0] > r[2, 2]:
        s = np.sqrt(1.0 + r[0, 0] - r[1, 1] - r[2, 2]) * 2
        q = [(r[2, 1] - r[1, 2]) / s, 0.25 * s, (r[0, 1] + r[1, 0]) / s, (r[0, 2] + r[2, 0]) / s]
    elif r[1, 1] > r[2, 2]:
        s = np.sqrt(1.0 + r[1, 1] - r[0, 0] - r[2, 2]) * 2
        q = [(r[0, 2] - r[2, 0]) / s, (r[0, 1] + r[1, 0]) / s, 0.25 * s, (r[1, 2] + r[2, 1]) / s]
    else:
        s = np.sqrt(1.0 + r[2, 2] - r[0, 0] - r[1, 1]) * 2
        q = [(r[1, 0] - r[0, 1]) / s, (r[0, 2] + r[2, 0]) / s, (r[1, 2] + r[2, 1]) / s, 0.25 * s]
    q = np.array(q)
    return q / np.linalg.norm(q)


def qmul(a, b):
    w1, x1, y1, z1 = a
    w2, x2, y2, z2 = b
    return np.array([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                     w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2])


def qinv(q):
    return np.array([q[0], -q[1], -q[2], -q[3]]) / np.dot(q, q)


# full:


def play(frames, p, dt, gravity, settle):
    """[frame][bone] -> quaternion. One yield per frame, so that Esc is heard; the list is the return value.
    settle: frames of rest on the first frame, so that the clip does not start with a drop."""
    state = init_state(frames[0])
    for _ in range(settle):
        step(frames[0], p, state, dt, gravity)
    out = []
    for f, bones in enumerate(frames):
        out.append([mat_to_quat(m) for m in step(bones, p, state, dt, gravity)])
        yield f
    for b in range(len(frames[0])):  # no sudden change of sign between two keys
        for f in range(1, len(out)):
            if np.dot(out[f][b], out[f - 1][b]) < 0:
                out[f][b] = -out[f][b]
    return out
