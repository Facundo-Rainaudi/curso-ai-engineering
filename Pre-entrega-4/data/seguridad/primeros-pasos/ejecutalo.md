# Ejecútalo

Nota

El paquete [`python-multipart`](https://github.com/Kludex/python-multipart) se instala automáticamente con **FastAPI** cuando ejecutas el comando `uv add "fastapi[standard]"`.

Sin embargo, si usas el comando `uv add fastapi`, el paquete `python-multipart` no se incluye por defecto.

Para instalarlo manualmente, agrégalo a tu proyecto con:

```
$ uv add python-multipart
```

Esto se debe a que **OAuth2** utiliza "form data" para enviar el `username` y `password`.

Ejecuta el ejemplo con:

```
$ uv run fastapi dev

<span style="color: green;">INFO</span>:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```
