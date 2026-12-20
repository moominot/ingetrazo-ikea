# Runs INSIDE an isolated IngeTrazo (launch.py), with the network: a real search, a real model, placed in a COPY of the
# sample drawing (IKEA_SAMPLE). The extension itself is loaded by IngeTrazo from the isolated plugins folder.
import os
import time
from pathlib import Path

from PySide6.QtGui import QVector3D
from PySide6.QtWidgets import QApplication

out = Path(os.environ["VISITA_PROBE_SUMMARY"]).parent
lines = []
say = lambda *a: lines.append(" ".join(str(x) for x in a))
pump = QApplication.processEvents
stops = []                       # how long the window went without answering, each time round


def wait(until, seconds=60):
    end = last = time.monotonic()
    end += seconds
    stops.clear()
    while not until():
        now = time.monotonic()
        stops.append(now - last)
        last = now
        if time.monotonic() > end:
            raise TimeoutError(panel.message.text())
        pump()
        time.sleep(0.01)


panel = next(w for w in QApplication.allWidgets() if type(w).__name__ == "IkeaPanel")
say("loaded by IngeTrazo as", panel.app.key, "| language", panel.region.currentData())
window = panel.app.window
window.resize(1500, 950)
opened = window.open_path(Path(os.environ["IKEA_SAMPLE"])) if hasattr(window, "open_path") else "no open_path"
say("sample opened:", opened, "| groups", len(app.scene.groups))
panel.field.setText(os.environ.get("IKEA_SEARCH", "poäng"))
t = time.monotonic()
panel.search()
wait(lambda: panel._left == 0)
say(f"search {time.monotonic() - t:.1f} s:", panel.message.text())
wait(lambda: all(panel.list.item(n).isHidden() or panel.list.item(n).data(257) is not None
                 for n in range(panel.list.count())), 30)
row = next(n for n in range(panel.list.count()) if not panel.list.item(n).isHidden())
panel.list.setCurrentRow(row)
before = len(app.scene.groups)
t = time.monotonic()
panel.insert()
wait(lambda: not panel._busy)
say(f"insert {time.monotonic() - t:.1f} s:", panel.message.text(), "| longest stops",
    [round(s, 2) for s in sorted(stops)[-4:]])
tool = getattr(app.viewport, "active_tool", None) or getattr(app.viewport, "tool", None) or getattr(app.viewport, "_tool", None)
say("tool in hand:", type(tool).__name__)
tool.place_at(app.viewport, QVector3D(0, 0, 0))
group = app.scene.groups[-1]
from core.group import placement_points
pts = placement_points(group)
say("groups", before, "->", len(app.scene.groups), "|", group.name, "| component", group.is_component(),
    "| faces", len(group.mesh.faces), "| size", [round(float(v), 3) for v in pts.max(axis=0) - pts.min(axis=0)],
    "| base z", round(float(pts.min(axis=0)[2]), 4))
say("edges drawn", sum(not (e.soft or e.hidden) for e in group.mesh.edges), "of", len(group.mesh.edges))
say("ext", group.ext)
layer = app.scene.layer(group.layer) if group.layer else None
say("layer:", group.layer, "| folder:", layer.folder if layer else None, "| folders", app.scene.layer_folders)
from core.bim import collect_objects, object_metrado
from formats.ifc import save_ifc
say("bim tag", group.ifc)
memo = {}
for label in ("measure", "measure again"):
    t = time.monotonic()
    objects = collect_objects(app.scene, memo)
    say(label, f"{time.monotonic() - t:.2f} s |", [(o["class"], o["name"], o["area"], o["volume"]) for o in objects][-1], "| objects", len(objects))
t = time.monotonic()
say("takeoff", object_metrado(objects[-1]), f"{time.monotonic() - t:.2f} s")
t = time.monotonic()
n = save_ifc(app.scene, out / "probe.ifc")
text = (out / "probe.ifc").read_text()
say(f"ifc {time.monotonic() - t:.1f} s |", n, "objects |", round(len(text) / 1e6, 1), "MB |",
    [ln for ln in text.splitlines() if "IFCFURNITURE(" in ln or "IFCLIGHTFIXTURE(" in ln])
pump()
window.grab().save(str(out / "window.png"))
panel.grab().save(str(out / "panel.png"))
app.viewport.history.undo()
say("after one undo", len(app.scene.groups))
RESULT = "\n".join(lines)
