# Conversión de tipos en parámetros de query

También puedes declarar tipos `bool`, y serán convertidos:

```
from fastapi import FastAPI

app = FastAPI()

@app.get("/items/{item_id}")
async def read_item(item_id: str, q: str | None = None, short: bool = False):
    item = {"item_id": item_id}
    if q:
        item.update({"q": q})
    if not short:
        item.update(
            {"description": "This is an amazing item that has a long description"}
        )
    return item
```

En este caso, si vas a:

```
http://127.0.0.1:8000/items/foo?short=1
```

o

```
http://127.0.0.1:8000/items/foo?short=True
```

o

```
http://127.0.0.1:8000/items/foo?short=true
```

o

```
http://127.0.0.1:8000/items/foo?short=on
```

o

```
http://127.0.0.1:8000/items/foo?short=yes
```

o cualquier otra variación (mayúsculas, primera letra en mayúscula, etc.), tu función verá el parámetro `short` con un valor `bool` de `True`.

Valores como `0`, `false`, `off` y `no` (incluidas las variaciones de mayúsculas y minúsculas) se convierten a `False`.

Si se omite `short`, **FastAPI** usa su valor por defecto, que es `False` en este ejemplo.

Un valor vacío (`?short=`) o un valor no reconocido (por ejemplo, `?short=maybe`) produce un error de validación `422`.
