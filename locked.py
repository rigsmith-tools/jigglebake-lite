# SPDX-License-Identifier: GPL-3.0-or-later
"""The buttons of JiggleBake that are not in this zip. A click opens a pop-up with a link to its page, nothing else."""

import bpy

from . import picture

FULL_URL = "https://rigsmith.itch.io/jigglebake"
BUTTONS = (("All Loose Parts at Once", "Hair, ears, tails and straps in one press"),
           ("Seamless Loop", "The last frame flows into the first, for idles and walks"),
           ("Body Collision", "Spheres on the body and a floor that hair cannot pass"),
           ("Styles and Presets", "Five cartoon styles, from Whip to Floaty, and six body presets"),
           ("Export for Engines", "Files for Unity, Unreal, Roblox and Godot"))
LAST = {}  # what the last bake measured on his character


def lines(what=""):
    """At most four."""
    r = LAST
    out = []
    if what in dict(BUTTONS):
        return [(f"{what}: only in JiggleBake.", "LOCKED"), (f"{dict(BUTTONS)[what]}.", "BLANK1")]
    if not r:
        return [("This Lite bakes one ponytail, tail or ear.", "CHECKMARK"),
                ("JiggleBake does all loose parts in one press and closes your loops.", "BLANK1")]
    name = r["kind"]
    out.append((f"{name} baked: {r['bones']} bone{'s' * (r['bones'] != 1)}, {r['frames']} frames.", "CHECKMARK"))
    n, mm = r["stiff"], r["jump"]
    if n:
        out.append((f"{n} more loose bone{'s are' if n != 1 else ' is'} still stiff.", "ERROR"))
    if mm:
        far = f"{mm:.0f} mm" if mm < 1000 else f"{mm / 1000:.1f} m"
        out.append((f"Your clip loops, the {name.lower() if name in KINDS else 'end of ' + name} jumps {far} at the end.", "ERROR"))
    both = (["moves them all in one press"] if n else []) + (["closes the loop"] if mm else [])
    out.append((f"JiggleBake {' and '.join(both) or 'does all loose parts in one press and closes your loops'}.", "BLANK1"))
    return out


KINDS = {"Ponytail", "Braid", "Tail", "Ear", "Hair strand"}


class JIGGLEBAKELITE_OT_get_full(bpy.types.Operator):
    """Shows what the full version does and where to get it"""

    bl_idname = "jigglebake_lite.get_full"
    bl_label = "Get JiggleBake"
    bl_options = {"INTERNAL"}

    what: bpy.props.StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def description(cls, context, properties):
        text = dict(BUTTONS).get(properties.what)
        return f"{text}. Only in JiggleBake" if text else cls.__doc__

    def invoke(self, context, event):
        picture.load()
        return context.window_manager.invoke_props_dialog(
            self, width=560, title="JiggleBake, the full version", confirm_text="Get JiggleBake")

    def draw(self, context):
        col = self.layout.column(align=True)
        for text, icon in lines(self.what):
            col.label(text=text, icon=icon)
        picture.draw(self.layout)

    def execute(self, context):
        bpy.ops.wm.url_open(url=FULL_URL)
        return {"FINISHED"}


def offer(context):
    """The pop-up, after the chain has swung because he pressed the button."""
    if context.window is not None and not bpy.app.background:
        bpy.ops.jigglebake_lite.get_full("INVOKE_DEFAULT")


def draw(lay):
    box = lay.box()
    box.label(text="Only in JiggleBake:")
    col = box.column(align=True)
    for name, _ in BUTTONS:
        col.operator("jigglebake_lite.get_full", text=name, icon="LOCKED").what = name
    box.operator("jigglebake_lite.get_full", icon="URL")
