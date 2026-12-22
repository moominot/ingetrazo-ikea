# SPDX-License-Identifier: GPL-3.0-or-later
"""The tab: a search, the products that have a 3D model, and the button that places the chosen one."""
from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QRect, QSettings, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMessageBox, QSizePolicy, QStyle, QStyledItemDelegate,
                               QStyleOptionViewItem, QToolButton, QVBoxLayout, QWidget)

from . import icons, place, service, wheel_guard
from .header_tools import HeaderTools
from .service import Catalogue, IkeaError, Product
from .texts import tr
from .ui import Card, CentredButton, flat_style
from .work import Workers

_log = logging.getLogger(__name__)
PRODUCT, PICTURE, READY, PLACE = (Qt.UserRole + n for n in range(4))     # (READY: it is known to have a model; PLACE: in
# IKEA's answer)
PAGE, MOST = 24, 96
REGION_KEY, SORT_KEY = "ikea_models/region", "ikea_models/sort"
#: name -> (words, key of a product and its place in IKEA's answer)
SORTS = {"relevance": ("By relevance", lambda p, n: n),
         "name": ("By name", lambda p, n: (p.name.casefold(), p.kind.casefold(), n)),
         "cheap": ("Cheapest first", lambda p, n: (p.price is None, p.price or 0, n)),
         "dear": ("Dearest first", lambda p, n: (p.price is None, -(p.price or 0), n))}


def cache_folder() -> Path:
    from core.texture import texture_cache_root
    return texture_cache_root().parent / "ikea-models"


def _button(text: str, icon: str, tip: str, height: int, size: int) -> CentredButton:
    b = CentredButton()
    b.setText(text)
    b.setIcon(icons.icon(icon))
    b.setIconSize(QSize(size, size))
    b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
    b.setToolTip(tip)
    b.setFixedHeight(height)
    b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    return b


def _slim(box: QComboBox) -> None:
    """As wide as the panel, never the other way round, however long its words."""
    box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    box.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
    box.setMinimumWidth(80)


class _Row(QStyledItemDelegate):
    """Picture at the left; name (bold), what it is and its size at the right."""
    SIDE, GAP = 60, 6

    def sizeHint(self, _option, _index) -> QSize:            # noqa: N802 (Qt)
        return QSize(120, self.SIDE + 2 * self.GAP)

    def paint(self, p, option, index) -> None:
        o = QStyleOptionViewItem(option)
        o.text = ""
        option.widget.style().drawControl(QStyle.CE_ItemViewItem, o, p, option.widget)
        product, picture = index.data(PRODUCT), index.data(PICTURE)
        box = QRect(option.rect.x() + self.GAP, option.rect.y() + self.GAP, self.SIDE, self.SIDE)
        p.save()
        p.fillRect(box, Qt.white)                            # (IKEA's pictures have a white ground)
        if picture is not None:
            size = picture.size().scaled(box.size(), Qt.KeepAspectRatio)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawPixmap(QRect(box.x() + (box.width() - size.width()) // 2, box.y() + (box.height() - size.height()) // 2,
                               size.width(), size.height()), picture)
        chosen = bool(option.state & QStyle.State_Selected)
        p.setPen(option.palette.color(QPalette.HighlightedText if chosen else QPalette.Text))
        x = box.right() + 10
        width = option.rect.right() - x - 6
        lines = [t for t in (product.name, ", ".join(t for t in (product.kind, product.design) if t), "  ·  ".join(s for s in (product.size, product.cost) if s)) if t]
        step = option.fontMetrics.height() + 2
        y = option.rect.y() + (option.rect.height() - step * len(lines)) // 2
        for n, text in enumerate(lines):
            font = p.font()
            font.setBold(n == 0)
            p.setFont(font)
            p.drawText(QRect(x, y + n * step, width, step), Qt.AlignVCenter | Qt.AlignLeft,
                       p.fontMetrics().elidedText(text, Qt.ElideRight, width))
        p.restore()


class IkeaPanel(QWidget):
    def __init__(self, app, cache: Path | None = None, get=service.fetch, persist: bool = True,
                 embedded: bool = False) -> None:
        """``embedded``: inside the Library's window, whose margins and header are not ours."""
        super().__init__()
        self.app, self._get, self._persist = app, get, persist
        self._cache = Path(cache) if cache else cache_folder()
        self.workers = Workers(self)
        self._round = 0                           # each search has its number: late answers of another are dropped
        self._size, self._total, self._left = PAGE, 0, 0
        self._text, self._busy = "", False
        self._known: set[str] = set()             # the articles listed so far
        self.bring_up = lambda: None              # (setup gives the one that shows this tab)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(*(0, 2, 0, 0) if embedded else (6, 8, 6, 6))
        lay.setSpacing(8)

        self.help = QToolButton()
        self.help.setIcon(icons.icon("help"))
        self.help.setIconSize(QSize(18, 18))
        self.help.setAutoRaise(True)
        self.help.setToolTip(tr("What this is, and whose the models are"))
        self.help.clicked.connect(self._show_help)
        self.header = None if embedded else HeaderTools(self, [self.help])
        if self.header is not None:
            lay.addWidget(self.header.own_row)

        top = QWidget()
        top.setStyleSheet(flat_style())
        row = QHBoxLayout(top)
        row.setContentsMargins(0, 0, 0, 0)
        self.field = QLineEdit()
        self.field.setPlaceholderText(tr("Name or article number"))
        self.field.setToolTip(tr("For instance «kallax», «chair» or 802.758.87"))
        self.field.returnPressed.connect(self.search)
        self.go = QToolButton()
        self.go.setIcon(icons.icon("search"))
        self.go.setIconSize(QSize(18, 18))
        self.go.setFixedSize(32, 28)
        self.go.setToolTip(tr("Search"))
        self.go.clicked.connect(self.search)
        row.addWidget(self.field, 1)
        row.addWidget(self.go)
        if embedded:
            row.addWidget(self.help)
        lay.addWidget(top)

        self.store = Card(tr("Store"), "store" if persist else "", icon="store", kind="column")
        self.region = QComboBox()
        _slim(self.region)
        self.region.setToolTip(tr("The country and language of the catalogue searched"))
        for code, name in service.REGIONS:
            self.region.addItem(name, code)
        at = self.region.findData(str(QSettings().value(REGION_KEY, "") or "")) if persist else -1
        if at < 0:
            from . import texts
            at = self.region.findData(service.default_region(str(texts.LANGUAGE())))
        self.region.setCurrentIndex(at)
        self.region.currentIndexChanged.connect(self._region_changed)
        self.store.body_layout.addWidget(self.region)
        if not persist or QSettings().value("ikea_models/fold_store") is None:
            self.store.set_open(False)            # chosen once: folded from the start
        lay.addWidget(self.store)

        self.narrow = Card(tr("Filter and sort"), "filter" if persist else "", icon="filter", kind="column")
        self.category, self.sort = QComboBox(), QComboBox()
        for box in (self.category, self.sort):
            _slim(box)
            self.narrow.body_layout.addWidget(box)
        self.category.setToolTip(tr("Show only the products of one category, of those found"))
        self.category.currentIndexChanged.connect(self._category_changed)
        self.sort.setToolTip(tr("The order of the list"))
        for name, (words, _key) in SORTS.items():
            self.sort.addItem(tr(words), name)
        at = self.sort.findData(str(QSettings().value(SORT_KEY, "") or "")) if persist else 0
        self.sort.setCurrentIndex(max(at, 0))
        self.sort.currentIndexChanged.connect(self._sort_changed)
        self._paths: list[tuple[str, ...]] = []   # what each line of the box of categories stands for
        self._path: tuple[str, ...] = ()          # the one chosen; () is all of them
        lay.addWidget(self.narrow)

        self.list = QListWidget()
        self.list.setItemDelegate(_Row(self.list))
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setMinimumSize(120, 160)
        self.list.currentItemChanged.connect(lambda *_: self._from_list())
        self.list.itemClicked.connect(lambda *_: self._from_list())
        self.list.itemDoubleClicked.connect(lambda *_: self.insert())
        lay.addWidget(self.list, 1)

        self.look = Card(tr("Fabric or colour"), "look" if persist else "", icon="fabric", kind="column")
        self.whose = QLabel()
        self.whose.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.whose.setWordWrap(True)
        self.finish = QComboBox()
        _slim(self.finish)
        self.finish.setToolTip(tr("The same piece in another fabric or colour; only those with a 3D model are listed"))
        self.finish.activated.connect(self._finish_picked)
        self.look.body_layout.addWidget(self.whose)
        self.look.body_layout.addWidget(self.finish)
        lay.addWidget(self.look)
        self._pieces: list = []                   # the pieces of the drawing the box is about; [] = the product of the list
        self._aimed = ""                          # the article of the list it is about
        self._asked = 0                           # as _round, for the box
        self._at = -1                             # the line of the box that holds now
        self._seen = None                         # the selection of the drawing, as last looked at
        self._looked_up: dict[tuple[str, str], Product] = {}
        self._watch = QTimer(self)                # (IngeTrazo does not tell extensions of a selection)
        self._watch.setInterval(300)
        self._watch.timeout.connect(self._from_drawing)

        foot = QWidget()
        foot.setStyleSheet(flat_style())
        col = QVBoxLayout(foot)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(6)
        second = QHBoxLayout()
        second.setSpacing(6)
        self.more = _button(tr("More"), "more", tr("Look for more products"), 28, 18)
        self.more.clicked.connect(self.search_more)
        self.web = _button(tr("Web"), "web", tr("Open the product's page at ikea.com"), 28, 18)
        self.web.clicked.connect(lambda: self._open_page(self._chosen()))
        second.addWidget(self.more, 1)
        second.addWidget(self.web, 1)
        col.addLayout(second)
        self.place = _button(tr("Insert"), "insert",
                             tr("Download the model and place it with a click (or double-click the product)"), 42, 22)
        self.place.clicked.connect(self.insert)
        col.addWidget(self.place)
        lay.addWidget(foot)

        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        lay.addWidget(self.message)
        self._say(tr("Models © Inter IKEA Systems B.V.; unofficial extension."))
        self._fill_categories()
        self._aim()
        self._refresh()
        wheel_guard.watch(self)

    # -- state ----------------------------------------------------------------------------------
    def _say(self, text: str) -> None:
        self.message.setText(text)

    def _chosen(self) -> Product | None:
        item = self.list.currentItem()
        return item.data(PRODUCT) if item is not None and not item.isHidden() else None

    def _refresh(self) -> None:
        product = self._chosen()
        self.place.setEnabled(product is not None and not self._busy)
        self.web.setEnabled(product is not None and bool(product.page))
        self.finish.setEnabled(self.finish.count() > 1 and not self._busy)
        self.more.setEnabled(bool(self._text) and self._size < min(self._total, MOST) and self._left == 0)

    def _catalogue(self) -> Catalogue:
        return Catalogue(self._cache, self.region.currentData(), self._get)

    def _region_changed(self, _index: int) -> None:
        if self._persist:
            QSettings().setValue(REGION_KEY, self.region.currentData())
        if self._text:
            self._start(self._text, PAGE)

    # -- filter and order ---------------------------------------------------------------------------
    def _items(self) -> list[QListWidgetItem]:
        return [self.list.item(n) for n in range(self.list.count())]

    def _fits(self, item: QListWidgetItem) -> bool:
        """The chosen path is a category, or a category and the narrowest one of the product."""
        mine = item.data(PRODUCT).category
        return not self._path or self._path in (mine[:1], mine[:1] + mine[-1:])

    def _show(self, item: QListWidgetItem) -> None:
        item.setHidden(not (item.data(READY) and self._fits(item)))

    def _fill_categories(self) -> None:
        """The categories of what was found, each with how many, and the narrower ones under it."""
        count: dict[tuple[str, ...], int] = {}
        for item in self._items():
            path = item.data(PRODUCT).category
            if item.data(READY) and path:
                count[path[:1]] = count.get(path[:1], 0) + 1
                if len(path) > 1:
                    narrow = (path[0], path[-1])
                    count[narrow] = count.get(narrow, 0) + 1
        self._paths = [(), *sorted(count, key=lambda p: tuple(t.casefold() for t in p))]
        if self._path not in self._paths:
            self._path = ()
        self.category.blockSignals(True)
        self.category.clear()
        self.category.addItem(tr("All categories"))
        for path in self._paths[1:]:
            self.category.addItem(f"{'      ' * (len(path) - 1)}{path[-1]} ({count[path]})")
        self.category.setCurrentIndex(self._paths.index(self._path))
        self.category.blockSignals(False)
        self.category.setEnabled(len(self._paths) > 1)

    def _category_changed(self, index: int) -> None:
        self._path = self._paths[index] if 0 <= index < len(self._paths) else ()
        for item in self._items():
            self._show(item)
        self._counted()

    def _sort_changed(self, _index: int) -> None:
        if self._persist:
            QSettings().setValue(SORT_KEY, self.sort.currentData())
        self._order()

    def _order(self) -> None:
        key = SORTS[self.sort.currentData()][1]
        items = sorted(self._items(), key=lambda i: key(i.data(PRODUCT), i.data(PLACE)))
        for n, item in enumerate(items):
            item.setData(Qt.DisplayRole, n)       # (never painted: it is what Qt sorts by)
        self.list.sortItems()

    # -- searching --------------------------------------------------------------------------------
    def search(self) -> None:
        text = self.field.text().strip()
        if text:
            self._start(text, PAGE)

    def search_more(self) -> None:
        self._start(self._text, min(self._size + PAGE, MOST))

    def _start(self, text: str, size: int) -> None:
        self._round += 1
        self._text, self._size, self._left = text, size, 1
        self.workers.forget_waiting()
        if size == PAGE:
            self.list.clear()
            self._known.clear()
            self._path, self._total = (), 0
            self._fill_categories()
        self._say(tr("Searching…"))
        self._refresh()
        now, catalogue = self._round, self._catalogue()
        self.workers.run(lambda: catalogue.search(text, size), lambda found: self._found(now, catalogue, found),
                         lambda exc: self._search_failed(now, exc), urgent=True)

    def _search_failed(self, now: int, exc: Exception) -> None:
        if now == self._round:
            self._left = 0
            self._say(self._why(exc))
            self._refresh()

    def _found(self, now: int, catalogue: Catalogue, found) -> None:
        if now != self._round:
            return
        products, self._total = found
        fresh = []
        for product in products:
            if product.item in self._known:
                continue
            self._known.add(product.item)
            item = QListWidgetItem()
            self._set_product(item, product)
            item.setData(PLACE, self.list.count())
            self.list.addItem(item)
            item.setHidden(True)                  # until it is known to have a model
            fresh.append(item)
        self._order()
        self._left = len(fresh)
        for item in fresh:
            self._ask(now, catalogue, item)
        self._counted()

    @staticmethod
    def _set_product(item: QListWidgetItem, product: Product) -> None:
        item.setData(PRODUCT, product)
        item.setData(Qt.AccessibleTextRole, ", ".join(t for t in (product.name, product.kind, product.design) if t))
        item.setToolTip("\n".join(t for t in (product.about, " ▸ ".join(product.category), product.number()) if t))

    def _ask(self, now: int, catalogue: Catalogue, item: QListWidgetItem) -> None:
        product = item.data(PRODUCT)

        def known(has: bool) -> None:
            if now != self._round:
                return
            self._left -= 1
            if has:
                item.setData(READY, True)
                self._show(item)
                if product.image:
                    self.workers.run(lambda: catalogue.picture(product), shown, lambda exc: None)
            self._counted()

        def shown(path: Path) -> None:
            if now == self._round:
                picture = QPixmap(str(path))
                if not picture.isNull():
                    item.setData(PICTURE, picture)

        def failed(exc: Exception) -> None:
            if now != self._round:
                return
            if getattr(exc, "kind", "") == "offline":
                self._round += 1                  # no use asking for the rest
                self.workers.forget_waiting()
                self._left = 0
                self._say(self._why(exc))
                self._refresh()
            else:
                known(False)

        self.workers.run(lambda: catalogue.has_model(product.item), known, failed)

    def _counted(self) -> None:
        items = self._items()
        count, shown = len(items), sum(bool(i.data(READY)) for i in items)
        if not self._left:
            self._fill_categories()
        if self._left:
            self._say(tr("Looking for 3D models…"))
        elif shown and self._path:
            self._say(tr("{n} in this category, of {m} with a 3D model.").format(
                n=sum(not i.isHidden() for i in items), m=shown))
        elif shown:
            self._say(tr("{n} with a 3D model, of {m} looked at.").format(n=shown, m=count))
        elif count:
            self._say(tr("None of the {m} products looked at has a 3D model.").format(m=count))
        else:
            self._say(tr("Nothing found."))
        self._refresh()

    # -- fabric or colour -------------------------------------------------------------------------
    def showEvent(self, event) -> None:                      # noqa: N802 (Qt)
        super().showEvent(event)
        self._watch.start()

    def hideEvent(self, event) -> None:                      # noqa: N802 (Qt)
        super().hideEvent(event)
        self._watch.stop()

    def _selected(self) -> list:
        """Our pieces among what is selected in the drawing."""
        chosen = getattr(getattr(self.app, "scene", None), "selection", None) or ()
        if len(chosen) > 200:
            return []
        return [g for g in chosen if place.product_of(g, self.app.key)]

    def _stamp(self, pieces: list):
        return id(getattr(self.app, "scene", None)), {id(g): place.product_of(g, self.app.key)["item"] for g in pieces}

    def _from_drawing(self) -> None:
        pieces = self._selected()
        seen = self._stamp(pieces)
        if seen == self._seen or self._busy:
            return
        self._seen = seen
        if pieces or self._pieces:
            self._pieces = pieces
            self._aim()

    def _from_list(self) -> None:
        product = self._chosen()
        if product is not None and (self._pieces or product.item != self._aimed) or product is None and not self._pieces:
            self._pieces = []
            self._aim()
        self._refresh()

    def _fill_finish(self, lines, at: int = -1) -> None:
        self._at = at
        self.finish.clear()
        for item, name in lines:
            self.finish.addItem(name, item)
        self.finish.setCurrentIndex(at)
        self._refresh()

    def _aim(self) -> None:
        """The box is about the pieces selected in the drawing or, without any, the product chosen in the list."""
        self._asked += 1
        now, self._aimed = self._asked, ""
        if not self._pieces:
            product = self._chosen()
            self._aimed = product.item if product is not None else ""
            if product is None:
                self.whose.setText(tr("Choose a product of the list, or a piece of the drawing."))
                self._fill_finish([])
            else:
                self._offer(now, self._catalogue(), product, {product.item})
            return
        pieces = [place.product_of(g, self.app.key) for g in self._pieces]
        first, items = pieces[0], {str(p["item"]) for p in pieces}
        self._headline(str(first.get("name") or ""))
        region = str(first.get("region") or "")
        if region not in dict(service.REGIONS):
            region = self.region.currentData()
        catalogue, item = Catalogue(self._cache, region, self._get), str(first["item"])
        known = self._looked_up.get((region, item))
        if known is not None:
            self._offer(now, catalogue, known, items)
            return
        self._fill_finish([("", tr("Looking…"))], 0)

        def found(product: Product) -> None:
            self._looked_up[region, item] = product
            if now == self._asked:
                self._offer(now, catalogue, product, items)

        def failed(exc: Exception) -> None:
            if now == self._asked:
                self._fill_finish([("", tr("Only this one"))], 0)
                if getattr(exc, "kind", "") != "nomodel":
                    self._say(self._why(exc))

        self.workers.run(lambda: catalogue.product(item), found, failed, urgent=True)

    def _headline(self, name: str, finish: str = "") -> None:
        words = tr("In the drawing: {name}") if self._pieces else tr("To insert: {name}")
        many = f" × {len(self._pieces)}" if len(self._pieces) > 1 else ""
        self.whose.setText(words.format(name=name + many) + (f"  ·  {finish}" if finish else ""))

    def _offer(self, now: int, catalogue: Catalogue, product: Product, items: set[str]) -> None:
        """The looks of ``product`` that have a model; ``items`` are the articles it has now."""
        self._headline(product.name, product.finish)
        if not items <= {product.item, *(i for i, _name in product.finishes)}:
            self.whose.setText(tr("In the drawing: different pieces"))
            self._fill_finish([])
            return
        if not product.finishes:
            self._fill_finish([(product.item, product.design or tr("Only this one"))], 0)
            return
        self._fill_finish([("", tr("Looking…"))], 0)
        left, have = len(product.finishes), set(items)

        def ask(item: str) -> bool:
            return now == self._asked and catalogue.has_model(item)       # (not asked when it no longer matters)

        def told(item: str, has: bool) -> None:
            nonlocal left
            left -= 1
            if has:
                have.add(item)
            if left == 0 and now == self._asked:
                lines = [line for line in product.finishes if line[0] in have]
                at = [n for n, line in enumerate(lines) if line[0] in items]
                self._fill_finish(lines, at[0] if len(at) == 1 else -1)

        for item, _name in product.finishes:
            self.workers.run(lambda i=item: ask(i), lambda has, i=item: told(i, has), lambda exc, i=item: told(i, False),
                             urgent=True)

    def _finish_picked(self, at: int) -> None:
        item, name = str(self.finish.itemData(at) or ""), self.finish.itemText(at)
        if not item or at == self._at or self._busy:
            return
        self._busy = True
        self._refresh()
        if self._pieces:
            self._dress(item, name, at)
        else:
            self._swap(item, name, at)

    def _not_picked(self, exc: Exception) -> None:
        self.finish.setCurrentIndex(self._at)
        self._insert_failed(exc)

    def _swap(self, item: str, name: str, at: int) -> None:
        """The product of the list becomes the same one in another fabric: its picture, its price, what Insert places."""
        now, asked, catalogue, line = self._round, self._asked, self._catalogue(), self.list.currentItem()

        def job():
            product = catalogue.product(item)
            try:
                return product, catalogue.picture(product) if product.image else None
            except IkeaError:
                return product, None

        def found(answer) -> None:
            self._busy = False
            if now == self._round:                # (else the list is another, and the line is gone)
                product, picture = answer
                self._set_product(line, product)
                picture = QPixmap(str(picture)) if picture else QPixmap()
                line.setData(PICTURE, None if picture.isNull() else picture)
                if asked == self._asked:
                    self._at, self._aimed = at, product.item
                self._say(tr("«{name}»: {finish}. Article {number}.").format(name=product.name, finish=name,
                                                                             number=product.number()))
            self._refresh()

        self.workers.run(job, found, self._not_picked, urgent=True)

    def _dress(self, item: str, name: str, at: int) -> None:
        """The pieces of the drawing, in another fabric where they stand."""
        pieces, scene = list(self._pieces), self.app.scene
        region = str(place.product_of(pieces[0], self.app.key).get("region") or "")
        catalogue = Catalogue(self._cache, region if region in dict(service.REGIONS) else self.region.currentData(), self._get)
        self._say(tr("Downloading «{name}»…").format(name=name))

        def job():
            return catalogue.product(item), place.to_plain(catalogue.model(item))

        def found(answer) -> None:
            product, path = answer
            try:
                here = place.alive(scene, pieces) if scene is self.app.scene else []
                done = place.dress(self.app, here, place.build(path, product, self.app.key), product,
                                   self.app.key) if here else 0
            except Exception as exc:  # noqa: BLE001 - told in the panel
                self._not_picked(exc)
                return
            self._busy = False
            if not done:
                self.finish.setCurrentIndex(self._at)
                self._say(tr("That piece can no longer be changed."))
            else:
                self._looked_up[catalogue.region, item] = product
                self._say(tr("Changed to {finish}.").format(finish=name) if done == 1
                          else tr("{n} changed to {finish}.").format(n=done, finish=name))
                if done == len(pieces) and self._stamp(self._selected()) == self._stamp(pieces):
                    self._at, self._seen = at, self._stamp(pieces)          # the box says so already
                else:
                    self._seen = None
            self._refresh()

        self.workers.run(job, found, self._not_picked, urgent=True)

    # -- placing ----------------------------------------------------------------------------------
    def insert(self) -> None:
        product = self._chosen()
        if product is None or self._busy:
            return
        self._busy = True
        self._say(tr("Downloading «{name}»…").format(name=product.name))
        self._refresh()
        catalogue = self._catalogue()
        self.workers.run(lambda: place.to_plain(catalogue.model(product.item)),
                         lambda path: self._downloaded(product, path), self._insert_failed, urgent=True)

    def _downloaded(self, product: Product, path: Path) -> None:
        try:
            placed = self.app.import_igz(place.build(path, product, self.app.key))
            layer = ""
            if placed is not None:
                place.show_box(getattr(getattr(self.app, "viewport", None), "active_tool", None), placed)
                layer = place.classify(self.app.scene, placed, product, self.app.key)
                place.tag_bim(placed, product)
        except Exception as exc:  # noqa: BLE001 - told in the panel
            self._insert_failed(exc)
            return
        self._busy = False
        if placed is None:
            self._say(tr("The model is empty."))
        elif layer:
            self._say(tr("Click where «{name}» goes; Esc to cancel. Layer: {layer}.").format(name=product.name, layer=layer))
        else:
            self._say(tr("Click where «{name}» goes; Esc to cancel.").format(name=product.name))
        self._refresh()

    def _insert_failed(self, exc: Exception) -> None:
        self._busy = False
        self._say(self._why(exc))
        self._refresh()

    def _why(self, exc: Exception) -> str:
        kind = getattr(exc, "kind", "")
        if kind == "offline":
            return tr("ikea.com does not answer. Is there a connection?")
        if kind == "nomodel":
            return tr("IKEA has no 3D model of this product.")
        _log.warning("IKEA Models", exc_info=exc)
        if isinstance(exc, IkeaError):
            return tr("IKEA's service has changed or refused the request ({why}).").format(why=exc)
        return tr("The model could not be opened: {why}").format(why=exc)

    # -- the rest ---------------------------------------------------------------------------------
    def _open_page(self, product: Product | None) -> None:
        if product is not None and service.allowed(product.page):
            QDesktopServices.openUrl(QUrl(product.page))

    def context_menu(self, menu, selection) -> None:
        pieces = [g for g in selection if place.product_of(g, self.app.key)]
        if pieces and len(pieces) == len(selection):
            menu.addAction(icons.icon("fabric"), tr("Change the fabric or colour…"), self._open_look)
        if len(selection) != 1:
            return
        page = str((place.product_of(selection[0], self.app.key) or {}).get("page") or "")
        if service.allowed(page):                 # (the drawing may come from anybody)
            menu.addAction(icons.icon("web"), tr("See it at ikea.com"),
                           lambda: QTimer.singleShot(0, lambda: QDesktopServices.openUrl(QUrl(page))))

    def _open_look(self) -> None:
        self.bring_up()
        self.look.set_open(True)
        self._seen = None                         # also when the list was looked at since
        self._from_drawing()

    def _show_help(self) -> None:
        QMessageBox.information(self, tr("IKEA Models"), tr(HELP))


HELP = ("<b>IKEA Models</b> searches IKEA's catalogue and places its 3D models in the drawing, at their real size. Only "
        "products with a 3D model are listed. The model comes as a component: copies share one mesh. Each piece goes on the "
        "layer of its category, inside the folder <b>Furniture</b> of the Layers panel.<br><br>"
        "<b>Fabric or colour</b> changes the product chosen in the list or, with pieces of the drawing selected, those pieces "
        "where they stand. Each one is another model: changes made to its materials are lost.<br><br>"
        "It is <b>not an official IKEA extension</b>. The models, pictures and names belong to Inter IKEA Systems B.V., and "
        "IKEA's terms of use do not allow reproducing or distributing them without its written consent. Check them before "
        "using a model in paid work or sharing a drawing that has one.")
