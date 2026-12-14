from collections import Counter

from tickets.splits import (
    SAME_MERCHANT,
    TEST_GROUPS,
    TRAIN_ONLY,
    VAL_GROUPS,
    assign,
    image_split,
    units,
)

GROUPS = [f"muestra-{n:02}" for n in range(1, 5)] + [
    f"muestra-externa-{n:02}" for n in range(1, 34)
]


def test_cada_grupo_tiene_una_sola_particion():
    split = assign(GROUPS)
    assert sorted(split) == sorted(GROUPS)
    counts = Counter(split.values())
    assert counts["test"] == TEST_GROUPS
    assert counts["val"] == VAL_GROUPS
    assert counts["train"] == len(GROUPS) - TEST_GROUPS - VAL_GROUPS


def test_el_reparto_es_reproducible_y_depende_de_la_semilla():
    assert assign(GROUPS) == assign(list(reversed(GROUPS)))
    assert assign(GROUPS, seed=1) != assign(GROUPS, seed=2)


def test_grupos_del_mismo_comercio_al_mismo_lado():
    for seed in range(50):
        split = assign(GROUPS, seed=seed)
        for unit in SAME_MERCHANT:
            assert len({split[group] for group in unit}) == 1


def test_grupos_grandes_siempre_en_train():
    for seed in range(50):
        split = assign(GROUPS, seed=seed)
        assert all(split[group] == "train" for group in TRAIN_ONLY)
        # Mercadona externo va con muestra-03.
        assert split["muestra-externa-01"] == "train"


def test_unidades_cubren_todos_los_grupos_sin_repetir():
    flat = [group for unit in units(GROUPS) for group in unit]
    assert sorted(flat) == sorted(GROUPS)


def test_en_test_solo_entran_originales():
    assert image_split("test", "original") == "test"
    assert image_split("test", "gemini") == "test_synth"
    assert image_split("train", "chatgpt") == "train"
    assert image_split("val", "original") == "val"
