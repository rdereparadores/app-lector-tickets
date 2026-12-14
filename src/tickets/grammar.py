"""Gramática GBNF del ticket: obliga al modelo a escribir JSON canónico.

Una gramática le dice a llama.cpp qué caracteres puede escribir el modelo en
cada momento. En cada paso se descartan los tokens que la romperían y se elige
entre los que quedan, así que la salida siempre se puede leer como ``Receipt``.

Esta gramática es estricta: solo admite el texto que produce
``to_canonical_json``, el mismo que el modelo vio al entrenar. Sin espacios,
claves en el orden del esquema, importes con dos decimales.

Se genera a partir del JSON Schema, para que no se desincronice de ``Receipt``::

    uv run python -m tickets.grammar
"""

from __future__ import annotations

import re
from pathlib import Path

from tickets.schema import json_schema

GRAMMAR_PATH = Path("schemas/receipt.gbnf")

# Reglas de los valores. Cada una describe una de las formas que escribe
# ``to_canonical_json``; las que dependen del esquema se añaden en ``build``.
VALUE_RULES = {
    # Texto JSON: cualquier carácter salvo comillas, barra invertida y controles,
    # o uno de los escapes que usa ``json.dumps``.
    "char": r"""[^"\\\x00-\x1F] | "\\" (["\\bfnrt] | "u" [0-9a-f]{4})""",
    "string": r'''"\"" char* "\""''',
    "name": r'''"\"" char+ "\""''',  # el nombre de un producto no puede estar vacío
    "date": r'''"\"" [0-9]{4} "-" ("0" [1-9] | "1" [0-2]) "-" ("0" [1-9] | [12] [0-9] | "3" [01]) "\""''',
    "time": r'''"\"" ([01] [0-9] | "2" [0-3]) ":" [0-5] [0-9] "\""''',
    "currency": r'''"\"" [A-Z]{3} "\""''',
    # Parte entera sin ceros a la izquierda y con tope de siete cifras: sin tope,
    # un modelo atascado podría escribir dígitos hasta agotar los tokens.
    "int": r""""0" | [1-9] [0-9]{0,6}""",
    "money": r""""-"? int "." [0-9]{2}""",  # siempre dos decimales
    "price": r""""-"? int "." [0-9]{2} [1-9]?""",  # un tercero solo si no es cero
    "qty": r""""-"? int ("." [0-9]{0,2} [1-9])?""",  # sin ceros sobrantes
}
NUMBER_RULES = {"qty": "qty", "unit_price": "price"}  # el resto de números son importes


def _quoted(text: str) -> str:
    """Un literal GBNF con ``text`` tal cual."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _value_rule(key: str, spec: dict, rules: dict[str, str]) -> str:
    """Nombre de la regla que describe el valor de una propiedad del esquema."""
    options = spec.get("anyOf", [spec])
    nullable = any(option.get("type") == "null" for option in options)
    (option,) = (option for option in options if option.get("type") != "null")
    if option.get("type") == "number":
        rule = NUMBER_RULES.get(key, "money")
    elif "enum" in option:
        rule = key.replace("_", "-")
        rules[rule] = " | ".join(_quoted(f'"{value}"') for value in option["enum"])
    elif option.get("format") == "date":
        rule = "date"
    elif option.get("pattern") == "^[0-9]{2}:[0-9]{2}$":
        rule = "time"
    elif option.get("pattern") == "^[A-Z]{3}$":
        rule = "currency"
    elif option.get("type") == "string":
        rule = "name" if option.get("minLength") else "string"
    else:
        raise ValueError(f"propiedad sin regla de gramática: {key}")
    return f"({rule} | null)" if nullable else rule


def _object(properties: dict, rules: dict[str, str], arrays: dict[str, str]) -> str:
    """Un objeto con todas sus claves, en el orden del esquema."""
    parts = []
    for number, (key, spec) in enumerate(properties.items()):
        label = ("{" if number == 0 else ",") + f'"{key}":'
        if spec.get("type") == "array":
            item = arrays[key]
            parts.append(f'{_quoted(label + "[")} ({item} ("," {item})*)? "]"')
        else:
            parts.append(f"{_quoted(label)} {_value_rule(key, spec, rules)}")
    return " ".join(parts) + ' "}"'


def build(schema: dict | None = None) -> str:
    """Texto de la gramática GBNF para el esquema del ticket."""
    schema = schema or json_schema()
    rules: dict[str, str] = {}
    item = _object(schema["$defs"]["Item"]["properties"], rules, {})
    root = _object(schema["properties"], rules, {"items": "item"})
    lines = [
        "# Gramática del ticket para llama.cpp. Generada por tickets.grammar: no editar a mano.",
        f"root ::= {root}",
        f"item ::= {item}",
        *(f"{name} ::= {body}" for name, body in rules.items()),
        *(f"{name} ::= {body}" for name, body in VALUE_RULES.items()),
        'null ::= "null"',
    ]
    return "\n".join(lines) + "\n"


_TOKEN = re.compile(
    r"""\s+ | (?P<literal>"(?:[^"\\]|\\.)*") | (?P<chars>\[(?:[^\]\\]|\\.)*\])
    | (?P<rule>[a-z][a-z0-9-]*) | (?P<op>[|()*+?] | \{[0-9]+(?:,[0-9]*)?\})""",
    re.VERBOSE,
)


def to_regex(grammar: str, start: str = "root") -> re.Pattern[str]:
    """La gramática como expresión regular de Python.

    Sirve para comprobar textos sin arrancar llama.cpp. Solo vale para
    gramáticas sin recursión, como esta.
    """
    bodies = {}
    for line in grammar.splitlines():
        if line.strip() and not line.startswith("#"):
            name, body = line.split("::=", 1)
            bodies[name.strip()] = body.strip()

    def expand(name: str) -> str:
        out, position = [], 0
        body = bodies[name]
        while position < len(body):
            match = _TOKEN.match(body, position)
            if match is None:
                raise ValueError(f"no entiendo la regla {name!r} en: {body[position:]!r}")
            position = match.end()
            if match["literal"]:
                out.append(re.escape(re.sub(r"\\(.)", r"\1", match["literal"][1:-1])))
            elif match["chars"]:
                out.append(match["chars"])
            elif match["rule"]:
                out.append(expand(match["rule"]))
            elif match["op"]:
                out.append(match["op"])
        return "(?:" + "".join(out) + ")"

    return re.compile(expand(start))


def accepts(text: str, grammar: str | None = None) -> bool:
    """¿Admite la gramática este texto entero?"""
    return to_regex(grammar or build()).fullmatch(text) is not None


def main() -> None:
    GRAMMAR_PATH.parent.mkdir(parents=True, exist_ok=True)
    GRAMMAR_PATH.write_text(build(), encoding="utf-8", newline="\n")
    print(f"Gramática escrita en {GRAMMAR_PATH}")


if __name__ == "__main__":
    main()
