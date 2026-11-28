# Configura el `entrypoint` en `pyproject.toml`

Como tu objeto `app` de FastAPI vive en `app/main.py`, puedes configurar el `entrypoint` en tu archivo `pyproject.toml` así:

```
[tool.fastapi]
entrypoint = "app.main:app"
```

que es equivalente a importar como:

```
from app.main import app
```

De esa manera el comando `fastapi` sabrá dónde encontrar tu app.

Nota

También podrías pasar la ruta al comando, como:

```
$ uv run fastapi dev app/main.py
```

Pero tendrías que recordar pasar la ruta correcta cada vez que llames al comando `fastapi`.

Además, otras herramientas podrían no ser capaces de encontrarla, por ejemplo la [Extensión de VS Code](../../editor-support/) o [FastAPI Cloud](https://fastapicloud.com), así que se recomienda usar el `entrypoint` en `pyproject.toml`.
