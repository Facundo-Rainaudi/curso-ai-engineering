# El flujo `password`

Ahora retrocedamos un poco y entendamos qué es todo eso.

El "flujo" `password` es una de las formas ("flujos") definidas en OAuth2, para manejar la seguridad y la autenticación.

OAuth2 fue diseñado para que el backend o la API pudieran ser independientes del servidor que autentica al usuario.

Pero en este caso, la misma aplicación de **FastAPI** manejará la API y la autenticación.

Así que, revisémoslo desde ese punto de vista simplificado:

* El usuario escribe el `username` y `password` en el frontend, y presiona `Enter`.
* El frontend (ejecutándose en el navegador del usuario) envía ese `username` y `password` a una URL específica en nuestra API (declarada con `tokenUrl="token"`).
* La API verifica ese `username` y `password`, y responde con un "token" (no hemos implementado nada de esto aún).
  + Un "token" es solo un string con algún contenido que podemos usar luego para verificar a este usuario.
  + Normalmente, un token se establece para que expire después de algún tiempo.
    - Así que, el usuario tendrá que volver a iniciar sesión más adelante.
    - Y si el token es robado, el riesgo es menor. No es como una llave permanente que funcionará para siempre (en la mayoría de los casos).
* El frontend almacena temporalmente ese token en algún lugar.
* El usuario hace clic en el frontend para ir a otra sección de la aplicación web frontend.
* El frontend necesita obtener más datos de la API.
  + Pero necesita autenticación para ese endpoint específico.
  + Así que, para autenticarse con nuestra API, envía un `header` `Authorization` con un valor de `Bearer` más el token.
  + Si el token contiene `foobar`, el contenido del `header` `Authorization` sería: `Bearer foobar`.
