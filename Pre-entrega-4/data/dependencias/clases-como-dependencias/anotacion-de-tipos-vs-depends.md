# Anotación de tipos vs `Depends`

Nota cómo escribimos `CommonQueryParams` dos veces en el código anterior:

PythonPython sin `Annotated`

```
commons: Annotated[CommonQueryParams, Depends(CommonQueryParams)]
```

Consejo

Prefiere usar la versión `Annotated` si es posible.

```
commons: CommonQueryParams = Depends(CommonQueryParams)
```

El último `CommonQueryParams`, en:

```
... Depends(CommonQueryParams)
```

...es lo que **FastAPI** utilizará realmente para saber cuál es la dependencia.

Es a partir de este que FastAPI extraerá los parámetros declarados y es lo que FastAPI realmente llamará.

---

En este caso, el primer `CommonQueryParams`, en:

PythonPython sin `Annotated`

```
commons: Annotated[CommonQueryParams, ...
```

Consejo

Prefiere usar la versión `Annotated` si es posible.

```
commons: CommonQueryParams ...
```

...no tiene ningún significado especial para **FastAPI**. FastAPI no lo usará para la conversión de datos, validación, etc. (ya que está usando `Depends(CommonQueryParams)` para eso).

De hecho, podrías escribir simplemente:

PythonPython sin `Annotated`

```
commons: Annotated[Any, Depends(CommonQueryParams)]
```

Consejo

Prefiere usar la versión `Annotated` si es posible.

```
commons = Depends(CommonQueryParams)
```

...como en:

```
from typing import Annotated, Any

from fastapi import Depends, FastAPI

app = FastAPI()

fake_items_db = [{"item_name": "Foo"}, {"item_name": "Bar"}, {"item_name": "Baz"}]

class CommonQueryParams:
    def __init__(self, q: str | None = None, skip: int = 0, limit: int = 100):
        self.q = q
        self.skip = skip
        self.limit = limit

@app.get("/items/")
async def read_items(commons: Annotated[Any, Depends(CommonQueryParams)]):
    response = {}
    if commons.q:
        response.update({"q": commons.q})
    items = fake_items_db[commons.skip : commons.skip + commons.limit]
    response.update({"items": items})
    return response
```

🤓 Other versions and variants

non-Annotated

Tip

Prefer to use the `Annotated` version if possible.

```
from fastapi import Depends, FastAPI

app = FastAPI()

fake_items_db = [{"item_name": "Foo"}, {"item_name": "Bar"}, {"item_name": "Baz"}]

class CommonQueryParams:
    def __init__(self, q: str | None = None, skip: int = 0, limit: int = 100):
        self.q = q
        self.skip = skip
        self.limit = limit

@app.get("/items/")
async def read_items(commons=Depends(CommonQueryParams)):
    response = {}
    if commons.q:
        response.update({"q": commons.q})
    items = fake_items_db[commons.skip : commons.skip + commons.limit]
    response.update({"items": items})
    return response
```

Pero declarar el tipo es recomendable, ya que de esa manera tu editor sabrá lo que se pasará como el parámetro `commons`, y entonces podrá ayudarte con el autocompletado, chequeo de tipos, etc:

![](/img/tutorial/dependencies/image02.png)
