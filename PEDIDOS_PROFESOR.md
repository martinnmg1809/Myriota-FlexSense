# Qué pedirle al dueño de la cuenta de Device Manager

El acceso a Device Manager no es nuestro. Esto es lo mínimo que hace falta pedir,
ordenado por impacto. **Ninguno requiere compartir la contraseña.**

---

## 1. Los dos binarios del SDK — desbloquea todo el desarrollo

**Es un pedido de una sola vez.** Con esos dos archivos podemos compilar y flashear
indefinidamente sin volver a necesitar la cuenta.

El Flex-SDK no incluye en GitHub la librería ni la imagen de sistema: hay que bajarlas
autenticado. Pero una vez bajadas son archivos comunes.

Pedirle que, con el [Flex-SDK](https://github.com/Myriota/Flex-SDK) clonado, corra:

```bash
python scripts/download_binaries.py
```

y nos pase los dos archivos que quedan en:

```
subprojects/libflex/lib/libflex-v1.8.0.a
subprojects/libflex/system_image/system_image-2.2.0-FlexSense.bin
```

> Versiones exactas: Flex-SDK **2.6.1**, libflex **1.8.0**, system image **2.2.0**.
> Son las que corresponden al SDK que tenemos clonado. Si baja otras versiones,
> avisanos para alinear.

Sin esto el build se corta en:
```
Missing ".../system_image-2.2.0-FlexSense.bin"
```

---

## 2. Confirmar que el módulo está dado de alta en esa cuenta

Si el módulo no está registrado, **transmite igual pero los mensajes no son
recuperables por nadie**. Conviene confirmarlo antes de hacer pruebas de transmisión.

| Dato | Valor |
|---|---|
| Module ID | *(ver `DISPOSITIVO.md`, que no se versiona)* |
| Registration code | *(ver `DISPOSITIVO.md`, que no se versiona)* |
| Variante | M2-24 |

---

## 3. Una salida de datos que no dependa de la cuenta

Este es el que resuelve el problema de fondo, no solo el síntoma.

Device Manager permite configurar un **destination**: un webhook HTTP al que la
plataforma empuja cada mensaje recibido, automáticamente. Si se configura uno
apuntando a un endpoint nuestro, **los datos nos llegan sin que nadie tenga que
entrar a la cuenta**.

Es exactamente lo que ya hacía el proyecto anterior con TagoIO.

Alternativa más simple si el destination es mucho trámite: que después de cada prueba
corra esto y nos pase la salida.

```bash
python scripts/message_store.py query <MODULE_ID>
```

---

## 4. ¿Se puede agregar un segundo usuario?

Vale la pena preguntarlo: muchas cuentas de plataforma permiten varios usuarios con
sus propias credenciales. Si Device Manager lo soporta, el problema desaparece de raíz
y no hay que compartir ninguna contraseña.

---

## Lo que NO hace falta pedir

Para que el pedido sea lo más acotado posible, aclarar que ya tenemos resuelto:

- Module ID y registration code (los leímos del dispositivo por USB)
- Los Access Times (ya nos los pasó)
- El manual del FlexSense y el pinout del cable (son públicos)
- Todo el desarrollo de firmware, empaquetado y la integración con el CR350

---

## Mensaje listo para enviar

> Hola, estoy trabajando con el FlexSense y necesitaría tres cosas de la cuenta de
> Device Manager, ninguna implica compartir la contraseña:
>
> 1. El SDK de Myriota no incluye en GitHub la librería ni la imagen de sistema: hay
>    que descargarlas autenticado. ¿Podrías clonar https://github.com/Myriota/Flex-SDK,
>    correr `python scripts/download_binaries.py` y pasarme los dos archivos que
>    genera (`libflex-v1.8.0.a` y `system_image-2.2.0-FlexSense.bin`)? Es por única
>    vez: con eso puedo compilar y flashear sin volver a molestarte.
>
> 2. ¿Podrías confirmar que el módulo está dado de alta en la cuenta? Te paso el
>    Module ID y el código de registro por separado. Si no está registrado, los
>    mensajes que transmita no quedan guardados en ningún lado.
>
> 3. Para verificar las pruebas sin depender de que entres cada vez: ¿se podría
>    configurar un *destination* (webhook) en Device Manager que empuje los mensajes
>    recibidos a un endpoint nuestro? Si es mucho trámite, con que corras
>    `python scripts/message_store.py query <MODULE_ID>` después de cada prueba y me
>    pases la salida alcanza.
>
> Aparte: ¿la cuenta permite agregar un segundo usuario con credenciales propias? Eso
> resolvería todo sin que tengas que compartir nada.
>
> Gracias!
