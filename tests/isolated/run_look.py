# Runs INSIDE an isolated IngeTrazo with a real window (IKEA_PLATFORM=windows): several pieces placed in the COPY of the sample,
# and a picture of them in the viewport.
import os
import time
from pathlib import Path

from PySide6.QtGui import QVector3D
from PySide6.QtWidgets import QApplication

from core.group import placement_points

out = Path(os.environ["VISITA_PROBE_SUMMARY"]).parent
lines = []
say = lambda *a: lines.append(" ".join(str(x) for x in a))


def wait(until, seconds=60):
    end = time.monotonic() + seconds
    while not until():
        if time.monotonic() > end:
            raise TimeoutError(panel.message.text())
        QApplication.processEvents()
        time.sleep(0.01)


panel = next(w for w in QApplication.allWidgets() if type(w).__name__ == "IkeaPanel")
window = panel.app.window
window.resize(1500, 950)
window.open_path(Path(os.environ["IKEA_SAMPLE"]))
view = panel.app.viewport
pts = [placement_points(g) for g in panel.app.scene.groups]
say("sample groups", len(pts), "camera", view.camera.target, view.camera.distance, view.camera.yaw, view.camera.pitch)
from PySide6.QtGui import QAction
next(a for a in window.findChildren(QAction) if a.text() in ("Models d'IKEA…", "IKEA Models…")).trigger()
wait(lambda end=time.monotonic() + 1: time.monotonic() > end)
say("panel visible after the menu", panel.isVisible())
import sys
place = sys.modules[type(panel).__module__].place
real = place.build


def timed(*args):
    t = time.monotonic()
    out_path = real(*args)
    say(f"  main thread held by build: {time.monotonic() - t:.2f} s")
    return out_path


place.build = timed
x0, y0, z0 = (float(v) for v in os.environ.get("IKEA_AT", "0,0,0").split(","))
for n, text in enumerate(os.environ.get("IKEA_ITEMS", "802.758.87,strandmon,lack taula").split(",")):
    panel.field.setText(text)
    panel.search()
    wait(lambda: panel._left == 0)
    rows = [r for r in range(panel.list.count()) if not panel.list.item(r).isHidden()]
    if not rows:
        say(text, "->", panel.message.text())
        continue
    panel.list.setCurrentRow(rows[0])
    t = time.monotonic()
    panel.insert()
    wait(lambda: not panel._busy)
    took = time.monotonic() - t
    if type(view.active_tool).__name__ != "PlaceGroupTool":
        say(text, "->", panel.message.text())
        continue
    say('visible while placing', panel.isVisible())
    view.active_tool.place_at(view, QVector3D(x0 + 1.3 * n, y0, z0))
    g = panel.app.scene.groups[-1]
    p = placement_points(g)
    say(g.name, f"{took:.1f} s | faces", len(g.mesh.faces), "| size",
        [round(float(v), 3) for v in p.max(axis=0) - p.min(axis=0)], "| edges drawn",
        sum(not (e.soft or e.hidden) for e in g.mesh.edges), "of", len(g.mesh.edges))
    wait(lambda end=time.monotonic() + 1: time.monotonic() > end)
view.camera.target = QVector3D(x0 + 1.3, y0, z0 + 0.6)
view.camera.distance = 5.0
view.camera.yaw, view.camera.pitch = float(os.environ.get("IKEA_YAW", "-1.1")), 0.35
view.update()
wait(lambda end=time.monotonic() + 2: time.monotonic() > end)
panel.field.setText(os.environ.get("IKEA_SEARCH", "cadira"))
panel.search()
wait(lambda: panel._left == 0)
wait(lambda: all(i.isHidden() or i.data(257) is not None for i in panel._items()), 30)
say("categories:", [panel.category.itemText(n) for n in range(panel.category.count())])
panel.sort.setCurrentIndex(2)
panel.category.setCurrentIndex(int(os.environ.get("IKEA_CATEGORY", "1")))
say("filtered:", panel.message.text(), [i.data(256).name + " " + i.data(256).cost for i in panel._items() if not i.isHidden()])
say("layers:", [(ly.name, ly.folder) for ly in panel.app.scene.layers if ly.folder])
from views.layers_panel import LayersPanel
for w in QApplication.allWidgets():
    if isinstance(w, LayersPanel):
        w.resize(1000, 620)
        w.grab().save(str(out / "look-layers.png"))
        break
wait(lambda end=time.monotonic() + 1: time.monotonic() > end)
panel.grab().save(str(out / 'look-panel.png'))
say('panel visible', panel.isVisible(), panel.width(), '| header buttons in the tray header', panel.header._header is not None)
chain, node = [], panel
while node is not None:
    chain.append(f"{type(node).__name__}:{node.objectName()}:{node.width()}x{node.height()}{' window' if node.isWindow() else ''}")
    node = node.parentWidget()
say(" < ".join(chain), "| same window", panel.window() is window)
panel.window().grab().save(str(out / "look-top.png"))
window.grab().save(str(out / "look-window.png"))
view.grab().save(str(out / "look-view.png"))
panel.list.setCurrentRow(next(n for n, i in enumerate(panel._items()) if not i.isHidden()))
saved = out / "saved-copy.igz"
from formats import igz
from core.scene import Scene
igz.save_scene(panel.app.scene, saved)
again = Scene()
igz.load_into(again, saved)
say("saved and read again:", [(g.name, g.layer, again.layer(g.layer).folder, (g.ext or {}).get("ikea_models", {}).get("category"))
                              for g in again.groups if (g.ext or {}).get("ikea_models")])
for dock in (panel.parentWidget(),):
    window.resizeDocks([dock], [240], __import__("PySide6.QtCore", fromlist=["Qt"]).Qt.Horizontal)
wait(lambda end=time.monotonic() + 1: time.monotonic() > end)
say("narrow", panel.width())
panel.grab().save(str(out / "look-narrow.png"))
RESULT = "\n".join(lines)
