# Conversión de datos

Si ejecutas este ejemplo y abres tu navegador en <http://127.0.0.1:8000/items/3>, verás un response de:

```
{"item_id":3}
```

Consejo

Nota que el valor que tu función recibió (y devolvió) es `3`, como un `int` de Python, no un string `"3"`.

Entonces, con esa declaración de tipo, **FastAPI** te ofrece "parsing" automático de request.
