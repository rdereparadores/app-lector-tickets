"""Comprueba la API privada de Tricount contra un tricount de prueba.

La API no es pública (ver docs/Tricount.md). Este script sirve para saber si sigue respondiendo
como espera la app, sin tocar ningún tricount que no haya creado él.

`probe` hace el recorrido completo y deja todo como estaba:

1. registra una instalación anónima (UUID + clave pública RSA),
2. crea un tricount de prueba con tres miembros,
3. lo enlaza por su código, como hace la app con un enlace,
4. crea un gasto repartido en importes exactos (con `--image`, con una foto adjunta),
5. lo lee de vuelta y comprueba que coincide,
6. borra el gasto y el tricount.

Para probar la app hace falta un tricount que siga vivo:

    uv run python scripts/tricount_probe.py create --public-key clave.pem   # imprime su enlace
    uv run python scripts/tricount_probe.py show                            # lista sus gastos
    uv run python scripts/tricount_probe.py delete                          # lo borra

La clave pública va en formato PKCS#1 («BEGIN RSA PUBLIC KEY»):

    openssl genrsa 2048 | openssl rsa -pubout -RSAPublicKey_out -out clave.pem

El estado del tricount de prueba se guarda en `data/tricount/` (fuera de git).
El token de sesión nunca se imprime.
"""

from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request
import uuid
from pathlib import Path

BASE_URL = "https://api.tricount.bunq.com"
# El servidor solo acepta la identidad de la app oficial de Android.
USER_AGENT = "com.bunq.tricount.android:RELEASE:14.10.1:500004160:ANDROID:13:C"
STATE = Path("data/tricount/test_tricount.json")
MEMBERS = ("Ana", "Eva", "Luis")
# Gasto de prueba: 15,65 EUR pagado por Luis, 7,25 + 4,20 + 4,20.
SHARES = {"Ana": "-7.25", "Eva": "-4.20", "Luis": "-4.20"}


class Api:
    """Sesión con el servidor: una instalación registrada y su usuario."""

    def __init__(self, app_id: str, token: str | None = None, user: int | None = None) -> None:
        self.app_id = app_id
        self.token = token
        self.user = user

    def call(
        self,
        method: str,
        path: str,
        body: dict | None = None,
        image: tuple[bytes, str] | None = None,
    ) -> tuple[int, dict]:
        """Hace una petición. `image` son los bytes de una foto y su tipo MIME."""
        headers = {
            "User-Agent": USER_AGENT,
            "app-id": self.app_id,
            "X-Bunq-Client-Request-Id": str(uuid.uuid4()),
            "Accept": "application/json",
        }
        if self.token:
            headers["X-Bunq-Client-Authentication"] = self.token
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        elif image is not None:
            data, headers["Content-Type"] = image
            headers["X-Bunq-Attachment-Description"] = ""
        request = urllib.request.Request(BASE_URL + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.status, json.loads(response.read() or b"{}")
        except urllib.error.HTTPError as error:
            text = error.read().decode("utf-8", "replace")
            try:
                return error.code, json.loads(text)
            except json.JSONDecodeError:
                return error.code, {"raw": text[:500]}

    def registry(self, registry_id: int) -> dict:
        """El tricount completo: miembros y gastos."""
        _, payload = self.call("GET", f"/v1/user/{self.user}/registry?registry_id={registry_id}")
        return find(payload, "Registry")


def find(payload: dict, key: str) -> dict:
    """Las respuestas son `{"Response": [{"Clave": {...}}, ...]}`."""
    for item in payload.get("Response", []):
        if key in item:
            return item[key]
    raise KeyError(f"{key} no está en la respuesta: {json.dumps(payload)[:400]}")


def unwrap(item: dict) -> dict:
    """Algunos elementos vienen envueltos en un objeto con una sola clave que dice su tipo."""
    return next(iter(item.values())) if len(item) == 1 else item


def step(name: str, status: int, detail: str = "") -> None:
    print(f"[{status}] {name}" + (f": {detail}" if detail else ""))


def failure(status: int, payload: dict) -> str:
    return json.dumps(payload)[:400] if status != 200 else ""


def register(public_key: str) -> Api:
    """Registra una instalación nueva y devuelve la sesión."""
    api = Api(str(uuid.uuid4()))
    status, payload = api.call(
        "POST",
        "/v1/session-registry-installation",
        {
            "app_installation_uuid": api.app_id,
            "client_public_key": public_key,
            "device_description": "Android",
        },
    )
    if status != 200:
        raise SystemExit(f"[{status}] registro: {failure(status, payload)}")
    api.token = find(payload, "Token")["token"]
    api.user = find(payload, "UserPerson")["id"]
    step("registro", status, f"usuario {api.user}, token de {len(api.token)} caracteres")
    return api


def create_registry(api: Api) -> tuple[int, dict[str, str]]:
    """Crea el tricount de prueba y devuelve su identificador y el UUID de cada miembro."""
    status, payload = api.call(
        "POST",
        f"/v1/user/{api.user}/registry",
        {"title": "PRUEBA proyecto-aap", "currency": "EUR", "description": "Prueba, se borra"},
    )
    step("crear tricount", status, failure(status, payload))
    registry_id = find(payload, "Id")["id"]
    members = {name: str(uuid.uuid4()) for name in MEMBERS}
    status, payload = api.call(
        "PUT",
        f"/v1/user/{api.user}/registry/{registry_id}",
        {
            "memberships": [
                {
                    "uuid": uid,
                    "status": "ACTIVE",
                    "auto_add_card_transaction": "",
                    "setting": None,
                    "alias": {"type": "UUID", "value": uid, "name": name},
                }
                for name, uid in members.items()
            ]
        },
    )
    step("añadir miembros", status, failure(status, payload))
    return registry_id, members


def member_names(registry: dict) -> dict[str, str]:
    """UUID de cada miembro → su nombre."""
    names = {}
    for membership in registry.get("memberships", []):
        inner = unwrap(membership)
        alias = inner.get("alias") or {}
        names[inner.get("uuid")] = alias.get("display_name") or alias.get("name")
    return names


def expense(members: dict[str, str], attachment: int | None) -> dict:
    """El gasto de prueba, con la misma forma que el que envía la app."""
    body = {
        "uuid": str(uuid.uuid4()),
        "description": "HIPER PRUEBA",
        "amount": {"value": "-15.65", "currency": "EUR"},
        "membership_uuid_owner": members["Luis"],
        "allocations": [
            {
                "membership_uuid": members[name],
                "amount": {"value": value, "currency": "EUR"},
                "type": "AMOUNT",
            }
            for name, value in SHARES.items()
        ],
        "type_transaction": "NORMAL",
        "status": "ACTIVE",
        "date": "2026-11-07 12:00:00.000000",
    }
    if attachment is not None:
        body["attachment"] = [{"id": attachment}]
    return body


def probe(public_key: str, image: Path | None) -> int:
    api = register(public_key)
    registry_id, members = create_registry(api)
    ok = False
    try:
        token = api.registry(registry_id)["public_identifier_token"]

        # Enlace por código: lo que hace la app con un enlace pegado o compartido.
        status, payload = api.call(
            "POST",
            f"/v1/user/{api.user}/registry-synchronization",
            {
                "all_registry_active": [{"public_identifier_token": token}],
                "all_registry_archived": [],
                "all_registry_deleted": [],
            },
        )
        # La respuesta trae la lista de tricounts enlazados, no uno suelto.
        synced = find(payload, "RegistrySynchronization")["all_registry_active"][0]
        names = sorted(name for name in member_names(synced).values() if name)
        step("enlazar por código", status, f"miembros: {names}")

        attachment = None
        if image is not None:
            mime = "image/png" if image.suffix.lower() == ".png" else "image/jpeg"
            data = image.read_bytes()
            status, payload = api.call(
                "POST",
                f"/v1/user/{api.user}/registry/{registry_id}/attachment",
                image=(data, mime),
            )
            step("subir foto", status, failure(status, payload) or f"{len(data)} bytes")
            attachment = find(payload, "Id")["id"]

        status, payload = api.call(
            "POST",
            f"/v1/user/{api.user}/registry/{registry_id}/registry-entry",
            expense(members, attachment),
        )
        step("crear gasto", status, failure(status, payload))
        entry_id = find(payload, "Id")["id"]

        entries = [unwrap(e) for e in api.registry(registry_id).get("all_registry_entry", [])]
        read = next((entry for entry in entries if entry.get("id") == entry_id), None)
        if read is None:
            step("leer gasto", 200, f"no aparece entre {len(entries)} gastos")
        else:
            parts = sorted(a["amount"]["value"] for a in read.get("allocations", []))
            photos = len(read.get("attachment") or [])
            amount = read["amount"]["value"]
            step("leer gasto", 200, f"importe {amount}, partes {parts}, {photos} fotos")
            ok = (
                amount == "-15.65"
                and parts == sorted(SHARES.values())
                and photos == (0 if image is None else 1)
            )

        status, payload = api.call(
            "DELETE", f"/v1/user/{api.user}/registry/{registry_id}/registry-entry/{entry_id}"
        )
        step("borrar gasto", status, failure(status, payload))
    finally:
        status, payload = api.call("DELETE", f"/v1/user/{api.user}/registry/{registry_id}")
        step("borrar tricount", status, failure(status, payload))
        status, payload = api.call("GET", f"/v1/user/{api.user}/registry")
        left = sum("Registry" in item for item in payload.get("Response", []))
        step("tricounts que quedan en la sesión", status, str(left))

    print("RESULTADO:", "correcto" if ok else "NO coincide")
    return 0 if ok else 1


def create(public_key: str) -> int:
    """Deja vivo un tricount de prueba para enlazarlo desde la app. Se borra con `delete`."""
    api = register(public_key)
    registry_id, _ = create_registry(api)
    token = api.registry(registry_id)["public_identifier_token"]
    STATE.parent.mkdir(parents=True, exist_ok=True)
    state = {"app_id": api.app_id, "token": api.token, "user": api.user, "registry_id": registry_id}
    STATE.write_text(json.dumps(state), encoding="utf-8")
    print(f"tricount de prueba {registry_id}: https://tricount.com/{token}")
    return 0


def saved() -> tuple[Api, int]:
    """La sesión y el tricount que dejó `create`."""
    state = json.loads(STATE.read_text(encoding="utf-8"))
    return Api(state["app_id"], state["token"], state["user"]), state["registry_id"]


def show() -> int:
    """Lista los gastos del tricount de prueba: quién paga, las partes y si lleva foto."""
    api, registry_id = saved()
    registry = api.registry(registry_id)
    names = member_names(registry)
    entries = [unwrap(entry) for entry in registry.get("all_registry_entry", [])]
    print(f"{len(entries)} gastos")
    for entry in entries:
        owner = names.get(unwrap(entry.get("membership_owned") or {}).get("uuid"), "?")
        parts = [
            f"{names.get(unwrap(a.get('membership') or {}).get('uuid'), '?')} {a['amount']['value']}"
            for a in entry.get("allocations", [])
        ]
        photos = [a.get("content_type") for a in entry.get("attachment") or []]
        print(
            f"  {entry['id']} {entry.get('description')!r} {entry['amount']['value']}"
            f" {entry.get('date')} paga {owner} | {', '.join(parts)} | fotos: {photos}"
        )
    return 0


def delete() -> int:
    api, registry_id = saved()
    status, payload = api.call("DELETE", f"/v1/user/{api.user}/registry/{registry_id}")
    step("borrar tricount de prueba", status, failure(status, payload))
    if status == 200:
        STATE.unlink()
    return 0 if status == 200 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "action", nargs="?", default="probe", choices=["probe", "create", "show", "delete"]
    )
    parser.add_argument("--public-key", type=Path, help="clave pública RSA en PEM PKCS#1")
    parser.add_argument("--image", type=Path, help="foto que adjuntar al gasto (probe)")
    args = parser.parse_args()
    if args.action == "show":
        return show()
    if args.action == "delete":
        return delete()
    if args.public_key is None:
        parser.error("--public-key hace falta para probe y create")
    public_key = args.public_key.read_text(encoding="ascii")
    return create(public_key) if args.action == "create" else probe(public_key, args.image)


if __name__ == "__main__":
    raise SystemExit(main())
