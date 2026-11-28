# Pruébalo

Pon tu código en un archivo `main.py` y luego ejecuta tu aplicación:

```
$ uv run fastapi dev

<span style="color: green;">INFO</span>:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

Abre tu navegador en <http://127.0.0.1:8000>.

Verás una página simple como:

![](/img/tutorial/websockets/image01.png)

Puedes escribir mensajes en el cuadro de entrada y enviarlos:

![](/img/tutorial/websockets/image02.png)

Y tu aplicación **FastAPI** con WebSockets responderá de vuelta:

![](/img/tutorial/websockets/image03.png)

Puedes enviar (y recibir) muchos mensajes:

![](/img/tutorial/websockets/image04.png)

Y todos usarán la misma conexión WebSocket.
