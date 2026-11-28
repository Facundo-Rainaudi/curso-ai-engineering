# Revisa

Ejecuta el servidor y ve a la documentación: <http://127.0.0.1:8000/docs>.

Verás la interfaz de usuario como:

![](/img/tutorial/security/image07.png)

Autoriza la aplicación de la misma manera que antes.

Usando las credenciales:

Usuario: `johndoe`
Contraseña: `secret`

Consejo

Observa que en ninguna parte del código está la contraseña en texto claro "`secret`", solo tenemos la versión con hash.

![](/img/tutorial/security/image08.png)

Llama al endpoint `/users/me/`, obtendrás el response como:

```
{
  "username": "johndoe",
  "email": "johndoe@example.com",
  "full_name": "John Doe",
  "disabled": false
}
```

![](/img/tutorial/security/image09.png)

Si abres las herramientas de desarrollador, podrías ver cómo los datos enviados solo incluyen el token, la contraseña solo se envía en la primera request para autenticar al usuario y obtener ese token de acceso, pero no después:

![](/img/tutorial/security/image10.png)

Nota

Observa el header `Authorization`, con un valor que comienza con `Bearer`.
