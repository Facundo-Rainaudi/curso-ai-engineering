# Lo que hace

Irá y buscará en el request ese header `Authorization`, verificará si el valor es `Bearer` más algún token, y devolverá el token como un `str`.

Si no ve un header `Authorization`, o el valor no tiene un token `Bearer`, responderá directamente con un error de código de estado 401 (`UNAUTHORIZED`).

Ni siquiera tienes que verificar si el token existe para devolver un error. Puedes estar seguro de que si tu función se ejecuta, tendrá un `str` en ese token.

Puedes probarlo ya en los docs interactivos:

![](/img/tutorial/security/image03.png)

Todavía no estamos verificando la validez del token, pero ya es un comienzo.
