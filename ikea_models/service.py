# SPDX-License-Identifier: GPL-3.0-or-later
"""IKEA's web services, as its own site uses them: search, whether a product has a 3D model, and the model. They are not
a published API and may change or close at any time. Pure Python (no Qt); every call blocks, so call it from a worker.

One request per thing the user asks for, kept on disk afterwards: there is no bulk download here, on purpose."""
from __future__ import annotations

import json
import os
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path

SEARCH = "https://sik.search.blue.cdtapps.com/{region}/search-result-page"
MODELS = "https://web-api.ikea.com/{region}/rotera/data/model/{item}/"
CLIENT_ID = "4863e7d2-1428-4324-890b-ae5dede24fc6"      # the public id ikea.com's own pages send
HOSTS = ("ikea.com", "sik.search.blue.cdtapps.com")     # nothing is fetched from anywhere else
MAX_BYTES = 80 * 1024 * 1024
TIMEOUT = 20

#: (country/language as ikea.com writes it, name)
REGIONS = [
    ("es/ca", "Espanya · Català"), ("es/es", "España · Español"), ("es/en", "Spain · English"),
    ("pt/pt", "Portugal · Português"), ("fr/fr", "France · Français"), ("it/it", "Italia · Italiano"),
    ("de/de", "Deutschland · Deutsch"), ("at/de", "Österreich · Deutsch"), ("ch/de", "Schweiz · Deutsch"),
    ("nl/nl", "Nederland · Nederlands"), ("be/fr", "Belgique · Français"), ("gb/en", "United Kingdom · English"),
    ("ie/en", "Ireland · English"), ("us/en", "United States · English"), ("ca/en", "Canada · English"),
    ("se/sv", "Sverige · Svenska"), ("dk/da", "Danmark · Dansk"), ("no/no", "Norge · Norsk"),
    ("fi/fi", "Suomi · Suomi"), ("pl/pl", "Polska · Polski"),
]


class IkeaError(Exception):
    """``kind``: "offline" (no answer), "http" (a refusal), "answer" (not what was expected), "nomodel"."""

    def __init__(self, kind: str, detail: str = ""):
        super().__init__(detail or kind)
        self.kind = kind


@dataclass(frozen=True)
class Product:
    item: str
    name: str
    kind: str = ""
    size: str = ""
    about: str = ""
    image: str = ""
    page: str = ""
    region: str = ""
    category: tuple[str, ...] = ()               # from the widest to the narrowest, in the store's language
    price: float | None = None
    cost: str = ""                               # the price as the store writes it
    sort: str = ""                               # IKEA's own word for what it is, in English in every store

    design: str = ""                             # its fabric or colour, as the store writes it
    finish: str = ""                             # what the store lets one choose: «Cover», «Colour»
    finishes: tuple[tuple[str, str], ...] = ()   # (article, its fabric or colour): this one among them; () = only this

    def number(self) -> str:
        return f"{self.item[:3]}.{self.item[3:6]}.{self.item[6:]}"

    def data(self) -> dict:
        """What is kept in the drawing with the component."""
        return {k: v for k, v in asdict(self).items() if k in ("item", "name", "kind", "size", "page", "region", "category", "design")
                and v}


def _category(row: dict) -> tuple[str, ...]:
    path = row.get("categoryPath")
    names = [str(c.get("name") or "").strip() for c in path if isinstance(c, dict)] if isinstance(path, list) else []
    return tuple(n for n in names if n)


def _price(row: dict) -> tuple[float | None, str]:
    price = row.get("salesPrice")
    if not isinstance(price, dict) or not isinstance(price.get("numeral"), (int, float)):
        return None, ""
    now = price.get("current") if isinstance(price.get("current"), dict) else {}
    part = lambda key: str(now.get(key) or "")                                                      # noqa: E731
    text = part("wholeNumber") + (part("separator") + part("decimals") if part("decimals") else "")
    return float(price["numeral"]), " ".join(t for t in (part("prefix").strip(), text, part("suffix").strip()) if t)


#: IKEA's names (the same in every store) of what changes the look of a piece and not the piece; the rest (size, mattress,
#: depth, the chair of a set…) stays as it is.
FINISHES = {"cover", "colour", "front", "shell", "frame", "underframe", "legs"}


def _finishes(row: dict, item: str) -> tuple[str, tuple[tuple[str, str], ...]]:
    """(what can be chosen, the articles that are this same piece with another look)."""
    group = row.get("gprDescription")
    axes = group.get("variations") if isinstance(group, dict) else None
    labels, names, same = [], {}, None
    for axis in axes if isinstance(axes, list) else []:
        if not isinstance(axis, dict) or not isinstance(axis.get("values"), list):
            continue
        kind = str(axis.get("id") or "").lower()
        look = kind in FINISHES or kind.endswith(" colour")
        if look:
            labels.append(str(axis.get("name") or ""))
        for value in axis["values"]:
            if not isinstance(value, dict) or not isinstance(value.get("products"), list):
                continue
            items = [str(i) for i in value["products"] if re.fullmatch(r"\d{8}", str(i))]
            if look:
                for i in items:
                    names.setdefault(i, []).append(str(value.get("name") or "").strip())
            elif item in items:
                same = set(items) if same is None else same & set(items)
    found = tuple((i, " / ".join(t for t in n if t not in ("", "-")) or i) for i, n in names.items()
                  if same is None or i in same)
    if len(found) < 2 or item not in names:
        return "", ()
    return " / ".join(t for t in labels if t), found


def default_region(language: str) -> str:
    language = (language or "en").lower()[:2]
    for region, _name in REGIONS:
        if region.endswith("/" + language) and language != "en":
            return region
    return "gb/en"


def item_number(text: str) -> str | None:
    """«802.758.87» or «80275887» -> the bare number; None when it is not one."""
    bare = re.sub(r"[.\s]", "", text or "")
    return bare if re.fullmatch(r"\d{8}", bare) else None


def allowed(url: str) -> bool:
    parts = urllib.parse.urlsplit(url or "")
    host = (parts.hostname or "").lower()
    return parts.scheme == "https" and any(host == h or host.endswith("." + h) for h in HOSTS)


class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl):
            raise IkeaError("answer", "redirected elsewhere")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url: str) -> bytes:
    """The bytes at ``url`` (b"" for «no content»)."""
    if not allowed(url):
        raise IkeaError("answer", "unexpected address")
    from core.tls import https_context
    from core.version import USER_AGENT
    headers = {"User-Agent": USER_AGENT}
    if urllib.parse.urlsplit(url).hostname == "web-api.ikea.com":
        headers["X-Client-Id"] = CLIENT_ID
    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=https_context()), _Redirects())
    try:
        with opener.open(urllib.request.Request(url, headers=headers), timeout=TIMEOUT) as answer:
            data = answer.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise IkeaError("http", str(exc.code)) from exc
    except OSError as exc:                                   # URLError, timeouts, certificates
        raise IkeaError("offline", str(getattr(exc, "reason", exc))) from exc
    if len(data) > MAX_BYTES:
        raise IkeaError("answer", "too large")
    return data


def _json(data: bytes) -> dict:
    try:
        value = json.loads(data)
    except ValueError as exc:
        raise IkeaError("answer", "not JSON") from exc
    if not isinstance(value, dict):
        raise IkeaError("answer", "not an object")
    return value


class Catalogue:
    def __init__(self, cache: Path, region: str, get=fetch):
        self.cache, self.region, self._get = Path(cache), region, get

    # -- the cache ----------------------------------------------------------------------------
    def folder(self, item: str) -> Path:
        if not re.fullmatch(r"\d{8}", item):
            raise IkeaError("answer", "bad item number")
        return self.cache / item

    def _kept(self, path: Path, make) -> Path:
        if not path.is_file():
            data = make()
            path.parent.mkdir(parents=True, exist_ok=True)
            part = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.part")
            part.write_bytes(data)
            os.replace(part, path)
        return path

    # -- asking -------------------------------------------------------------------------------
    def search(self, text: str, size: int = 24) -> tuple[list[Product], int]:
        """(products, how many there are in all). An article number finds that one."""
        number = item_number(text)
        query = {"types": "PRODUCT", "q": number or text.strip(), "size": "1" if number else str(size), "c": "sr",
                 "v": "20210322"}
        if not number:
            query["autocorrect"] = "true"
        url = SEARCH.format(region=self.region) + "?" + urllib.parse.urlencode(query)
        try:
            main = _json(self._get(url))["searchResultPage"]["products"]["main"]
            rows = [row["product"] for row in main["items"] if "product" in row]
        except (KeyError, TypeError) as exc:
            raise IkeaError("answer", "search") from exc
        found, seen = [], set()
        for row in rows:
            item = str(row.get("itemNo") or "")
            if not re.fullmatch(r"\d{8}", item) or item in seen or not row.get("name"):
                continue
            seen.add(item)
            page = str(row.get("pipUrl") or "")
            found.append(Product(item, str(row["name"]), str(row.get("typeName") or ""),
                                 str(row.get("itemMeasureReferenceText") or ""), str(row.get("mainImageAlt") or ""),
                                 str(row.get("mainImageUrl") or ""), page if allowed(page) else "", self.region,
                                 _category(row), *_price(row), str(row.get("filterClass") or ""),
                                 str(row.get("validDesignText") or ""), *_finishes(row, item)))
        return found, int(main.get("max") or len(found))

    def product(self, item: str) -> Product:
        for found in self.search(item)[0]:
            if found.item == item:
                return found
        raise IkeaError("nomodel")                           # (no longer sold here)

    def _info(self, item: str) -> dict:
        """What IKEA says of the model, {} when there is none. (Its «exists» says yes to some it then does not give.)"""
        def ask() -> bytes:
            try:
                data = self._get(MODELS.format(region=self.region, item=item))
            except IkeaError as exc:
                if str(exc) != "404":
                    raise
                data = b""
            if data.strip():
                _json(data)                                  # (a page of error is not kept)
            return data.strip() or b"{}"
        return _json(self._kept(self.folder(item) / "model.json", ask).read_bytes())

    def has_model(self, item: str) -> bool:
        return bool(self._info(item).get("modelUrl"))

    def picture(self, product: Product) -> Path:
        address = product.image + ("&" if "?" in product.image else "?") + "f=xxs"     # the small one
        return self._kept(self.folder(product.item) / "picture.jpg", lambda: self._get(address))

    def model(self, item: str) -> Path:
        """The model as IKEA serves it (a GLB, usually with Draco meshes and WebP pictures)."""
        def download() -> bytes:
            address = self._info(item).get("modelUrl")
            if not address:
                raise IkeaError("nomodel")
            data = self._get(str(address))
            if data[:4] != b"glTF":
                raise IkeaError("answer", "not a GLB")
            return data
        return self._kept(self.folder(item) / "model.glb", download)
