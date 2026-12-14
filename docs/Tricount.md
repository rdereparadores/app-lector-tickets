---
title: Tricount
tags:
  - proyecto-aap
  - integracion
---

# Integración con Tricount

La app envía el reparto de un ticket a un grupo de Tricount como gasto, con la foto si se quiere. Es opcional: sin enlazar un grupo, nada de Tricount aparece en la app. Por qué se eligió esta vía, en [[Desarrollo]].

> [!warning] API privada
> Tricount no publica API. Se usa la que usa su app oficial, y eso tiene riesgos:
> - El cliente se identifica como la app oficial de Android. Puede no estar permitido por sus términos.
> - No hay contrato: puede cambiar sin avisar.
> - Un tricount es de todo el grupo. Quien tiene el enlace puede leer y escribir en él, sin contraseña.

## En la app

| Dónde | Qué hace |
|---|---|
| Tricount → Compartir → «Enlazar con Tickets» | La app recibe el enlace, va a ajustes y enlaza el grupo |
| Ajustes → Tricount | Pegar el enlace a mano, ver el grupo, decir «quién soy», actualizar miembros y desenlazar |
| Reparto | Propone los miembros del grupo. Al añadirse uno mismo, queda como pagador |
| Reparto → «Enviar a Tricount» | Vista previa (total, pagador, parte de cada uno) y confirmación. Casilla «Adjuntar la foto del ticket», desmarcada. Después, «Quitar de Tricount» |
| Historial | El ticket enviado se marca «en Tricount» |

Reglas:

- No se envía si alguien del reparto no es miembro del grupo, si la moneda del ticket no es la del grupo o si falta el pagador. La pantalla dice cuál es el problema.
- Nada se escribe sin vista previa y confirmación.
- El identificador del gasto se guarda con el ticket (columna `tricountJson`). Con un gasto ya enviado no se puede enviar otro.
- Cambiar un reparto ya enviado: quitar el gasto y enviarlo de nuevo.
- La foto es opcional porque la ve todo el grupo y puede llevar datos personales.
- Si la sesión caduca (401 o 403), la app se registra otra vez y repite la llamada.
- Identidad, token y grupo se guardan en las preferencias privadas de la app, sin copia de seguridad.

Código: `tricount/Tricount.kt` (sin red, con tests), `TricountApi.kt`, `TricountStore.kt` y `ui/TricountUi.kt`.

## La API

Servidor: `https://api.tricount.bunq.com`. Todo es JSON. Las respuestas vienen como `{"Response":[{"Clave":{…}}]}` y los errores como `{"Error":[{"error_description":…}]}`.

| Cabecera | Valor |
|---|---|
| `User-Agent` | `com.bunq.tricount.android:RELEASE:14.10.1:500004160:ANDROID:13:C` |
| `app-id` | UUID de la instalación. Se genera una vez y se guarda |
| `X-Bunq-Client-Request-Id` | UUID nuevo en cada petición |
| `X-Bunq-Client-Authentication` | Token de sesión, tras el paso 1 |

1. **Registrar la instalación.** `POST /v1/session-registry-installation` con `app_installation_uuid`, `client_public_key` (RSA de 2048 bits en PEM) y `device_description`. Devuelve un token y un identificador de usuario. No hay usuario ni contraseña, y la clave privada no se usa después.
2. **Enlazar el tricount.** `POST /v1/user/{usuario}/registry-synchronization` con el código del enlace (`tricount.com/tXXXX` → `tXXXX`). Devuelve el tricount dentro de `RegistrySynchronization.all_registry_active`: identificador, moneda y miembros, cada uno con un UUID y un nombre.
3. **Subir la foto** (opcional). `POST /v1/user/{usuario}/registry/{tricount}/attachment`, cuerpo binario con `Content-Type: image/jpeg`. Devuelve un identificador.
4. **Crear el gasto.** `POST /v1/user/{usuario}/registry/{tricount}/registry-entry`:

```json
{
  "uuid": "<uuid nuevo>",
  "description": "HIPER VALLE DEL AMBROZ",
  "amount": {"value": "-15.65", "currency": "EUR"},
  "membership_uuid_owner": "<uuid de quien pagó>",
  "allocations": [
    {"membership_uuid": "<Ana>", "amount": {"value": "-7.25", "currency": "EUR"}, "type": "AMOUNT"},
    {"membership_uuid": "<Eva>", "amount": {"value": "-4.20", "currency": "EUR"}, "type": "AMOUNT"},
    {"membership_uuid": "<Luis>", "amount": {"value": "-4.20", "currency": "EUR"}, "type": "AMOUNT"}
  ],
  "type_transaction": "NORMAL",
  "status": "ACTIVE",
  "date": "2026-11-07 12:00:00.000000",
  "attachment": [{"id": 123}]
}
```

Los gastos van en negativo y como texto decimal. Tricount no guarda líneas de producto: solo el resultado del reparto.

5. **Borrar.** `DELETE …/registry-entry/{id}`.

A tener en cuenta:

- Al enlazar, la sesión queda asociada al primer miembro de la lista.
- Quien crea un tricount por la API aparece como un miembro más, «tricount participant».
- Las instalaciones anónimas no se pueden borrar del servidor. Las pruebas dejaron unas nueve, vacías.

## Probar sin la app

`scripts/tricount_probe.py` hace el recorrido contra un tricount de prueba que crea y borra él mismo. Nunca se prueba contra un grupo real.

```powershell
uv run python scripts/tricount_probe.py probe --public-key clave.pem
```

| Acción | Qué hace |
|---|---|
| `probe` | Registra, crea un tricount, envía un gasto, lo lee y lo borra todo. Con `--image foto.png`, adjunta una foto |
| `create` | Crea un tricount de prueba y deja su enlace, para enlazarlo desde la app |
| `show` | Lee los gastos del tricount de prueba |
| `delete` | Lo borra |

La clave pública se genera con `openssl genrsa 2048 | openssl rsa -pubout -RSAPublicKey_out -out clave.pem`. Las credenciales van a `data/tricount/`, fuera de git.

Enlazar desde `adb`, sin la app de Tricount:

```powershell
adb shell am start -a android.intent.action.SEND -t text/plain --es android.intent.extra.TEXT "<enlace>" -n com.proyectoaap.tickets/.MainActivity
```

Relacionado: [[App Android]], [[Fuentes]].
