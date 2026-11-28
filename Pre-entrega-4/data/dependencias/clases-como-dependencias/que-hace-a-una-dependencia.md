# Qué hace a una dependencia

Hasta ahora has visto dependencias declaradas como funciones.

Pero esa no es la única forma de declarar dependencias (aunque probablemente sea la más común).

El factor clave es que una dependencia debe ser un "callable".

Un "**callable**" en Python es cualquier cosa que Python pueda "llamar" como una función.

Entonces, si tienes un objeto `something` (que podría *no* ser una función) y puedes "llamarlo" (ejecutarlo) como:

```
something()
```

o

```
something(some_argument, some_keyword_argument="foo")
```

entonces es un "callable".
