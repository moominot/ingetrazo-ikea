# IKEA Models per a IngeTrazo

**Web de les extensions:** <https://moominot.github.io/extensions-ingetrazo/>

Extensió **no oficial** que cerca al catàleg d'IKEA i col·loca els seus models 3D al dibuix, a mida real. Inspirada en l'add-on [IKEA Browser](https://github.com/shish/blender-ikea-browser) de Shish per al Blender (GPL-3.0-or-later).

> **Descàrrec de responsabilitat.** Aquest mòdul no és oficial ni té cap relació amb IKEA. No inclou cap model: cada usuari els baixa directament d'IKEA, sota les seves condicions d'ús. Els models i les marques són dels seus propietaris. Ets responsable de complir aquestes condicions, també si comparteixes un dibuix que en contingui. El mòdul s'ofereix sense cap garantia i pot deixar de funcionar.

El primer cop surt aquest avís, i el mòdul no funciona fins que s'accepta.

## Com va

1. Obre la pestanya **Models d'IKEA** (menú Extensions).
2. Cerca per nom o número d'article. Només surten els productes que tenen model 3D.
3. **Insereix** (o doble clic) i clica on va. És un component, amb un sol pas de desfer.

**Amb la Biblioteca de Render Studio** (0.10.0 o posterior), el catàleg d'IKEA surt a la seva pestanya **Models**, a «On cercar ▸ En línia: IKEA», en lloc de tenir pestanya pròpia. Sense la Biblioteca, o amb una d'anterior, tot va a la pestanya de l'extensió.

Amb la targeta **Filtra i ordena** es pot mirar una sola categoria dels resultats i ordenar-los per rellevància, nom o preu.

Cada moble va a la **capa de la seva categoria** (per exemple «Sofàs i butaques»), dins la carpeta **Mobiliari** del panell de capes. Els noms de les categories són els d'IKEA, en la llengua de la botiga triada. Si la capa està amagada o bloquejada, el moble queda sense capa.

També entra com a **objecte BIM**: làmpades, electrodomèstics, piques i aixetes amb la seva classe IFC, i la resta com a `IfcFurniture`. Surt al panell BIM i a l'exportació IFC amb el nom, el tipus i el número d'article.

### Teixit o color

La targeta **Teixit o color** ensenya els altres teixits o colors del moble que tenen model 3D.

- Amb un producte triat a la llista, canvia el que s'inserirà.
- Amb mobles d'IKEA seleccionats al dibuix, els canvia al seu lloc: conserven la posició, el gir, la capa i la classe BIM, i es desfà d'un sol cop. També s'hi arriba amb el botó dret.

Cada teixit és un altre model d'IKEA: la forma pot variar uns centímetres i els canvis fets als materials es perden.

El país i la llengua es trien a la targeta **Botiga**. Amb el botó dret sobre el moble: **Mira'l a ikea.com**.

## Què cal

Només IngeTrazo i connexió: no cal el Blender. IKEA serveix els models comprimits amb Draco, que IngeTrazo no sap llegir, i l'extensió els descomprimeix ella mateixa (`ikea_models/draco.py`, adaptació a Python de [Draco](https://github.com/google/draco) de Google, Apache-2.0).

## Drets

Els models, les imatges i els noms són d'Inter IKEA Systems B.V. Les condicions d'ús d'IKEA (consultades per a Espanya el 20-12-2026) prohibeixen reproduir-los, distribuir-los o transformar-los sense consentiment escrit. Aquest repositori no en conté cap, i l'extensió només descarrega el que l'usuari demana. Els serveis web que fa servir no són una API pública: poden canviar o tancar-se.

## Proves

```bash
# fora del programa, sense xarxa
INGETRAZO_SRC=<codi d'IngeTrazo> QT_QPA_PLATFORM=offscreen python -m pytest tests -q
# dins d'un IngeTrazo aïllat, amb xarxa i una CÒPIA del model de mostra
INGETRAZO_SRC=<codi> IKEA_SAMPLE=<còpia.igz> python tests/isolated/launch.py tests/isolated/run_place.py <carpeta temporal>
```

Per a l'avís inicial: `NOTICE_ACCEPTED=0` i `tests/isolated/run_notice.py`.

Llicència: GPL-3.0-or-later.
