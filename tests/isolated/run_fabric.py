# Runs INSIDE an isolated IngeTrazo with a real window (IKEA_PLATFORM=windows) and the network: pieces placed in the COPY of
# the sample, then changed to another fabric where they stand, and undone.
import os
import time
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QVector3D
from PySide6.QtWidgets import QApplication, QMenu

from core.group import copy_group, placement_points
from core.history import InsertGroupCommand

out = Path(os.environ["VISITA_PROBE_SUMMARY"]).parent
lines, stops = [], []
say = lambda *a: lines.append(" ".join(str(x) for x in a))


def wait(until, seconds=90):
    end = last = time.monotonic()
    end += seconds
    stops.clear()
    while not until():
        now = time.monotonic()
        stops.append(now - last)
        last = now
        if now > end:
            raise TimeoutError(panel.message.text())
        QApplication.processEvents()
        time.sleep(0.01)


def pause(seconds):
    wait(lambda end=time.monotonic() + seconds: time.monotonic() > end)


def ready():
    return panel.finish.count() > 0 and bool(panel.finish.itemData(0)) and not panel._busy


def boxes(groups):
    return [[round(float(v), 3) for v in (*p.min(axis=0), *p.max(axis=0))] for p in map(placement_points, groups)]


def shot(name):
    view.update()
    pause(1.5)
    window.grab().save(str(out / f"{name}.png"))
    view.grab().save(str(out / f"{name}-view.png"))


panel = next(w for w in QApplication.allWidgets() if type(w).__name__ == "IkeaPanel")
window = panel.app.window
window.resize(1500, 950)
window.open_path(Path(os.environ["IKEA_SAMPLE"]))
view, scene = panel.app.viewport, panel.app.scene
next(a for a in window.findChildren(QAction) if a.text() in ("Models d'IKEA…", "IKEA Models…")).trigger()
pause(1)
x0, y0, z0 = (float(v) for v in os.environ.get("IKEA_AT", "0,0,0").split(","))
placed = []
for n, (text, finish) in enumerate((("09598919", None), ("49440597", "Tallmyra verd fosc"))):
    panel.field.setText(text)
    panel.search()
    wait(lambda: panel._left == 0)
    panel.list.setCurrentRow(0)
    wait(ready)
    names = [panel.finish.itemText(i) for i in range(panel.finish.count())]
    say(text, "|", panel.whose.text(), "|", len(names), "with a model:", names, "| now", panel.finish.currentText())
    if finish:
        panel.finish.setCurrentIndex(names.index(finish))
        panel.finish.activated.emit(names.index(finish))
        wait(lambda: not panel._busy)
        say("  chosen before inserting:", panel.message.text(), "|", panel._chosen().item, panel._chosen().design)
        pause(0.5)
        panel.grab().save(str(out / "fabric-list.png"))
    panel.insert()
    wait(lambda: not panel._busy)
    view.active_tool.place_at(view, QVector3D(x0 + 2.2 * n, y0, z0))
    placed.append(scene.groups[-1])
poang, kivik = placed
second = copy_group(kivik)
second.xform.translate(0.0, 2.2, 0.0)
second.xform.rotate(180, 0, 0, 1)
view.history.execute(InsertGroupCommand(second))
view.camera.target = QVector3D(x0 + 1.6, y0 + 0.8, z0 + 0.4)
view.camera.distance = float(os.environ.get("IKEA_DISTANCE", "6"))
view.camera.yaw, view.camera.pitch = float(os.environ.get("IKEA_YAW", "-1.1")), 0.45
scene.selection.clear()
shot("fabric-1")
for pieces, finish in (((kivik, second), "Tresund beix clar"), ((poang,), "fullola de bedoll/Skogbo motiu d'animals")):
    scene.selection.clear()
    scene.selection.update(pieces)
    wait(lambda: panel._pieces and {id(g) for g in panel._pieces} == {id(g) for g in pieces} and ready())
    names = [panel.finish.itemText(i) for i in range(panel.finish.count())]
    before, layer, count = boxes(pieces), [g.layer for g in pieces], len(scene.groups)
    say("drawing:", panel.whose.text(), "| now", panel.finish.currentText())
    t = time.monotonic()
    at = names.index(finish)
    panel.finish.setCurrentIndex(at)
    panel.finish.activated.emit(at)
    wait(lambda: not panel._busy)
    say(f"  {time.monotonic() - t:.1f} s:", panel.message.text(), "| longest stops", [round(s, 2) for s in sorted(stops)[-3:]])
    say("  before", before)
    say("  after ", boxes(pieces))
    say("  names", [g.name for g in pieces], "| ifc", pieces[0].ifc, "| layer kept", [g.layer for g in pieces] == layer,
        "| shared", len({id(g.mesh) for g in pieces}) == 1, "| groups", count, "->", len(scene.groups))
    pause(1)
    say("  box says", panel.finish.currentText())
    menu = QMenu()
    panel.context_menu(menu, list(scene.selection))
    say("  right button:", [a.text() for a in menu.actions()])
    if len(pieces) == 2:
        panel.grab().save(str(out / "fabric-drawing.png"))
        window.grab().save(str(out / "fabric-selected.png"))
scene.selection.clear()
shot("fabric-2")
from core.scene import Scene
from formats import igz
igz.save_scene(scene, out / "saved-copy.igz")
again = Scene()
igz.load_into(again, out / "saved-copy.igz")
say("saved and read again:", [(g.name, (g.ext or {})["ikea_models"].get("design")) for g in again.groups
                              if (g.ext or {}).get("ikea_models")])
view.history.undo()
view.history.undo()
say("after two undos", [g.name for g in (poang, kivik, second)], boxes((kivik, second)))
window.resizeDocks([panel.parentWidget()], [240], Qt.Horizontal)
pause(1)
panel.grab().save(str(out / "fabric-narrow.png"))
say("narrow", panel.width())
RESULT = "\n".join(lines)
