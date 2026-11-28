# Archivos de Request

Puedes definir archivos que serán subidos por el cliente utilizando `File`.

Nota

Para recibir archivos subidos, primero instala [`python-multipart`](https://github.com/Kludex/python-multipart).

Agrégalo a tu proyecto:

```
$ uv add python-multipart
```

Esto es porque los archivos subidos se envían como "form data".
