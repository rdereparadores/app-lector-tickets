import random

from PIL import Image, ImageChops, ImageDraw

from tickets.augment import apply, copies_for, sample, seed_for, train_rows


def ticket() -> Image.Image:
    image = Image.new("RGB", (300, 500), (120, 90, 60))
    draw = ImageDraw.Draw(image)
    draw.rectangle((40, 40, 260, 460), fill=(250, 250, 250))
    for y in range(80, 420, 30):
        draw.line((60, y, 240, y), fill=(20, 20, 20), width=3)
    return image


def test_la_copia_conserva_tamano_y_modo_y_cambia_los_pixeles():
    original = ticket()
    copy = apply(original, sample(random.Random(1)))
    assert copy.size == original.size
    assert copy.mode == "RGB"
    assert ImageChops.difference(copy, original).getbbox() is not None


def test_no_modifica_la_original():
    original = ticket()
    before = original.copy()
    apply(original, sample(random.Random(1)))
    assert ImageChops.difference(original, before).getbbox() is None


def test_la_misma_semilla_da_la_misma_copia():
    seed = seed_for("grupo/foto.png", 2)
    assert seed == seed_for("grupo/foto.png", 2)
    assert seed != seed_for("grupo/foto.png", 3)
    first = apply(ticket(), sample(random.Random(seed)))
    second = apply(ticket(), sample(random.Random(seed)))
    assert ImageChops.difference(first, second).getbbox() is None


def test_los_parametros_se_quedan_en_rangos_suaves():
    for seed in range(200):
        params = sample(random.Random(seed))
        assert abs(params.angle) <= 4
        assert all(0 <= corner <= 0.03 for corner in params.corners)
        assert 0.85 <= params.brightness <= 1.12
        assert params.shadow <= 0.25
        assert params.blur <= 0.6
        assert 70 <= params.quality <= 92


def test_el_papel_sigue_claro_y_la_tinta_oscura():
    # Con la peor combinación de luz, el texto debe seguir contrastando.
    for seed in range(30):
        copy = apply(ticket(), sample(random.Random(seed))).convert("L")
        ink, paper = copy.crop((100, 150, 200, 350)).getextrema()
        assert paper - ink > 100


def test_los_grupos_grandes_reciben_menos_copias():
    assert copies_for("muestra-01") < copies_for("muestra-externa-09")


def test_solo_se_aumenta_train(tmp_path):
    csv_path = tmp_path / "splits.csv"
    csv_path.write_text(
        "path,group,source,split\na.png,g1,original,train\nb.png,g2,original,test\n"
        "c.png,g2,gemini,test_synth\nd.png,g3,chatgpt,val\n",
        encoding="utf-8",
    )
    assert [row["path"] for row in train_rows(csv_path)] == ["a.png"]
