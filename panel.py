# SPDX-License-Identifier: GPL-3.0-or-later
"""The panel and its buttons."""

import time
import traceback

import bpy

from . import chain, demo, locked


def full_is_on(context):
    """JiggleBake itself is enabled: it does all of this, the Lite steps aside."""
    return any(k.split(".")[-1] == "jigglebake" for k in context.preferences.addons.keys())


class JIGGLEBAKELITE_OT_bake(bpy.types.Operator):
    """Let one ponytail, tail or ear swing and write it as keys into a copy of the clip.
The whole chain, on a mesh of any size. Your own clip stays as it is. Esc stops"""

    bl_idname = "jigglebake_lite.bake"
    bl_label = "Bake This One"
    bl_options = {"REGISTER", "UNDO"}

    def prepare(self, context):
        arm = chain.rig_from(context.object)
        if arm is None:
            raise chain.NotReady("Select your character first: its rig or a mesh on it")
        sc = context.scene.jigglebake_lite
        found = chain.chosen(context, arm, sc.part)
        if found is None:
            raise chain.NotReady(f"No ponytail, tail or ear found in {arm.name}. Click its first bone in Pose Mode, then press again")
        self.arm = arm
        self.job = chain.bake(context, arm, *found, sc.stiffness, sc.damping, sc.gravity)

    def fail(self, err):
        if not isinstance(err, chain.NotReady):
            traceback.print_exc()
        self.report({"ERROR"}, str(err) or type(err).__name__)
        return {"CANCELLED"}

    def done(self, result):
        locked.LAST.clear()
        locked.LAST.update(result)
        self.report({"INFO"}, f"{result['kind']} baked into {result['clip']}: {result['bones']} bones, {result['frames']} frames")

    def execute(self, context):
        try:
            self.prepare(context)
            while True:
                next(self.job)
        except StopIteration as last:
            self.done(last.value)
        except Exception as err:
            return self.fail(err)
        return {"FINISHED"}

    def invoke(self, context, event):
        if context.window is None:
            return self.execute(context)
        if context.screen.is_animation_playing:
            bpy.ops.screen.animation_cancel(restore_frame=False)
        try:
            self.prepare(context)
        except chain.NotReady as err:
            return self.fail(err)
        self.until = None
        self.timer = context.window_manager.event_timer_add(0.02, window=context.window)
        context.window_manager.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if self.until is not None:  # it swings; he watches it for one round
            esc = event.type == "ESC" and event.value == "PRESS"
            if esc or event.type == "TIMER" and time.perf_counter() > self.until:
                self.leave(context)
                sc = context.scene
                sc.use_preview_range, sc.frame_preview_start, sc.frame_preview_end = self.range
                if not esc:
                    locked.offer(context)
                return {"FINISHED"}
            return {"PASS_THROUGH"}
        if event.type == "ESC" and event.value == "PRESS":
            self.job.close()
            self.leave(context)
            self.report({"INFO"}, "Stopped, nothing changed")
            return {"CANCELLED"}
        if event.type != "TIMER":
            return {"RUNNING_MODAL"}
        stop = time.perf_counter() + 0.08
        try:
            while time.perf_counter() < stop:
                context.workspace.status_text_set(f"JiggleBake Lite: {next(self.job)} (Esc: stop)")
        except StopIteration as last:
            r, sc = last.value, context.scene
            self.done(r)
            context.workspace.status_text_set(None)
            self.range = sc.use_preview_range, sc.frame_preview_start, sc.frame_preview_end
            sc.use_preview_range, sc.frame_preview_start, sc.frame_preview_end = True, r["start"], r["end"]
            sc.frame_set(r["start"])
            self.until = time.perf_counter() + min(max(r["frames"] * sc.render.fps_base / sc.render.fps, 2.0), 5.0)
            if not context.screen.is_animation_playing:
                bpy.ops.screen.animation_play()
        except Exception as err:
            self.leave(context)
            return self.fail(err)
        return {"RUNNING_MODAL"}

    def leave(self, context):
        context.window_manager.event_timer_remove(self.timer)
        context.workspace.status_text_set(None)


class JIGGLEBAKELITE_OT_pick(bpy.types.Operator):
    """Bake this part"""

    bl_idname = "jigglebake_lite.pick"
    bl_label = "Pick a Part"
    bl_options = {"INTERNAL", "UNDO"}

    part: bpy.props.StringProperty(options={"HIDDEN"})

    def execute(self, context):
        context.scene.jigglebake_lite.part = self.part
        return {"FINISHED"}


def title(found):
    kind, names = found
    return f"{names[0]}, {len(names)} bone{'s' * (len(names) != 1)}"


class JIGGLEBAKELITE_MT_parts(bpy.types.Menu):
    bl_idname = "JIGGLEBAKELITE_MT_parts"
    bl_label = "Ponytail, tail or ear"

    def draw(self, context):
        arm = chain.rig_from(context.object)
        for found in chain.choices(arm) if arm else ():
            self.layout.operator("jigglebake_lite.pick", text=title(found), icon="BONE_DATA").part = found[1][0]


class JIGGLEBAKELITE_OT_demo(bpy.types.Operator):
    """Add a small character with a ponytail, ears, a tail and a clip"""

    bl_idname = "jigglebake_lite.add_demo"
    bl_label = "Add Demo Character"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        demo.build(context)
        return {"FINISHED"}


class Settings(bpy.types.PropertyGroup):
    part: bpy.props.StringProperty()
    stiffness: bpy.props.FloatProperty(name="Stiffness", default=0.12, min=0.0, max=1.0, precision=2,
                                       description="Low is loose, high springs back to the clip at once")
    damping: bpy.props.FloatProperty(name="Damping", default=0.1, min=0.0, max=1.0, precision=2,
                                     description="How quickly the swing dies out")
    gravity: bpy.props.FloatProperty(name="Gravity", default=0.3, min=0.0, max=5.0, precision=2,
                                     description="How much it hangs down. 0 = none")


class JIGGLEBAKELITE_PT_main(bpy.types.Panel):
    bl_label = "JiggleBake Lite"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "JiggleBake"

    @classmethod
    def poll(cls, context):
        return not full_is_on(context)

    def draw(self, context):
        lay, sc = self.layout, context.scene.jigglebake_lite
        arm = chain.rig_from(context.object)
        box = lay.box()
        if arm is None:
            box.label(text="Select your character", icon="RESTRICT_SELECT_OFF")
            box.operator("jigglebake_lite.add_demo", icon="ARMATURE_DATA")
        else:
            box.label(text=arm.name, icon="ARMATURE_DATA")
            found = chain.chosen(context, arm, sc.part)
            if found:
                box.menu("JIGGLEBAKELITE_MT_parts", text=title(found), icon="BONE_DATA")
            else:
                box.label(text="Click its first bone", icon="ERROR")
                box.label(text="in Pose Mode", icon="BLANK1")
            act, src = chain.clip_of(arm)
            if act:
                box.label(text=src.name, icon="ACTION")
            else:
                box.label(text="The rig has no clip", icon="ERROR")
        col = box.column(align=True)
        for k in ("stiffness", "damping", "gravity"):
            col.prop(sc, k, slider=k != "gravity")
        col = box.column()
        col.scale_y = 1.6
        col.operator("jigglebake_lite.bake", icon="KEYFRAME_HLT")
        locked.draw(lay)


CLASSES = (Settings, JIGGLEBAKELITE_OT_bake, JIGGLEBAKELITE_OT_pick, JIGGLEBAKELITE_MT_parts, JIGGLEBAKELITE_OT_demo,
           locked.JIGGLEBAKELITE_OT_get_full, JIGGLEBAKELITE_PT_main)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.jigglebake_lite = bpy.props.PointerProperty(type=Settings)


def unregister():
    del bpy.types.Scene.jigglebake_lite
    locked.LAST.clear()
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
