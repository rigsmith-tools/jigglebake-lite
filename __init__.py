# SPDX-License-Identifier: GPL-3.0-or-later
"""JiggleBake Lite: one ponytail, tail or ear of your own character swings, baked into its clip."""


def register():
    from . import panel

    panel.register()


def unregister():
    from . import panel, picture

    picture.forget()
    panel.unregister()
