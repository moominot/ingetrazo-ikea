# SPDX-License-Identifier: GPL-3.0-or-later
"""From a downloaded model to a component of the drawing: converted once, kept as an .igz beside the download, and placed
the way IngeTrazo places any component (it follows the pointer, a click drops it, one undo step)."""
from __future__ import annotations

import os
from pathlib import Path

from . import gltf_names
from .service import Product


def to_plain(source: Path) -> Path:
    """The GLB IngeTrazo reads, beside ``source``. Any thread."""
    from . import plain_glb
    target = source.with_name("plain.glb")
    if not target.is_file():
        data = plain_glb.convert(source.read_bytes())
        part = target.with_suffix(".part")
        part.write_bytes(data)
        os.replace(part, target)
    return target


def build(plain: Path, product: Product, key: str) -> Path:
    """The component's .igz. On the main thread (it builds IngeTrazo's own geometry)."""
    from PySide6.QtGui import QMatrix4x4
    from core.scene import Scene
    from formats import glb, igz
    region = product.region.replace("/", "-")
    target = plain.with_name(f"{region}.parts.igz")         # (the name and the link are the region's)
    if not target.is_file():
        scene = Scene()
        glb.load_glb(scene, plain)
        group = scene.groups[-1]
        group.name = f"{product.name} {product.number()}"
        group.xform, group.component = QMatrix4x4(), True
        group.ext = {key: product.data()}
        gltf_names.name_materials(scene, plain, group.name)     # so that they can be chosen and edited
        part = target.with_name("part-" + target.name)
        igz.save_scene(scene, part)
        os.replace(part, target)
        for old in (f"{region}.igz", f"{region}.named.igz"):    # 0.2.0's: its materials without a name, or all in one
            plain.with_name(old).unlink(missing_ok=True)
    return target


def show_box(tool, group) -> None:
    """The placement tool in hand shows the box ``group`` takes up. By itself it draws the first 2,000 edges of the model: one
    with more looked as if part of it were missing."""
    if group is None or getattr(tool, "_group", None) is not group or not hasattr(tool, "_bbox_segments"):
        return                                           # (another tool, or an IngeTrazo that does it another way)
    try:
        tool._segments = tool._bbox_segments(group) or tool._segments
    except Exception:  # noqa: BLE001 - only how it looks on the way
        pass


#: IKEA's word (the same in every store) -> IFC class; anything else is furniture.
IFC = {**dict.fromkeys(("floor lamps", "table and work lamps", "ceiling lamps", "wall lamps", "decorative lighting",
                        "integrated lighting"), "IfcLightFixture"),
       **dict.fromkeys(("fridges and freezers", "ovens", "microwave ovens", "dishwashers", "fans"), "IfcElectricAppliance"),
       "sink and wash basins": "IfcSanitaryTerminal", "taps": "IfcValve"}


def tag_bim(group, product: Product) -> str:
    """The piece as an object of the model's BIM data (the BIM panel, the takeoff, the IFC) -> its class."""
    from core import bim
    cls = IFC.get(product.sort, "IfcFurniture")
    if cls not in bim.IFC_CLASSES:                  # an older IngeTrazo
        cls = "IfcBuildingElementProxy"
    bim.tag_group(group, cls, _bim_name(product.data()))
    return cls


def _bim_name(data: dict) -> str:
    item = str(data.get("item") or "")
    return " ".join(str(t) for t in (data.get("name"), data.get("kind"), f"{item[:3]}.{item[3:6]}.{item[6:]}") if t)


def alive(scene, groups) -> list:
    """Those of ``groups`` still in the drawing and free to be changed."""
    from core.purge import iter_groups
    here = {id(g) for g in iter_groups(scene.groups)}
    return [g for g in groups if id(g) in here and not getattr(g, "locked", False)
            and g is not getattr(scene, "edit_group", None)]


def _foot(group):
    """The middle of its base, in the component's own axes: where two models of one piece coincide (their origins do not)."""
    from PySide6.QtGui import QMatrix4x4
    from core.group import placement_points
    pose = group.xform
    try:
        group.xform = QMatrix4x4()
        points = placement_points(group)
    finally:
        group.xform = pose
    if not len(points):
        return None
    low, high = points.min(axis=0), points.max(axis=0)
    return (low[0] + high[0]) / 2, (low[1] + high[1]) / 2, low[2]


def dress(app, groups, file: Path, product: Product, key: str) -> int:
    """``groups`` become ``product`` (the same piece in another fabric or colour) where they stand, in one undo step -> how
    many did. Each keeps its place, turn, scale, layer and BIM class."""
    from PySide6.QtGui import QMatrix4x4
    from core.history import ReplaceComponentCommand
    from core.insert import import_document_as_component, source_path
    from core.scene import Scene
    from formats import igz

    class Dress(ReplaceComponentCommand):
        def do(self, scene) -> None:
            before = [(g.xform, getattr(g, "source", None), g.ifc, product_of(g, key) or {}, _foot(g)) for g in self.targets]
            super().do(scene)
            self._poses = [b[:2] for b in before]
            new = _foot(self.source)
            for g, (pose, _source, ifc, data, old) in zip(self.targets, before):
                if old is not None and new is not None:
                    g.xform = QMatrix4x4(pose)
                    g.xform.translate(*(float(a - b) for a, b in zip(old, new)))
                g.source = self.source.source                   # (Reload reads this fabric, not the one before)
                if not isinstance(ifc, dict):
                    g.ifc = ifc                                 # the user took it out of the BIM data
                elif ifc.get("name") == _bim_name(data):
                    g.ifc = {**ifc, "name": self.source.ifc["name"]}
                else:
                    g.ifc = dict(ifc)                           # named by hand

        def undo(self, scene) -> None:
            super().undo(scene)
            for g, (pose, source) in zip(self.targets, self._poses):
                g.xform, g.source = pose, source

    loaded = Scene()
    igz.load_into(loaded, file)
    source = import_document_as_component(app.scene, loaded, file.stem)
    if source is None:
        return 0
    if source.xform is None:
        source.xform, source.component = QMatrix4x4(), True
    source.source = source_path(file)
    source.ext = {key: product.data()}
    tag_bim(source, product)
    command = Dress(groups, source)
    if command.targets:
        app.viewport.history.execute(command)
        app.viewport.notify_scene_changed()
    return len(command.targets)


def classify(scene, group, product: Product, key: str) -> str:
    """The piece on the layer of its category, inside the folder «Furniture» of the Layers panel -> the layer's name ("" when
    that layer is hidden or locked: as IngeTrazo does, nothing new is put out of sight)."""
    from core import layers as L
    from .texts import tr
    folder = tr("Furniture")
    name = product.category[0] if product.category else folder
    group.ext = {**(getattr(group, "ext", None) or {}), key: product.data()}

    def ours(layer) -> bool:                                    # in the folder, or with our pieces if it was moved
        return layer.folder == folder or any(product_of(g, key) and L.layer_of(g) == layer.name for g in scene.groups)

    layer = scene.layer(name)
    if layer is not None and not ours(layer) and name != folder:    # a layer of the drawing's own with the same name
        name = f"{folder} - {name}"
        layer = scene.layer(name)
    if layer is None:
        layer = L.Layer(name)
        scene.layers.append(layer)
        L.move_to_folder(scene, [name], folder)
    if not layer.visible or layer.locked:
        return ""
    L.assign_layer(group, name)
    return name


def product_of(group, key: str) -> dict | None:
    data = (getattr(group, "ext", None) or {}).get(key)
    return data if isinstance(data, dict) and data.get("item") else None


def outliner_kind(group, key: str) -> dict | None:
    data = product_of(group, key)
    if data is None:
        return None
    from .texts import tr
    item = str(data["item"])
    props = [(tr("Article"), f"{item[:3]}.{item[3:6]}.{item[6:]}")]
    props += [(tr(label), str(data[k])) for label, k in (("Product", "kind"), ("Fabric or colour", "design"),
                                                           ("Size", "size")) if data.get(k)]
    if isinstance(data.get("category"), (list, tuple)) and data["category"]:
        props.append((tr("Category"), " ▸ ".join(str(c) for c in data["category"])))
    return {"type": "IKEA", "props": props}
