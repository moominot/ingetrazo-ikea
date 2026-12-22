# SPDX-License-Identifier: GPL-3.0-or-later
"""IKEA Models: search IKEA's catalogue and place its 3D models in the drawing.

An unofficial extension for IngeTrazo (setup(app), docs/plugins.md), inspired by Shish's «IKEA Browser» add-on for
Blender (GPL-3.0-or-later). Not made, endorsed or supported by IKEA: the models, pictures and names belong to Inter IKEA
Systems B.V. Nothing of IKEA's ships with the extension; each model is fetched when the user asks for it.

Install: copy the ``ikea_models`` folder into IngeTrazo's plugins folder (Extensions ▸ Open plugins folder) and restart.
"""
from __future__ import annotations

__version__ = "0.5.0"


def _language() -> str:
    from core.i18n import current_language
    return current_language()


def setup(app) -> None:
    from . import icons, texts
    texts.LANGUAGE = _language
    from .panel import IkeaPanel
    from .terms import Guard, accepted
    from . import library
    sources = library.find()
    panel = IkeaPanel(app, embedded=sources is not None)
    guard = Guard(panel)
    if sources is not None:                       # a source of the Library, without a tab of its own
        show = library.join(sources, guard)
    else:
        dock = app.add_panel(texts.tr("IKEA Models"), guard, **icons.panel_icon(app, "armchair"))

        def show():
            app.show_panel(dock)
    panel.bring_up = show
    app.add_menu_action(texts.tr("IKEA Models…"), show,
                        tip=texts.tr("Search IKEA's catalogue and place its 3D models in the drawing."))
    app.add_context_menu(lambda menu, selection: panel.context_menu(menu, selection) if accepted() else None)
    if sources is None and not accepted():        # the first time the notice comes up by itself
        from PySide6.QtCore import QTimer
        QTimer.singleShot(1500, show)
    if hasattr(app, "add_outliner_kind"):
        from .place import outliner_kind
        app.add_outliner_kind(lambda group: outliner_kind(group, app.key))
