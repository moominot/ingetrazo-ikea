import ast
import json
import random
import re
import struct
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PySide6.QtCore import Qt

from ikea_models import draco, place, plain_glb, service, texts
from ikea_models.service import Catalogue, IkeaError


def row(item, name="KALLAX", path=("Storage", "Shelves", "Open shelves"), price=10.0):
    return {"product": {"itemNo": item, "name": name, "typeName": "Shelf", "itemMeasureReferenceText": "77x147 cm",
                        "mainImageUrl": "https://www.ikea.com/i.jpg", "pipUrl": f"https://www.ikea.com/p/{item}/",
                        "categoryPath": [{"name": n, "key": n} for n in path],
                        "salesPrice": {"numeral": price, "current": {"prefix": "", "wholeNumber": str(int(price)),
                                                                     "separator": ",", "decimals": "50", "suffix": "€"}}}}


def picture(fmt="WEBP"):
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QColor, QImage
    image = QImage(8, 8, QImage.Format_RGB32)
    image.fill(QColor(200, 30, 30))
    b = QBuffer()
    b.open(QIODevice.WriteOnly)
    assert image.save(b, fmt)
    return bytes(b.data())


def panel_glb(webp, x=0.0):
    """A 1 m square standing up, ``x`` from its origin, its picture in WebP."""
    pos = struct.pack("<12f", x, 0, 0, x + 1, 0, 0, x + 1, 1, 0, x, 1, 0)
    uv = struct.pack("<8f", 0, 1, 1, 1, 1, 0, 0, 0)
    idx = struct.pack("<6H", 0, 1, 2, 0, 2, 3)
    blob, views = b"", []
    for part in (webp, pos, uv, idx):
        blob += b"\0" * (-len(blob) % 4)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(part)})
        blob += part
    js = {"asset": {"version": "2.0"}, "buffers": [{"byteLength": len(blob)}], "bufferViews": views,
          "accessors": [{"bufferView": 1, "componentType": 5126, "count": 4, "type": "VEC3"},
                        {"bufferView": 2, "componentType": 5126, "count": 4, "type": "VEC2"},
                        {"bufferView": 3, "componentType": 5123, "count": 6, "type": "SCALAR"}],
          "images": [{"bufferView": 0, "mimeType": "image/webp"}],
          "textures": [{"extensions": {"EXT_texture_webp": {"source": 0}}}],
          "materials": [{"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}}],
          "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "TEXCOORD_0": 1}, "indices": 2, "material": 0}]}],
          "nodes": [{"mesh": 0}], "scenes": [{"nodes": [0]}], "scene": 0,
          "extensionsUsed": ["EXT_texture_webp"], "extensionsRequired": ["EXT_texture_webp"]}
    return plain_glb.write(js, blob)


class Site:
    """ikea.com, made up. 11111111 has a model, 22222222 has none, 33333333 answers nothing."""

    def __init__(self):
        self.asked, self.down = [], False

    def __call__(self, url):
        self.asked.append(url)
        if self.down:
            raise IkeaError("offline")
        assert service.allowed(url)
        if "search-result-page" in url:
            items = [row("11111111"), row("22222222", "BILLY"), row("33333333", "POÄNG"), row("bad"), row("11111111")]
            return json.dumps({"searchResultPage": {"products": {"main": {"items": items, "max": 60}}}}).encode()
        item = re.search(r"\d{8}", url)
        if "/data/model/" in url:
            if item[0] == "22222222":
                raise IkeaError("http", "404")
            return b"" if item[0] == "33333333" else json.dumps({"modelUrl": "https://web-api.ikea.com/m.glb"}).encode()
        return panel_glb(picture()) if url.endswith("m.glb") else picture("JPG")


def wait(qapp, until, seconds=10):
    end = time.monotonic() + seconds
    while not until():
        assert time.monotonic() < end, "too long"
        qapp.processEvents()
        time.sleep(0.005)


def test_addresses():
    assert service.allowed("https://www.ikea.com/x") and service.allowed("https://web-api.ikea.com/x")
    for bad in ("http://www.ikea.com/x", "https://ikea.com.evil.org/x", "https://notikea.com/", "file:///c:/x", ""):
        assert not service.allowed(bad)


def test_item_numbers_and_regions():
    assert service.item_number("802.758.87") == "80275887" == service.item_number(" 802 758 87 ")
    assert service.item_number("kallax") is None and service.item_number("8027588") is None
    assert service.default_region("ca") == "es/ca" and service.default_region("es") == "es/es"
    assert service.default_region("en") == "gb/en" == service.default_region("xx")


def test_search_cleans_and_cache_is_used(tmp_path):
    site = Site()
    shop = Catalogue(tmp_path, "es/ca", site)
    found, total = shop.search("kallax")
    assert [p.item for p in found] == ["11111111", "22222222", "33333333"] and total == 60
    assert found[0].number() == "111.111.11" and found[0].cost == "10,50 €"
    assert shop.has_model("11111111") and not shop.has_model("22222222")
    before = len(site.asked)
    assert shop.has_model("11111111") and len(site.asked) == before
    with pytest.raises(IkeaError) as e:
        shop.model("33333333")
    assert e.value.kind == "nomodel" and not (tmp_path / "33333333" / "model.glb").exists()
    with pytest.raises(IkeaError):
        shop.folder("../../x")


def test_a_changed_service_is_told(tmp_path):
    for answer in (b"<html>", b"[]", b"{}"):
        with pytest.raises(IkeaError) as e:
            Catalogue(tmp_path, "es/ca", lambda url: answer).search("x")
        assert e.value.kind == "answer"
    with pytest.raises(IkeaError):
        Catalogue(tmp_path, "es/ca", lambda url: b"<html>").has_model("11111111")
    assert not list(tmp_path.rglob("model.json"))


def test_convert_webp(qapp):
    js, blob = plain_glb.read(plain_glb.convert(panel_glb(picture())))
    view = js["bufferViews"][js["images"][0]["bufferView"]]
    assert blob[view["byteOffset"]:][:4] == b"\x89PNG"
    assert js["textures"][0]["source"] == 0 and "extensionsRequired" not in js
    assert js["buffers"][0]["byteLength"] <= len(blob)


BALL = {"POSITION": (0, 5126, "VEC3"), "NORMAL": (1, 5126, "VEC3"), "TEXCOORD_0": (2, 5126, "VEC2")}
BALLS = sorted((Path(__file__).parent / "draco").glob("*.drc"))


@pytest.mark.parametrize("file", BALLS, ids=lambda f: f.stem)
def test_draco(file):
    """A ball of radius 1 with a seam in its texture, compressed in each of the ways there are."""
    assert len(BALLS) == 3
    corners, indices, count, out = draco.decode(file.read_bytes(), 5123, BALL)
    tri = np.frombuffer(indices, "<u2").reshape(-1, 3)
    pos, nor = (np.frombuffer(out[k], "<f4").reshape(-1, 3) for k in ("POSITION", "NORMAL"))
    uv = np.frombuffer(out["TEXCOORD_0"], "<f4").reshape(-1, 2)
    assert corners == tri.size and len(pos) == len(nor) == len(uv) == count > tri.max()
    assert np.allclose(np.linalg.norm(pos, axis=1), 1, atol=1e-3) and np.allclose(nor, pos, atol=0.02)
    around, up = uv[:, 0] * 2 * np.pi, uv[:, 1] * np.pi
    made = np.stack([np.sin(up) * np.cos(around), np.sin(up) * np.sin(around), np.cos(up)], axis=1)
    assert np.allclose(made, pos, atol=0.01)
    a, b, c = (pos[tri[:, n]].astype(float) for n in range(3))
    assert np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6 == pytest.approx(4 / 3 * np.pi, rel=0.05)    # (closed)


def test_a_broken_draco_mesh():
    good = BALLS[0].read_bytes()
    for bad in (b"", b"DRACO not really", good[:40], good[:len(good) // 2], good[:5] + b"\x01\x01" + good[7:]):
        with pytest.raises(ValueError):
            draco.decode(bad, 5123, BALL)
    rnd = random.Random(1)
    for _ in range(200):                                            # whatever comes, an answer or a ValueError
        bad = bytearray(good)
        bad[rnd.randrange(11, len(bad))] = rnd.randrange(256)
        try:
            draco.decode(bytes(bad), 5123, BALL)
        except ValueError:
            pass


def test_convert_draco(tmp_path, qapp):
    ball = BALLS[0].read_bytes()
    js = {"asset": {"version": "2.0"}, "buffers": [{"byteLength": len(ball)}],
          "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(ball)}],
          "accessors": [{"componentType": BALL[k][1], "count": 1, "type": BALL[k][2]} for k in BALL]
          + [{"componentType": 5123, "count": 1, "type": "SCALAR"}],
          "meshes": [{"primitives": [{"attributes": {k: n for n, k in enumerate(BALL)}, "indices": 3, "extensions": {
              plain_glb.DRACO: {"bufferView": 0, "attributes": {k: v[0] for k, v in BALL.items()}}}}]}],
          "nodes": [{"mesh": 0}], "scenes": [{"nodes": [0]}], "scene": 0,
          "extensionsUsed": [plain_glb.DRACO], "extensionsRequired": [plain_glb.DRACO]}
    (tmp_path / "model.glb").write_bytes(plain_glb.write(js, ball))
    from core.scene import Scene
    from formats import glb
    scene = Scene()
    glb.load_glb(scene, place.to_plain(tmp_path / "model.glb"))
    assert len(scene.groups[-1].mesh.faces) > 100


@pytest.fixture
def panel(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("INGETRAZO_TEXTURE_CACHE", str(tmp_path / "textures"))
    from ikea_models.panel import IkeaPanel
    app = SimpleNamespace(key="ikea_models", placed=[])
    from core.scene import Scene
    app.scene = Scene()

    def import_igz(path):
        from core.insert import import_document_as_component
        from formats import igz
        loaded = Scene()
        igz.load_into(loaded, path)
        app.placed.append(path)
        app.group = import_document_as_component(app.scene, loaded, "x")
        return app.group

    app.import_igz = import_igz
    p = IkeaPanel(app, cache=tmp_path / "cache", get=Site(), persist=False)
    p.resize(240, 700)
    p.show()
    yield p
    p.hide()


def test_panel_search_and_insert(qapp, panel):
    assert not panel.place.isEnabled()
    panel.field.setText("kallax")
    panel.search()
    wait(qapp, lambda: panel._left == 0 and panel.list.count() == 3)
    assert [panel.list.item(n).isHidden() for n in range(3)] == [False, True, True]
    assert panel.more.isEnabled()
    panel.list.setCurrentRow(0)
    assert panel.place.isEnabled() and panel.web.isEnabled()
    panel.insert()
    assert not panel.place.isEnabled()
    wait(qapp, lambda: not panel._busy)
    assert len(panel.app.placed) == 1, panel.message.text()
    from core.scene import Scene
    from formats import igz
    scene = Scene()
    igz.load_into(scene, panel.app.placed[0])
    group = scene.groups[-1]
    assert group.name == "KALLAX 111.111.11" and group.is_component()
    assert place.product_of(group, "ikea_models")["item"] == "11111111"
    assert place.outliner_kind(group, "ikea_models")["type"] == "IKEA"
    assert len(group.mesh.faces) and all("texture" in f.attrs for f in group.mesh.faces)
    assert max(e.a.z() for e in group.mesh.edges) == pytest.approx(1.0)


    assert list(scene.materials) == [group.name] == list(panel.app.scene.materials)      # its material can be chosen
    assert {f.attrs["mat"] for f in panel.app.group.mesh.faces} == {group.name}
    live = panel.app.group                        # what is in the hand: classified already
    assert live.layer == "Storage" and panel.app.scene.layer("Storage").folder == "Furniture"
    assert live.ifc["class"] == "IfcFurniture" and live.ifc["name"].endswith("111.111.11")
    assert list(place.product_of(live, "ikea_models")["category"]) == ["Storage", "Shelves", "Open shelves"]
    assert ("Category", "Storage ▸ Shelves ▸ Open shelves") in place.outliner_kind(live, "ikea_models")["props"]


class Shop(Site):
    """Four products, all with a model."""
    ROWS = [row("11111111", "KALLAX", price=30.0), row("44444444", "POÄNG", ("Seats", "Armchairs"), 90.0),
            row("55555555", "BILLY", ("Storage", "Bookcases"), 20.0), row("66666666", "ADDE", (), 5.0)]

    def __call__(self, url):
        if "search-result-page" in url:
            return json.dumps({"searchResultPage": {"products": {"main": {"items": self.ROWS, "max": 4}}}}).encode()
        return super().__call__(url)


def test_panel_filter_and_order(qapp, panel):
    def seen():
        items = [panel.list.item(n) for n in range(panel.list.count())]
        return [i.data(Qt.UserRole).name for i in items if not i.isHidden()]

    assert not panel.category.isEnabled()
    panel._get = Shop()
    panel.field.setText("x")
    panel.search()
    wait(qapp, lambda: panel._left == 0 and panel.list.count() == 4)
    assert seen() == ["KALLAX", "POÄNG", "BILLY", "ADDE"]
    assert [panel.category.itemText(n).strip() for n in range(panel.category.count())] == [
        "All categories", "Seats (1)", "Armchairs (1)", "Storage (2)", "Bookcases (1)", "Open shelves (1)"]
    panel.list.setCurrentRow(1)
    for n, names in ((1, ["ADDE", "BILLY", "KALLAX", "POÄNG"]), (2, ["ADDE", "BILLY", "KALLAX", "POÄNG"]),
                     (3, ["POÄNG", "KALLAX", "BILLY", "ADDE"]), (0, ["KALLAX", "POÄNG", "BILLY", "ADDE"])):
        panel.sort.setCurrentIndex(n)
        assert seen() == names
        assert panel._chosen().name == "POÄNG"                  # (the choice goes with its product)
    panel.category.setCurrentIndex(3)
    assert seen() == ["KALLAX", "BILLY"] and panel.category.currentIndex() == 3
    assert panel._chosen() is None and not panel.place.isEnabled()
    assert panel.message.text() == "2 in this category, of 4 with a 3D model."
    panel.category.setCurrentIndex(4)
    assert seen() == ["BILLY"]
    panel.search()                                              # another search looks at all again
    wait(qapp, lambda: panel._left == 0 and panel.list.count() == 4)
    assert panel.category.currentIndex() == 0 and len(seen()) == 4


def test_layers(qapp):
    from core.group import Group
    from core.layers import Layer
    from core.mesh import Mesh
    from core.scene import Scene
    product = service.Product("11111111", "FADO", category=("Lighting", "Lamps"))

    def put(scene, what=product):
        group = Group(Mesh(), name="x")
        said = place.classify(scene, group, what, "k")
        scene.groups.append(group)
        return said, group.layer

    scene = Scene()
    before = len(scene.layers)
    assert put(scene) == put(scene) == ("Lighting", "Lighting") and len(scene.layers) == before + 1
    scene.layer("Lighting").folder = None                       # moved by the user: still that one
    assert put(scene)[0] == "Lighting" and len(scene.layers) == before + 1
    assert put(scene, service.Product("11111112", "X")) == ("Furniture", "Furniture")
    scene.layer("Lighting").visible = False
    assert put(scene) == ("", None)
    other = Scene()
    other.layers.append(Layer("Lighting"))                      # the drawing's own layer is left alone
    assert put(other)[0] == put(other)[0] == "Furniture - Lighting"
    assert other.layer("Lighting").folder is None


def test_bim(qapp, tmp_path):
    from core.bim import IFC_CLASSES, collect_objects
    from core.group import Group
    from core.mesh import Mesh
    from core.scene import Scene
    from formats.ifc import save_ifc
    from PySide6.QtGui import QVector3D
    assert set(place.IFC.values()) <= set(IFC_CLASSES)
    scene = Scene()
    for sort, cls in (("taps", "IfcValve"), ("sofas", "IfcFurniture"), ("", "IfcFurniture"), ("ovens", "IfcElectricAppliance")):
        mesh = Mesh()
        mesh.add_face([QVector3D(0, 0, 0), QVector3D(1, 0, 0), QVector3D(0, 1, 0)])
        group = Group(mesh, name="x")
        assert place.tag_bim(group, service.Product("11111111", "POÄNG", "Chair", sort=sort)) == cls
        scene.groups.append(group)
    assert len(collect_objects(scene)) == 4
    assert save_ifc(scene, tmp_path / "x.ifc") == 4
    text = (tmp_path / "x.ifc").read_text()
    assert text.count("=IFCFURNITURE(") == 2 and text.count("=IFCVALVE(") == 1


def axis(kind, name, **values):
    return {"id": kind, "name": name, "values": [{"name": n.replace("_", " "), "products": p} for n, p in values.items()]}


def test_finishes():
    def of(item, *axes):
        return service._finishes({"gprDescription": {"variations": list(axes)}}, item)

    cover = axis("cover", "Cover", red=["11111111"], blue=["22222222"], green=["33333333"])
    assert of("11111111", cover) == ("Cover", (("11111111", "red"), ("22222222", "blue"), ("33333333", "green")))
    # The size stays the one it has; two looks are named together.
    size = axis("size", "Size", small=["11111111", "22222222"], big=["33333333"])
    assert of("11111111", cover, size)[1] == (("11111111", "red"), ("22222222", "blue"))
    assert of("33333333", cover, size) == ("", ())
    legs = axis("legs", "Legs", wood=["11111111", "33333333"], steel=["22222222"])
    assert of("11111111", cover, legs) == ("Cover / Legs", (("11111111", "red / wood"), ("22222222", "blue / steel"),
                                                            ("33333333", "green / wood")))
    assert of("99999999", cover) == ("", ()) == of("11111111", size)
    for odd in (None, [], "x", {"variations": None}, {"variations": [None, {}, {"id": "cover", "values": [None, {"products": 3}]}]}):
        assert service._finishes({"gprDescription": odd}, "11111111") == ("", ())


class Sofas(Site):
    """A sofa in three fabrics (the third without a model) and a shelf that comes in one."""

    def __call__(self, url):
        self.asked.append(url)
        if self.down:
            raise IkeaError("offline")
        item = re.search(r"\d{8}", url.replace("20210322", ""))
        item = item[0] if item else "11111111"
        if "search-result-page" in url:
            names = {"11111111": "Red", "44444444": "Blue", "22222222": "Green"}
            rows = [row(item, "KIVIK" if item in names else "KALLAX")]
            if item in names:
                rows[0]["product"].update(validDesignText=names[item], gprDescription={"variations": [
                    axis("cover", "Cover", **{n: [i] for i, n in names.items()})]})
            return json.dumps({"searchResultPage": {"products": {"main": {"items": rows, "max": 1}}}}).encode()
        if "/data/model/" in url:
            if item == "22222222":
                raise IkeaError("http", "404")
            return json.dumps({"modelUrl": f"https://web-api.ikea.com/{item}.glb"}).encode()
        return panel_glb(picture(), 2.0 if item == "44444444" else 0.0) if url.endswith(".glb") else picture("JPG")


def lines(panel):
    return [panel.finish.itemText(n) for n in range(panel.finish.count())]


def pick(qapp, panel, at):
    panel.finish.setCurrentIndex(at)
    panel.finish.activated.emit(at)
    wait(qapp, lambda: not panel._busy)


def test_fabric_before_inserting(qapp, panel):
    panel._get = Sofas()
    assert not panel.finish.isEnabled()
    panel.field.setText("kivik")
    panel.search()
    wait(qapp, lambda: panel._left == 0 and panel.list.count() == 1)
    panel.list.setCurrentRow(0)
    wait(qapp, lambda: lines(panel) == ["Red", "Blue"])
    assert panel.finish.isEnabled() and panel.finish.currentIndex() == 0 and "KIVIK" in panel.whose.text()
    pick(qapp, panel, 1)
    assert panel._chosen().item == "44444444" and panel._chosen().design == "Blue" and panel.list.count() == 1
    assert lines(panel) == ["Red", "Blue"] and panel.finish.currentIndex() == 1
    panel.insert()
    wait(qapp, lambda: not panel._busy)
    assert place.product_of(panel.app.group, "ikea_models")["item"] == "44444444"
    panel._get.down = True
    pick(qapp, panel, 0)                                        # no answer: it stays as it was, and says so
    assert panel.finish.currentIndex() == 1 and panel._chosen().item == "44444444"
    assert "does not answer" in panel.message.text()


def test_fabric_of_pieces_in_the_drawing(qapp, panel):
    from PySide6.QtGui import QMatrix4x4
    from core.group import copy_group, placement_points
    from core.history import History
    app, scene = panel.app, panel.app.scene
    panel._get = Sofas()
    app.viewport = SimpleNamespace(history=History(scene), notify_scene_changed=lambda: None, active_tool=None)

    def insert(item):
        panel.field.setText(item)
        panel.search()
        wait(qapp, lambda: panel._left == 0 and panel.list.count() == 1)
        panel.list.setCurrentRow(0)
        panel.insert()
        wait(qapp, lambda: not panel._busy)
        scene.groups.append(app.group)
        return app.group

    one = insert("11111111")
    one.xform = QMatrix4x4()
    one.xform.translate(5, 1, 0)
    one.xform.rotate(90, 0, 0, 1)
    two = copy_group(one)
    two.xform.translate(3, 0, 0)
    two.ifc = {**two.ifc, "name": "Sofa of the hall"}
    two.layer = None
    scene.groups.append(two)
    shelf = insert("55555555")
    foot = [placement_points(g).min(axis=0) for g in (one, two)]
    old = [(g.mesh, QMatrix4x4(g.xform), g.name, dict(g.ifc), g.ext, g.source) for g in (one, two)]

    scene.selection.update((one, two))
    wait(qapp, lambda: lines(panel) == ["Red", "Blue"])
    assert panel.whose.text().startswith("In the drawing: KIVIK × 2") and panel.finish.currentIndex() == 0
    pick(qapp, panel, 1)
    assert panel.message.text() == "2 changed to Blue."
    assert one.mesh is two.mesh is not old[0][0] and one.name == "KIVIK 444.444.44"
    assert [place.product_of(g, "ikea_models")["item"] for g in (one, two)] == ["44444444"] * 2
    for g, low in zip((one, two), foot):                        # (that model's own origin is 2 m away)
        assert placement_points(g).min(axis=0) == pytest.approx(low, abs=1e-4)
    assert one.layer == "Storage" and two.layer is None and one.source != old[0][5]
    assert one.ifc == {"class": "IfcFurniture", "name": "KIVIK Shelf 444.444.44"} and two.ifc["name"] == "Sofa of the hall"
    app.viewport.history.undo()                                 # one step
    assert [(g.mesh, g.xform, g.name, g.ifc, g.ext, g.source) for g in (one, two)] == old
    wait(qapp, lambda: panel.finish.currentIndex() == 0 and lines(panel) == ["Red", "Blue"])
    app.viewport.history.redo()
    assert placement_points(one).min(axis=0) == pytest.approx(foot[0], abs=1e-4)
    wait(qapp, lambda: panel.finish.currentIndex() == 1)

    scene.selection.clear()
    scene.selection.add(two)
    wait(qapp, lambda: panel.whose.text().startswith("In the drawing: KIVIK  ") and panel.finish.currentIndex() == 1)
    pick(qapp, panel, 0)                                        # only the one selected
    assert place.product_of(one, "ikea_models")["item"] == "44444444"
    assert place.product_of(two, "ikea_models")["item"] == "11111111"
    scene.selection.add(one)
    wait(qapp, lambda: "× 2" in panel.whose.text() and len(lines(panel)) == 2)
    assert panel.finish.currentIndex() == -1                    # one of each
    scene.selection.add(shelf)
    wait(qapp, lambda: panel.whose.text() == "In the drawing: different pieces")
    assert not panel.finish.isEnabled()
    scene.selection.clear()
    scene.selection.add(shelf)
    wait(qapp, lambda: "KALLAX" in panel.whose.text() and lines(panel) == ["Only this one"])
    assert not panel.finish.isEnabled()

    scene.selection.clear()
    scene.selection.add(one)
    wait(qapp, lambda: panel.finish.currentIndex() == 1 and len(lines(panel)) == 2)
    panel.finish.setCurrentIndex(0)
    panel.finish.activated.emit(0)
    scene.groups.remove(one)                                    # deleted while it was being downloaded
    wait(qapp, lambda: not panel._busy)
    assert panel.message.text() == "That piece can no longer be changed."


def test_context_menu(qapp, panel):
    from PySide6.QtWidgets import QMenu
    from core.group import Group
    from core.mesh import Mesh
    ours, other, menu = Group(Mesh(), name="a"), Group(Mesh(), name="b"), QMenu()
    ours.ext = {"ikea_models": {"item": "11111111", "name": "KIVIK"}}
    panel.context_menu(menu, [other])
    panel.context_menu(menu, [ours, other])
    assert not menu.actions()
    panel.context_menu(menu, [ours])
    assert [a.text() for a in menu.actions()] == ["Change the fabric or colour…"]


def test_strange_rows(tmp_path):
    odd = [{"itemNo": "11111111", "name": "A", "categoryPath": "x", "salesPrice": None},
           {"itemNo": "22222222", "name": "B", "categoryPath": [None, {}, {"name": "C"}], "salesPrice": {"numeral": "9"}}]
    data = json.dumps({"searchResultPage": {"products": {"main": {"items": [{"product": r} for r in odd], "max": 2}}}})
    a, b = Catalogue(tmp_path, "es/ca", lambda url: data.encode()).search("x")[0]
    assert a.category == () and a.price is None and b.category == ("C",) and b.cost == ""


def test_panel_no_model_offline_and_late_answers(qapp, panel):
    panel.field.setText("x")
    panel.search()
    panel.search()                                # the first one's answers must not count
    wait(qapp, lambda: panel._left == 0 and panel.list.count() == 3)
    panel.list.setCurrentRow(2)
    panel.insert()
    assert not panel._busy and not panel.app.placed
    assert "no 3D model" in panel._why(IkeaError("nomodel"))
    panel._get.down = True
    panel.search()
    wait(qapp, lambda: "does not answer" in panel.message.text())
    assert panel.list.count() == 0


def test_panel_fits(qapp, panel):
    assert panel.minimumSizeHint().width() <= 240
    assert panel.category.isVisible() and panel.sort.isVisible()
    for b in (panel.more, panel.web, panel.place, panel.go, panel.help):
        assert b.isVisible() and b.width() >= 20


def test_every_word_is_translated():
    from ikea_models.panel import HELP, SORTS
    from ikea_models.terms import NOTICE
    said = {HELP, NOTICE, *(words for words, _key in SORTS.values())}
    for f in Path(texts.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", "")) == "tr":
                said |= {a.value for a in node.args if isinstance(a, ast.Constant)}
    assert said <= set(texts._TABLE)
    for english, (ca, es) in texts._TABLE.items():
        assert set(re.findall(r"{\w+}", english)) == set(re.findall(r"{\w+}", ca)) == set(re.findall(r"{\w+}", es))


def test_nothing_until_the_notice_is_accepted(qapp, panel, tmp_path):
    from PySide6.QtCore import QSettings
    from ikea_models import terms
    was = QSettings.defaultFormat()
    QSettings.setDefaultFormat(QSettings.IniFormat)               # (never the person's own settings)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path / "ini"))
    names = qapp.organizationName(), qapp.applicationName()
    qapp.setOrganizationName("test")
    qapp.setApplicationName("test")
    try:
        guard = terms.Guard(panel)
        guard.resize(240, 700)
        guard.show()
        assert guard.page.isVisible() and not panel.isVisible() and not terms.accepted()
        assert not guard.go.isEnabled()
        guard.accept()                                            # (not ticked)
        assert not terms.accepted()
        guard.agree.setChecked(True)
        guard.go.click()
        assert terms.accepted() and panel.isVisible() and not guard.page.isVisible()
        QSettings().setValue(terms.KEY, terms.VERSION - 1)         # the words have changed since
        assert not terms.accepted()
        guard.hide()
        panel.setParent(None)                                      # (the fixture keeps it)
    finally:
        qapp.setOrganizationName(names[0])
        qapp.setApplicationName(names[1])
        QSettings.setDefaultFormat(was)
