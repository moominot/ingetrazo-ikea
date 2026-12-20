# SPDX-License-Identifier: GPL-3.0-or-later
"""The extension's words: English in the code, Catalan and Spanish here."""
from __future__ import annotations

LANGUAGE = lambda: "en"  # noqa: E731 - setup() points it at IngeTrazo's

#: English -> (Catalan, Spanish)
_TABLE = {
    "IKEA Models": ("Models d'IKEA", "Modelos de IKEA"),
    "IKEA Models…": ("Models d'IKEA…", "Modelos de IKEA…"),
    "Search IKEA's catalogue and place its 3D models in the drawing.": (
        "Cerca al catàleg d'IKEA i col·loca els seus models 3D al dibuix.",
        "Busca en el catálogo de IKEA y coloca sus modelos 3D en el dibujo."),
    "What this is, and whose the models are": ("Què és això i de qui són els models",
                                               "Qué es esto y de quién son los modelos"),
    "Name or article number": ("Nom o número d'article", "Nombre o número de artículo"),
    "For instance «kallax», «chair» or 802.758.87": ("Per exemple «kallax», «cadira» o 802.758.87",
                                                     "Por ejemplo «kallax», «silla» o 802.758.87"),
    "Search": ("Cerca", "Buscar"),
    "Store": ("Botiga", "Tienda"),
    "The country and language of the catalogue searched": ("El país i la llengua del catàleg on es cerca",
                                                           "El país y el idioma del catálogo en que se busca"),
    "More": ("Més", "Más"),
    "Look for more products": ("Cerca més productes", "Busca más productos"),
    "Web": ("Web", "Web"),
    "Open the product's page at ikea.com": ("Obre la pàgina del producte a ikea.com",
                                            "Abre la página del producto en ikea.com"),
    "Insert": ("Insereix", "Insertar"),
    "Download the model and place it with a click (or double-click the product)": (
        "Descarrega el model i col·loca'l amb un clic (o fes doble clic al producte)",
        "Descarga el modelo y colócalo con un clic (o haz doble clic en el producto)"),
    "Models © Inter IKEA Systems B.V.; unofficial extension.": (
        "Models © Inter IKEA Systems B.V.; extensió no oficial.",
        "Modelos © Inter IKEA Systems B.V.; extensión no oficial."),
    "Searching…": ("S'està cercant…", "Buscando…"),
    "Looking for 3D models…": ("S'estan buscant models 3D…", "Buscando modelos 3D…"),
    "{n} with a 3D model, of {m} looked at.": ("{n} amb model 3D, de {m} mirats.", "{n} con modelo 3D, de {m} mirados."),
    "None of the {m} products looked at has a 3D model.": ("Cap dels {m} productes mirats té model 3D.",
                                                           "Ninguno de los {m} productos mirados tiene modelo 3D."),
    "Nothing found.": ("No s'ha trobat res.", "No se ha encontrado nada."),
    "Downloading «{name}»…": ("S'està descarregant «{name}»…", "Descargando «{name}»…"),
    "Click where «{name}» goes; Esc to cancel.": ("Clica on va «{name}»; Esc per cancel·lar.",
                                                  "Haz clic donde va «{name}»; Esc para cancelar."),
    "The model is empty.": ("El model és buit.", "El modelo está vacío."),
    "ikea.com does not answer. Is there a connection?": ("ikea.com no respon. Hi ha connexió?",
                                                         "ikea.com no responde. ¿Hay conexión?"),
    "IKEA has no 3D model of this product.": ("IKEA no té cap model 3D d'aquest producte.",
                                              "IKEA no tiene ningún modelo 3D de este producto."),
    "IKEA's service has changed or refused the request ({why}).": (
        "El servei d'IKEA ha canviat o ha rebutjat la petició ({why}).",
        "El servicio de IKEA ha cambiado o ha rechazado la petición ({why})."),
    "The model could not be opened: {why}": ("No s'ha pogut obrir el model: {why}", "No se ha podido abrir el modelo: {why}"),
    "See it at ikea.com": ("Mira'l a ikea.com", "Verlo en ikea.com"),
    "Article": ("Article", "Artículo"),
    "Fabric or colour": ("Teixit o color", "Tejido o color"),
    "The same piece in another fabric or colour; only those with a 3D model are listed": (
        "El mateix moble amb un altre teixit o color; només hi surten els que tenen model 3D",
        "El mismo mueble con otro tejido o color; solo salen los que tienen modelo 3D"),
    "Choose a product of the list, or a piece of the drawing.": (
        "Tria un producte de la llista o un moble del dibuix.", "Elige un producto de la lista o un mueble del dibujo."),
    "To insert: {name}": ("Per inserir: {name}", "Para insertar: {name}"),
    "In the drawing: {name}": ("Al dibuix: {name}", "En el dibujo: {name}"),
    "In the drawing: different pieces": ("Al dibuix: mobles diferents", "En el dibujo: muebles distintos"),
    "Only this one": ("Només aquest", "Solo este"),
    "Looking…": ("Buscant…", "Buscando…"),
    "«{name}»: {finish}. Article {number}.": ("«{name}»: {finish}. Article {number}.",
                                              "«{name}»: {finish}. Artículo {number}."),
    "{n} changed to {finish}.": ("{n} canviats a {finish}.", "{n} cambiados a {finish}."),
    "Changed to {finish}.": ("Canviat a {finish}.", "Cambiado a {finish}."),
    "That piece can no longer be changed.": ("Aquest moble ja no es pot canviar.", "Ese mueble ya no se puede cambiar."),
    "Change the fabric or colour…": ("Canvia el teixit o el color…", "Cambiar el tejido o el color…"),
    "Furniture": ("Mobiliari", "Mobiliario"),
    "Category": ("Categoria", "Categoría"),
    "Filter and sort": ("Filtra i ordena", "Filtrar y ordenar"),
    "All categories": ("Totes les categories", "Todas las categorías"),
    "Show only the products of one category, of those found": (
        "Mostra només els productes d'una categoria, dels que s'han trobat",
        "Muestra solo los productos de una categoría, de los encontrados"),
    "The order of the list": ("L'ordre de la llista", "El orden de la lista"),
    "By relevance": ("Per rellevància", "Por relevancia"),
    "By name": ("Per nom", "Por nombre"),
    "Cheapest first": ("Primer els més barats", "Primero los más baratos"),
    "Dearest first": ("Primer els més cars", "Primero los más caros"),
    "{n} in this category, of {m} with a 3D model.": ("{n} d'aquesta categoria, de {m} amb model 3D.",
                                                      "{n} de esta categoría, de {m} con modelo 3D."),
    "Click where «{name}» goes; Esc to cancel. Layer: {layer}.": (
        "Clica on va «{name}»; Esc per cancel·lar. Capa: {layer}.",
        "Haz clic donde va «{name}»; Esc para cancelar. Capa: {layer}."),
    "Product": ("Producte", "Producto"),
    "Size": ("Mida", "Medida"),
    "Click the title to fold or unfold this group": ("Clica el títol per plegar o desplegar aquest grup",
                                                     "Haz clic en el título para plegar o desplegar este grupo"),
    "<b>IKEA Models</b> searches IKEA's catalogue and places its 3D models in the drawing, at their real size. Only "
    "products with a 3D model are listed. The model comes as a component: copies share one mesh. Each piece goes on the "
    "layer of its category, inside the folder <b>Furniture</b> of the Layers panel.<br><br>"
    "<b>Fabric or colour</b> changes the product chosen in the list or, with pieces of the drawing selected, those pieces "
    "where they stand. Each one is another model: changes made to its materials are lost.<br><br>"
    "It is <b>not an official IKEA extension</b>. The models, pictures and names belong to Inter IKEA Systems B.V., and "
    "IKEA's terms of use do not allow reproducing or distributing them without its written consent. Check them before "
    "using a model in paid work or sharing a drawing that has one.": (
        "<b>Models d'IKEA</b> cerca al catàleg d'IKEA i col·loca els seus models 3D al dibuix, a mida real. Només surten "
        "els productes que tenen model 3D. El model arriba com a component: les còpies comparteixen una sola malla. "
        "Cada moble va a la capa de la seva categoria, dins la carpeta <b>Mobiliari</b> del panell de capes.<br><br>"
        "<b>Teixit o color</b> canvia el producte triat a la llista o, si hi ha mobles del dibuix seleccionats, aquests "
        "mobles al seu lloc. Cada un és un altre model: els canvis fets als seus materials es perden.<br><br>"
        "<b>No és una extensió oficial d'IKEA</b>. Els models, les imatges i els noms són d'Inter IKEA Systems B.V., i les "
        "condicions d'ús d'IKEA no permeten reproduir-los ni distribuir-los sense el seu consentiment escrit. Consulta-les "
        "abans de fer servir un model en una feina cobrada o de compartir un dibuix que en tingui.",
        "<b>Modelos de IKEA</b> busca en el catálogo de IKEA y coloca sus modelos 3D en el dibujo, a tamaño real. Solo "
        "salen los productos que tienen modelo 3D. El modelo llega como componente: las copias comparten una sola "
        "malla. Cada mueble va a la capa de su categoría, dentro de la carpeta <b>Mobiliario</b> del panel de capas."
        "<br><br><b>Tejido o color</b> cambia el producto elegido en la lista o, si hay muebles del dibujo seleccionados, "
        "esos muebles en su sitio. Cada uno es otro modelo: los cambios hechos en sus materiales se pierden."
        "<br><br><b>No es una extensión oficial de IKEA</b>. Los modelos, las imágenes y los nombres son de Inter "
        "IKEA Systems B.V., y las condiciones de uso de IKEA no permiten reproducirlos ni distribuirlos sin su "
        "consentimiento escrito. Consúltalas antes de usar un modelo en un trabajo cobrado o de compartir un dibujo que "
        "tenga alguno."),
    "Before you start": ("Abans de començar", "Antes de empezar"),
    "I understand and want to go on": ("Ho entenc i vull continuar", "Lo entiendo y quiero continuar"),
    "Accept": ("Accepta", "Aceptar"),
    "Terms of use of {owner}": ("Condicions d'ús de {owner}", "Condiciones de uso de {owner}"),
    "This module is not official and has no relation with {owner}. It includes no model: each user downloads them "
    "directly from {owner}, under its terms of use. The models and the trade marks belong to their owners.<br><br>"
    "You are responsible for complying with those terms, also if you share a drawing that has one of the models."
    "<br><br>The module is offered without any warranty and may stop working.": (
        "Aquest mòdul no és oficial ni té cap relació amb {owner}. No inclou cap model: cada usuari els baixa directament "
        "de {owner}, sota les seves condicions d'ús. Els models i les marques són dels seus propietaris.<br><br>"
        "Ets responsable de complir aquestes condicions, també si comparteixes un dibuix que en contingui.<br><br>"
        "El mòdul s'ofereix sense cap garantia i pot deixar de funcionar.",
        "Este módulo no es oficial ni tiene ninguna relación con {owner}. No incluye ningún modelo: cada usuario los "
        "descarga directamente de {owner}, bajo sus condiciones de uso. Los modelos y las marcas son de sus "
        "propietarios.<br><br>Eres responsable de cumplir esas condiciones, también si compartes un dibujo que "
        "contenga alguno.<br><br>El módulo se ofrece sin ninguna garantía y puede dejar de funcionar."),
}


def tr(text: str) -> str:
    entry = _TABLE.get(text)
    lang = str(LANGUAGE() or "en").lower()
    if entry is None or lang[:2] not in ("ca", "es"):
        return text
    return entry[0] if lang.startswith("ca") else entry[1]
