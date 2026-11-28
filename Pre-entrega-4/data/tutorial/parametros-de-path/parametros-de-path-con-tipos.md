# Parámetros de path con tipos

Puedes declarar el tipo de un parámetro de path en la función, usando anotaciones de tipos estándar de Python:

```
from fastapi import FastAPI

app = FastAPI()

@app.get("/items/{item_id}")
async def read_item(item_id: int):
    return {"item_id": item_id}
```

En este caso, `item_id` se declara como un `int`.

Consejo

Esto te dará soporte del editor dentro de tu función, con chequeo de errores, autocompletado, etc.
