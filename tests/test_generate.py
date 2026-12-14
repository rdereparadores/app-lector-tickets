import random

import pytest

from tickets.generate import FONT_DIR, FONTS, generate, make_ticket, money, render, split_tax
from tickets.schema import to_canonical_json
from tickets.validate import flags_for

needs_fonts = pytest.mark.skipif(
    not all((FONT_DIR / name).exists() for pair in FONTS for name in pair),
    reason="faltan las fuentes monoespaciadas de Windows",
)


def tickets(count=300):
    return [make_ticket(random.Random(f"test-{number}")) for number in range(count)]


def case(ticket, prefix):
    return next(c.split(":")[1] for c in ticket.cases if c.startswith(prefix + ":"))


def printed(ticket):
    return "\n".join([text for text, _ in ticket.header] + ticket.body)


def test_money_escribe_importes_como_en_espana():
    assert money(1250) == "12,50"
    assert money(5) == "0,05"
    assert money(-630) == "-6,30"


def test_split_tax_separa_base_y_cuota():
    assert split_tax(1000, 10) == (909, 91)
    assert sum(split_tax(2835, 10)) == 2835


def test_el_mismo_numero_da_el_mismo_ticket():
    first = make_ticket(random.Random("ticket-7"))
    second = make_ticket(random.Random("ticket-7"))
    assert first.body == second.body
    assert to_canonical_json(first.receipt) == to_canonical_json(second.receipt)


def test_las_lineas_caben_en_el_ancho_del_papel():
    for ticket in tickets():
        assert all(len(line) <= ticket.width for line in ticket.body)


def test_las_etiquetas_cuadran():
    for ticket in tickets():
        codes = {code for code, _ in flags_for(ticket.receipt)}
        assert not codes & {"suma", "linea", "impuesto"}


def test_la_base_imponible_sola_no_es_tax():
    found = [t for t in tickets() if case(t, "tax") == "solo_base"]
    assert found
    for ticket in found:
        assert ticket.receipt.tax is None
        assert "base" in printed(ticket).lower()


def test_sin_importe_de_impuestos_tax_es_nulo():
    for ticket in tickets():
        if case(ticket, "tax") in ("nada", "porcentaje"):
            assert ticket.receipt.tax is None
        if case(ticket, "tax") in ("tabla", "en_linea", "solo_cuota"):
            # Con dos tipos de IVA la etiqueta es la suma de las cuotas impresas.
            assert 0 < ticket.receipt.tax < ticket.receipt.total


def test_el_descuento_global_va_en_discount_y_no_en_items():
    found = [t for t in tickets() if any(c.startswith("discount:") for c in t.cases)]
    assert found
    for ticket in found:
        receipt = ticket.receipt
        lines = round(sum(item.total for item in receipt.items) * 100)
        assert receipt.discount > 0
        assert lines - round(receipt.discount * 100) == round(receipt.total * 100)


def test_las_sublineas_sin_precio_no_son_items():
    found = [t for t in tickets() if "items:sublineas" in t.cases]
    assert found
    for ticket in found:
        assert all(item.total is not None for item in ticket.receipt.items)
        # Hay más filas impresas entre los separadores que productos en la etiqueta.
        names = {item.name for item in ticket.receipt.items}
        assert not names & {"SIN COMPLEMENTO", "SALSA BARBACOA", "sin cebolla", "MASA FINA"}


def test_entregado_y_cambio_no_son_items_y_son_efectivo():
    found = [t for t in tickets() if "pago:entregado" in t.cases]
    assert found
    for ticket in found:
        assert ticket.receipt.payment_method == "cash"
        assert not any(
            "ntreg" in item.name or "ENTREG" in item.name for item in ticket.receipt.items
        )


def test_la_localidad_no_entra_en_merchant():
    found = [t for t in tickets() if case(t, "merchant") == "ciudad"]
    assert found
    for ticket in found:
        big = ticket.header[0][0]
        assert big.startswith(ticket.receipt.merchant)
        assert big != ticket.receipt.merchant


def test_la_palabra_generica_pequena_se_quita_y_la_igual_se_conserva():
    for ticket in tickets():
        kind = case(ticket, "merchant")
        if kind == "generica_pequena":
            assert ticket.header[0][1] == "small"
            assert ticket.header[0][0] not in ticket.receipt.merchant.split()
            assert ticket.header[1][0] == ticket.receipt.merchant
        if kind == "generica_igual":
            assert ticket.header[0] == (ticket.receipt.merchant, "big")


def test_la_moneda_solo_se_anota_si_se_imprime():
    for ticket in tickets():
        text = printed(ticket)
        shown = "€" in text or "EUR" in text or "Euros" in text
        assert (ticket.receipt.currency == "EUR") == shown


@needs_fonts
def test_render_da_una_imagen_rgb_con_el_papel_dentro():
    rng = random.Random("ticket-3")
    image = render(make_ticket(rng), rng)
    assert image.mode == "RGB"
    assert min(image.size) > 300


@needs_fonts
def test_generate_escribe_imagenes_y_etiquetas(tmp_path):
    rows = generate(3, tmp_path)
    assert [row["image"] for row in rows] == ["gen-0001.jpg", "gen-0002.jpg", "gen-0003.jpg"]
    assert all((tmp_path / row["image"]).exists() for row in rows)
    assert len((tmp_path / "labels.jsonl").read_text(encoding="utf-8").splitlines()) == 3
