# Campos de lista

Puedes definir un atributo como un subtipo. Por ejemplo, una `list` en Python:

```
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

class Item(BaseModel):
    name: str
    description: str | None = None
    price: float
    tax: float | None = None
    tags: list = []

@app.put("/items/{item_id}")
async def update_item(item_id: int, item: Item):
    results = {"item_id": item_id, "item": item}
    return results
```

Esto hará que `tags` sea una lista, aunque no declare el tipo de los elementos de la lista.
