"""Tickets dibujados por código para cubrir casos que ``train`` no enseña.

El análisis de errores (tarea 3.6) encontró fallos de criterio que se repiten
en todos los modelos afinados, porque ``train`` casi no tiene ejemplos:

- ``tax``: el modelo da la base imponible cuando no hay cuota impresa.
- ``discount``: ningún ticket de ``train`` lleva descuento global.
- Sublíneas sin precio (salsas de un menú, ``SIN COMPLEMENTO``) dadas como
  productos, igual que la fila ``Entregado``.
- ``merchant``: la localidad o una palabra genérica pequeña añadidas al nombre.

Este módulo inventa tickets que combinan esos casos y los dibuja con Pillow.
El texto impreso y la etiqueta salen del mismo sitio, así que la etiqueta
sigue la guía de anotación por construcción: no hay que leer la imagen.

Límites:

- Son dibujos, no fotos. Se les aplica el aumento de ``tickets.augment`` (giro,
  luz, sombra, desenfoque), pero se parecen menos a un ticket real que las
  variantes de ChatGPT y Gemini.
- Comercios, direcciones y NIF son inventados.
- Usa las fuentes monoespaciadas de Windows.

Todo es reproducible: cada ticket sale de su número.

Uso::

    uv run python -m tickets.generate

Escribe las imágenes en ``data/generated`` y sus etiquetas en
``data/generated/labels.jsonl`` (fuera de git). ``tickets.dataset`` las recoge
en ``dataset/train_gen.jsonl``.
"""

from __future__ import annotations

import datetime
import json
import os
import random
import sys
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from tickets import augment
from tickets.schema import Item, Receipt, to_canonical_json

OUT_DIR = Path("data/generated")
LABELS = "labels.jsonl"
COUNT = 120

FONT_DIR = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
# (normal, negrita) de cada familia monoespaciada.
FONTS = (
    ("consola.ttf", "consolab.ttf"),
    ("courbd.ttf", "courbd.ttf"),
    ("lucon.ttf", "lucon.ttf"),
    ("CascadiaMono.ttf", "CascadiaMono.ttf"),
)

CITIES = (
    "MADRID", "SEVILLA", "ZARAGOZA", "BILBAO", "VALLADOLID", "GIJÓN", "CÁCERES", "LOGROÑO",
    "ALBACETE", "PAMPLONA", "LEÓN", "CASTELLÓN", "HUELVA", "LUGO", "TERUEL", "GETAFE",
)  # fmt: skip
STREETS = (
    "C/ Mayor", "Avda. de la Constitución", "Plaza del Mercado", "C/ Real", "Paseo del Río",
    "C/ San Antón", "Avda. de Europa", "C/ Nueva", "Ronda de Poniente", "C/ del Carmen",
)  # fmt: skip
GOODBYES = (
    "GRACIAS POR SU VISITA", "Gracias por su compra", "LE ESPERAMOS DE NUEVO",
    "Conserve el ticket", "*** GRACIAS ***",
)  # fmt: skip

# Por sector: palabras genéricas, marcas inventadas, productos (nombre, céntimos),
# sublíneas sin precio y tipos de IVA.
SECTORS: dict[str, dict] = {
    "bar": {
        "generic": ("BAR", "CAFETERÍA", "CAFETERIA", "MESÓN", "TABERNA", "RESTAURANTE"),
        "brands": (
            "EL ALMENDRO",
            "LA PARADA",
            "LOS ARCOS",
            "EL CRUCE",
            "LA ALAMEDA",
            "Las Cuatro Esquinas",
            "EL MIRADOR",
            "La Tertulia",
        ),
        "products": (
            ("CAFE CON LECHE", 150),
            ("CAFE SOLO", 130),
            ("CORTADO", 140),
            ("CAÑA", 180),
            ("TINTO DE VERANO", 250),
            ("AGUA MINERAL 50CL", 160),
            ("REFRESCO", 220),
            ("TOSTADA TOMATE", 210),
            ("PINCHO TORTILLA", 240),
            ("BOCADILLO LOMO", 480),
            ("RACION CROQUETAS", 850),
            ("ENSALADA MIXTA", 720),
            ("MENU DEL DIA", 1250),
            ("PATATAS BRAVAS", 590),
            ("CALAMARES", 980),
            ("TARTA DE QUESO", 450),
            ("PAN Y SERVICIO", 120),
            ("COPA VINO RIOJA", 290),
            ("Zumo de naranja", 310),
            ("Media tostada aceite", 140),
        ),
        "subs": (
            "sin cebolla",
            "poco hecho",
            "con hielo",
            "SIN GLUTEN",
            "leche sin lactosa",
            "muy caliente",
            "para compartir",
        ),
        "rates": (10,),
    },
    "burger": {
        "generic": ("HAMBURGUESERÍA", "BURGER", "Restaurante"),
        "brands": (
            "LA BRASA ROJA",
            "DOBLE PAN",
            "BIG RANCH",
            "EL GRILL 66",
            "Smash Corner",
            "LA VAQUITA",
        ),
        "products": (
            ("MENU CLASICO", 890),
            ("MENU DOBLE QUESO", 1090),
            ("MENU POLLO CRUJIENTE", 950),
            ("MENU INFANTIL", 590),
            ("MENU GR BACON", 1150),
            ("HAMBURGUESA SIMPLE", 290),
            ("NUGGETS 9 UD", 520),
            ("PATATAS GRANDES", 310),
            ("REFRESCO GRANDE", 270),
            ("HELADO CARAMELO", 220),
            ("ALITAS 6 UD", 480),
            ("WRAP VEGETAL", 610),
            ("AROS DE CEBOLLA", 350),
            ("BATIDO FRESA", 390),
        ),
        "subs": (
            "PATATAS MEDIANAS",
            "PATATAS DELUXE",
            "REFRESCO COLA MED",
            "SALSA BARBACOA",
            "SALSA AGRIDULCE",
            "SIN COMPLEMENTO",
            "SIN PEPINILLO",
            "AGUA 50CL",
            "ZUMO MANZANA",
            "SALSA MOSTAZA",
            "SIN CEBOLLA",
            "EXTRA LECHUGA",
        ),
        "rates": (10,),
    },
    "pizza": {
        "generic": ("PIZZERÍA", "PIZZERIA", "TRATTORIA"),
        "brands": ("LA NONNA ROSA", "FORNO VIVO", "DA MARCELLO", "MASSA MADRE", "Il Campanile"),
        "products": (
            ("PIZZA MARGARITA", 950),
            ("PIZZA CUATRO QUESOS", 1190),
            ("PIZZA BARBACOA", 1250),
            ("PIZZA VEGETAL", 1090),
            ("LASAÑA BOLOÑESA", 1050),
            ("ENSALADA CAPRESE", 790),
            ("PAN DE AJO", 390),
            ("TIRAMISU", 520),
            ("CERVEZA 33CL", 280),
            ("AGUA CON GAS", 210),
            ("SUPL. MASA SIN GLUTEN", 150),
            ("PROVOLONE AL HORNO", 780),
        ),
        "subs": (
            "MASA FINA",
            "SIN CHAMPIÑON",
            "EXTRA ORÉGANO",
            "mitad y mitad",
            "BORDE RELLENO NO",
            "sin aceitunas",
            "para llevar",
        ),
        "rates": (10,),
    },
    "super": {
        "generic": ("SUPERMERCADOS", "ALIMENTACIÓN", "AUTOSERVICIO"),
        "brands": ("EL ZAGUÁN", "LA DESPENSA", "AHORRAMAX", "COVADONGA", "DIAGONAL", "La Alacena"),
        "products": (
            ("LECHE ENTERA 1L", 99),
            ("PAN DE MOLDE", 165),
            ("HUEVOS L 12 UD", 289),
            ("ACEITE OLIVA 1L", 849),
            ("TOMATE FRITO", 85),
            ("ARROZ REDONDO 1KG", 139),
            ("YOGUR NATURAL X4", 119),
            ("PLATANO CANARIAS", 214),
            ("DETERGENTE 30 LAV", 695),
            ("PAPEL HIGIENICO 12", 459),
            ("JAMON COCIDO", 325),
            ("QUESO TIERNO", 410),
            ("GALLETAS DESAYUNO", 135),
            ("CERVEZA LATA X6", 378),
            ("BOLSA PLASTICO", 15),
            ("ATUN CLARO PACK 3", 299),
            ("MANZANA GOLDEN", 187),
            ("CAFE MOLIDO 250G", 275),
        ),
        "subs": (),
        "rates": (4, 10, 21),
    },
    "panaderia": {
        "generic": ("PANADERÍA", "PANADERIA", "FORN", "PASTELERÍA", "HORNO"),
        "brands": (
            "LA ESPIGA",
            "SAN ROQUE",
            "EL OBRADOR",
            "MIGAS",
            "Dulce Trigo",
            "LA TAHONA VIEJA",
        ),
        "products": (
            ("BARRA DE PAN", 110),
            ("PAN INTEGRAL", 180),
            ("CROISSANT", 130),
            ("NAPOLITANA", 150),
            ("EMPANADA ATUN", 1250),
            ("PALMERA CHOCOLATE", 190),
            ("MAGDALENAS 6 UD", 320),
            ("TARTA MANZANA", 1490),
            ("ROSQUILLAS", 280),
            ("CAFE PARA LLEVAR", 140),
            ("Hogaza de centeno", 340),
            ("Ensaimada", 170),
        ),
        "subs": (),
        "rates": (4, 10),
    },
    "farmacia": {
        "generic": ("FARMACIA", "PARAFARMACIA"),
        "brands": ("SANTA LUCÍA", "DEL PARQUE", "PLAZA NUEVA", "LA SALUD", "CENTRAL"),
        "products": (
            ("PARACETAMOL 1G 40C", 250),
            ("IBUPROFENO 600 40C", 197),
            ("CREMA SOLAR SPF50", 1695),
            ("TIRITAS SURTIDAS", 345),
            ("TERMOMETRO DIGITAL", 890),
            ("SUERO ORAL 4 SOB", 610),
            ("PASTA DENTAL 75ML", 425),
            ("GEL HIDROALCOHOL", 290),
            ("VITAMINA C 20 COMP", 780),
            ("JARABE TOS 150ML", 715),
        ),
        "subs": (),
        "rates": (4, 21),
    },
}

TOTAL_WORDS = (
    "TOTAL",
    "Total",
    "TOTAL A PAGAR",
    "TOTAL COMPRA",
    "TOTAL Iva Incluido:",
    "IMPORTE TOTAL",
)
DISCOUNT_WORDS = (
    "DESCUENTO", "Descuento:", "DTO. CLIENTE", "PROMOCION", "CUPON DESCUENTO", "DTO. 10%",
    "BONIFICACION", "Dto. socio",
)  # fmt: skip


@dataclass
class Ticket:
    """Un ticket inventado: lo que se imprime y su etiqueta."""

    header: list[tuple[str, str]]  # (texto, tamaño): "big", "normal" o "small"
    body: list[str]  # líneas de ancho fijo
    width: int  # caracteres por línea
    receipt: Receipt
    cases: tuple[str, ...]  # casos de la guía que cubre


def money(cents: int) -> str:
    """Importe como se imprime en España: ``12,50``."""
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100},{abs(cents) % 100:02d}"


def split_tax(gross: int, rate: int) -> tuple[int, int]:
    """Base y cuota, en céntimos, de un importe con el IVA incluido."""
    base = round(gross * 100 / (100 + rate))
    return base, gross - base


def _row(left: str, right: str, width: int) -> str:
    if len(left) + len(right) + 1 > width:
        raise ValueError(f"No cabe en {width} caracteres: {left!r} {right!r}")
    return left + " " * (width - len(left) - len(right)) + right


def _merchant(rng: random.Random, sector: dict) -> tuple[list[tuple[str, str]], str, str]:
    """Cabecera del comercio: líneas, etiqueta y caso de la guía."""
    brand, generic, city = (
        rng.choice(sector["brands"]),
        rng.choice(sector["generic"]),
        rng.choice(CITIES),
    )
    if not brand.isupper():
        generic = generic.capitalize()
    kind = rng.choices(
        ("solo", "ciudad", "generica_pequena", "generica_igual", "razon_social", "razon_debajo"),
        weights=(15, 35, 20, 12, 8, 10),
    )[0]
    if kind == "solo":
        return [(brand, "big")], brand, kind
    if kind == "ciudad":
        # La ciudad tras la marca es un añadido: no entra en la etiqueta.
        text = rng.choice((f"{brand} - {city}", f"{brand} ({city})", f"{brand} {city}"))
        return [(text, "big")], brand, kind
    if kind == "generica_pequena":
        # Palabra genérica en letra claramente más pequeña: se quita.
        return [(generic, "small"), (brand, "big")], brand, kind
    if kind == "generica_igual":
        # Misma línea y mismo tamaño: forma parte del nombre.
        return [(f"{generic} {brand}", "big")], f"{generic} {brand}", kind
    legal = f"{generic} {brand}, {rng.choice(('S.L.', 'S.A.', 'S.L.U.'))}"
    if kind == "razon_social":
        # Solo hay razón social: se copia entera.
        return [(legal, "big")], legal, kind
    # Nombre comercial destacado y razón social debajo: manda el comercial.
    return [(brand, "big"), (legal, "normal")], brand, kind


def _date(rng: random.Random) -> tuple[str, datetime.date]:
    day = datetime.date(2019, 1, 1) + datetime.timedelta(days=rng.randrange(365 * 8))
    style = rng.choice(("%d/%m/%Y", "%d/%m/%y", "%d-%m-%Y", "%d.%m.%y", "%d/%m/%Y"))
    return day.strftime(style), day


def _tax_block(
    rng: random.Random, total: int, rates: tuple[int, ...], width: int
) -> tuple[list[str], int | None, str]:
    """Bloque de impuestos del pie: líneas, etiqueta en céntimos y caso."""
    kind = rng.choices(
        ("tabla", "en_linea", "solo_cuota", "solo_base", "porcentaje", "nada"),
        weights=(20, 14, 8, 33, 10, 15),
    )[0]
    if kind == "nada":
        return [], None, kind
    if kind == "porcentaje":
        # Porcentaje sin importe: null.
        return (
            [rng.choice(("IVA INCLUIDO", f"{rates[0]}% IVA incluido", "Impuestos incluidos"))],
            None,
            kind,
        )

    # Reparto del total entre uno o dos tipos de IVA.
    used = rng.sample(rates, k=min(len(rates), rng.choice((1, 1, 2))))
    if total < 200:
        used = used[:1]  # un importe tan pequeño no se reparte
    parts = [total]
    if len(used) == 2:
        cut = rng.randrange(total // 4, total * 3 // 4)
        parts = [cut, total - cut]
    rows = [(rate, *split_tax(part, rate)) for rate, part in zip(sorted(used), parts, strict=True)]
    cuota = sum(row[2] for row in rows)

    if kind == "solo_base":
        # Base imponible sin cuota impresa: la base no se anota y `tax` es null.
        style = rng.randrange(3)
        lines = []
        for rate, base, _ in rows:
            if style == 0:
                lines.append(f"Iva: {rate},00% Base: {money(base)}")
            elif style == 1:
                lines.append(_row(f"BASE IMPONIBLE {rate}%", money(base), width))
            else:
                lines.append(_row(f"Base imp. ({rate}% IVA incl.)", money(base), width))
        return lines, None, kind
    if kind == "solo_cuota":
        lines = [_row(f"IVA {rate}%", money(part), width) for rate, _, part in rows]
        return lines, cuota, kind
    if kind == "en_linea":
        lines = []
        for rate, base, part in rows:
            pair = [
                _row("Base imponible", money(base), width),
                _row(f"Cuota IVA {rate}%", money(part), width),
            ]
            lines += pair if rng.random() < 0.7 else pair[::-1]
        return lines, cuota, kind

    # Tabla con base y cuota. La columna de la cuota cambia de sitio y de nombre.
    cuota_first = rng.random() < 0.4
    names = rng.choice((("BASE", "CUOTA"), ("B.IMP", "IVA"), ("P Neto", "IVA"), ("Base", "Cuota")))
    heads = ["TIPO", names[1], names[0]] if cuota_first else ["TIPO", names[0], names[1]]
    column = width // 3
    lines = ["".join(f"{head:>{column}}" for head in heads)]
    for rate, base, part in rows:
        cells = (
            [f"{rate}%", money(part), money(base)]
            if cuota_first
            else [f"{rate}%", money(base), money(part)]
        )
        lines.append("".join(f"{cell:>{column}}" for cell in cells))
    if len(rows) > 1 and rng.random() < 0.5:
        base = sum(row[1] for row in rows)
        cells = (
            ["Suma", money(cuota), money(base)]
            if cuota_first
            else ["Suma", money(base), money(cuota)]
        )
        lines.append("".join(f"{cell:>{column}}" for cell in cells))
    return lines, cuota, kind


def make_ticket(rng: random.Random) -> Ticket:
    """Inventa un ticket y su etiqueta."""
    sector = SECTORS[
        rng.choice(("bar", "burger", "burger", "pizza", "super", "panaderia", "farmacia"))
    ]
    # La disposición de las líneas de producto fija el ancho mínimo del papel.
    layout = rng.choice(("qty_name_total", "name_qty_unit_total", "name_total", "two_lines"))
    width = 42 if layout == "name_qty_unit_total" else rng.choice((36, 40, 42))
    cases: list[str] = []

    header, merchant, case = _merchant(rng, sector)
    cases.append(f"merchant:{case}")
    header.append((f"{rng.choice(STREETS)}, {rng.randrange(1, 140)}", "normal"))
    header.append((f"{rng.randrange(1000, 52999):05d} {rng.choice(CITIES).capitalize()}", "normal"))
    if rng.random() < 0.8:
        header.append((f"NIF: {rng.choice('ABEF')}{rng.randrange(10**7, 10**8)}", "normal"))
    if rng.random() < 0.5:
        header.append((f"Tel. 9{rng.randrange(10**7, 10**8)}", "normal"))

    # Moneda: solo cuenta si se imprime.
    money_mark = rng.choice(("", "", " €", " EUR", "euros_total"))
    currency = "EUR" if money_mark else None
    suffix = money_mark if money_mark in (" €", " EUR") else ""

    body: list[str] = []
    rule = rng.choice(("-", "=", "- ", ".")) * width
    rule = rule[:width]
    date_text, date = _date(rng)
    hour, minute = rng.randrange(7, 24), rng.randrange(60)
    has_time = rng.random() < 0.9
    time_text = f"{hour:02d}:{minute:02d}" + (
        f":{rng.randrange(60):02d}" if rng.random() < 0.4 else ""
    )
    number = f"{rng.choice(('FACTURA SIMPLIFICADA', 'Ticket', 'Fra. simpl.', 'Nº'))} {rng.randrange(1000, 999999)}"
    if rng.random() < 0.5:
        body.append(number)
        body.append(_row(date_text, time_text if has_time else "", width))
    else:
        body.append(f"Fecha: {date_text}" + (f"  Hora: {time_text}" if has_time else ""))
        body.append(number)
    if rng.random() < 0.3:
        body.append(f"Mesa: {rng.randrange(1, 30)}   Camarero: {rng.randrange(1, 9)}")
    body.append(rule)

    # Líneas de producto, en una de cuatro disposiciones.
    if layout == "qty_name_total":
        body.append(_row("UD DESCRIPCION", "IMPORTE", width))
    elif layout == "name_qty_unit_total":
        body.append(_row("DESCRIPCION", " UD  PRECIO IMPORTE", width))
    products = rng.sample(sector["products"], k=min(len(sector["products"]), rng.randint(1, 9)))
    with_subs = bool(sector["subs"]) and rng.random() < 0.7
    items: list[Item] = []
    subtotal = 0
    for name, unit in products:
        qty = rng.choices((1, 2, 3, 4), weights=(70, 18, 8, 4))[0]
        line = qty * unit
        subtotal += line
        if layout == "qty_name_total":
            body.append(_row(f"{qty:>2} {name}", money(line) + suffix, width))
            items.append(Item(name=name, qty=qty, unit_price=None, total=line / 100))
        elif layout == "name_qty_unit_total":
            body.append(_row(name, f"{qty:>3} {money(unit):>7} {money(line):>7}", width))
            items.append(Item(name=name, qty=qty, unit_price=unit / 100, total=line / 100))
        elif layout == "name_total":
            line, subtotal = unit, subtotal - line + unit
            body.append(_row(name, money(line) + suffix, width))
            items.append(Item(name=name, qty=None, unit_price=None, total=line / 100))
        else:
            body.append(name)
            body.append(_row(f"   {qty} x {money(unit)}", money(line) + suffix, width))
            items.append(Item(name=name, qty=qty, unit_price=unit / 100, total=line / 100))
        if with_subs and rng.random() < 0.55:
            # Sublíneas sin importe: no son productos y no se anotan.
            for sub in rng.sample(sector["subs"], k=rng.randint(1, 3)):
                prefix = (
                    rng.choice(("   ", "   1 ", "    - ", "   + "))
                    if layout != "qty_name_total"
                    else rng.choice((" 1   ", "     ", " 1 - "))
                )
                body.append(prefix + sub)
            cases.append("items:sublineas")
    if rng.random() < 0.12 and subtotal > 500:
        # Descuento ligado a un producto: fila con importe negativo, es un item.
        cut = -rng.choice((50, 100, 120, 200))
        name = rng.choice(("DTO. PROMO", "DESCUENTO 2ª UNIDAD", "Oferta 3x2"))
        subtotal += cut
        body.append(
            _row(("   " if layout == "qty_name_total" else "") + name, money(cut) + suffix, width)
        )
        items.append(Item(name=name, qty=None, unit_price=None, total=cut / 100))
        cases.append("items:descuento_linea")
    body.append(rule)

    # Pie: descuento global, total, impuestos y pago.
    discount = None
    total = subtotal
    if rng.random() < 0.42 and subtotal > 400:
        cuts = [
            max(10, round(subtotal * rng.choice((5, 10, 15, 20)) / 100))
            for _ in range(rng.choice((1, 1, 1, 2)))
        ]
        if rng.random() < 0.3:
            cuts[0] = rng.choice((50, 100, 150, 200, 300))
        body.append(
            _row(rng.choice(("SUBTOTAL", "Subtotal", "SUMA")), money(subtotal) + suffix, width)
        )
        for cut, word in zip(cuts, rng.sample(DISCOUNT_WORDS, k=len(cuts)), strict=True):
            body.append(_row(word, rng.choice(("-", "- ")) + money(cut) + suffix, width))
        discount = sum(cuts)
        total = subtotal - discount
        cases.append("discount:global" if len(cuts) == 1 else "discount:suma")
    elif rng.random() < 0.25:
        body.append(_row("SUBTOTAL", money(subtotal) + suffix, width))

    tax_lines, tax, case = _tax_block(rng, total, sector["rates"], width)
    cases.append(f"tax:{case}")
    total_row = _row(
        rng.choice(TOTAL_WORDS),
        money(total) + (" Euros" if money_mark == "euros_total" else suffix),
        width,
    )
    tax_first = rng.random() < 0.45
    body += [*tax_lines, total_row] if tax_first else [total_row, *tax_lines]

    pay = rng.choices(
        ("nada", "efectivo", "entregado", "tarjeta", "tarjeta_entregado"),
        weights=(25, 20, 20, 25, 10),
    )[0]
    given = ((total // 500) + 1) * 500
    payment = None
    if pay == "efectivo":
        body += [
            _row(rng.choice(("EFECTIVO", "Contado")), money(given) + suffix, width),
            _row("CAMBIO", money(given - total) + suffix, width),
        ]
        payment = "cash"
    elif pay == "entregado":
        # Entregado y cambio sin medio nombrado: efectivo. No son productos.
        body += [
            _row(rng.choice(("Entregado", "ENTREGADO", "ENTREGA:")), money(given), width),
            _row(rng.choice(("Cambio", "CAMBIO", "A DEVOLVER")), money(given - total), width),
        ]
        payment = "cash"
        cases.append("pago:entregado")
    elif pay == "tarjeta":
        body.append(
            rng.choice(
                (
                    _row("TARJETA", money(total) + suffix, width),
                    f"VISA ************{rng.randrange(1000, 9999)}",
                    _row("TARJ. BANCARIA", money(total), width),
                )
            )
        )
        payment = "card"
    elif pay == "tarjeta_entregado":
        body += [
            _row("TARJETA", money(total), width),
            _row("Entregado", money(total), width),
            _row("Cambio", money(0), width),
        ]
        payment = "card"
    body.append(rule)
    footer = [(rng.choice(GOODBYES), "normal")]

    receipt = Receipt(
        merchant=merchant,
        date=date,
        time=f"{hour:02d}:{minute:02d}" if has_time else None,
        currency=currency,
        items=items,
        discount=None if discount is None else discount / 100,
        tip=None,
        tax=None if tax is None else tax / 100,
        total=total / 100,
        payment_method=payment,
    )
    return Ticket(
        header + [("", "normal")], body + [text for text, _ in footer], width, receipt, tuple(cases)
    )


def _font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / name), size)


def _background(rng: random.Random, size: tuple[int, int]) -> Image.Image:
    """Mesa de un color con manchas suaves."""
    grain = rng.choice((8, 24, 60))
    small = (max(2, size[0] // grain), max(2, size[1] // grain))
    noise = Image.frombytes("L", small, rng.randbytes(small[0] * small[1]))
    noise = noise.resize(size, Image.Resampling.BICUBIC)
    # Tonos apagados: madera, piedra, mantel. Un gris con un tinte leve.
    tone = rng.randrange(50, 190)
    base = [tone + rng.randrange(-30, 31) for _ in range(3)]
    dark = tuple(max(0, value - rng.randrange(15, 50)) for value in base)
    light = tuple(min(255, value + rng.randrange(15, 50)) for value in base)
    return ImageOps.colorize(noise, dark, light)


def render(ticket: Ticket, rng: random.Random) -> Image.Image:
    """Dibuja el ticket sobre una mesa y le aplica una «foto» de ``augment``."""
    regular, bold = rng.choice(FONTS)
    size = rng.randint(22, 27)
    font = _font(regular, size)
    char_width = font.getlength("0")
    line_height = round(size * rng.uniform(1.15, 1.4))
    pad = rng.randint(26, 50)
    paper_width = round(ticket.width * char_width) + 2 * pad
    sizes = {
        "big": round(size * rng.uniform(1.5, 2.0)),
        "normal": size,
        "small": round(size * 0.72),
    }

    # Cabecera centrada: cada línea con su tamaño; la grande se encoge si no cabe.
    head = []
    for text, kind in ticket.header:
        face, height = (bold if kind == "big" else regular), sizes[kind]
        while (
            kind == "big"
            and _font(face, height).getlength(text) > paper_width - 2 * pad
            and height > size + 2
        ):
            height -= 1
        head.append((text, _font(face, height), round(height * 1.25)))
    height = 2 * pad + sum(step for *_, step in head) + line_height * len(ticket.body)

    paper_tone = rng.randrange(232, 253)
    paper = Image.new(
        "RGB", (paper_width, height), (paper_tone, paper_tone, paper_tone - rng.randrange(0, 8))
    )
    draw = ImageDraw.Draw(paper)
    ink = (rng.randrange(20, 70),) * 3
    y = pad
    for text, face, step in head:
        draw.text(((paper_width - face.getlength(text)) / 2, y), text, font=face, fill=ink)
        y += step
    centered = len(ticket.body) - 1  # la despedida va centrada
    for index, text in enumerate(ticket.body):
        x = (paper_width - font.getlength(text)) / 2 if index == centered else pad
        draw.text((x, y), text, font=font, fill=ink)
        y += line_height

    margin_x, margin_y = (
        round(paper_width * rng.uniform(0.08, 0.2)),
        round(height * rng.uniform(0.04, 0.1)),
    )
    scene = _background(rng, (paper_width + 2 * margin_x, height + 2 * margin_y))
    scene.paste(paper, (margin_x, margin_y))
    return augment.apply(scene, augment.sample(rng))


def generate(count: int = COUNT, out_dir: Path = OUT_DIR) -> list[dict]:
    """Escribe ``count`` tickets y sus etiquetas. Devuelve las filas de etiquetas."""
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for number in range(1, count + 1):
        rng = random.Random(f"ticket-{number}")
        ticket = make_ticket(rng)
        name = f"gen-{number:04d}.jpg"
        render(ticket, rng).save(out_dir / name, quality=rng.randint(80, 92))
        rows.append(
            {
                "image": name,
                "cases": list(ticket.cases),
                "target": to_canonical_json(ticket.receipt),
            }
        )
    text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    (out_dir / LABELS).write_text(text, encoding="utf-8", newline="\n")
    return rows


def main() -> int:
    rows = generate()
    counts: dict[str, int] = {}
    for row in rows:
        for case in set(row["cases"]):
            counts[case] = counts.get(case, 0) + 1
    print(f"{len(rows)} tickets en {OUT_DIR.as_posix()}")
    for case, count in sorted(counts.items()):
        print(f"  {case}: {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
