# Cómo encontrar y recuperar cualquier cosa

Guía para rescatar código, documentación, datos del módulo o versiones anteriores.
Pensada para que **una persona o un agente de IA** pueda reconstruir el proyecto
aunque algo se haya borrado o roto.

---

## Primero: ¿qué está en git y qué no?

Esta distinción define el método de recuperación.

### Versionado en git — se recupera con `git`

```
README.md  TUTORIAL.md  CONEXIONES.md  SALIDA_CAMPO.md
RECUPERACION.md  PEDIDOS_PROFESOR.md  CLAUDE.md
firmware/           el código C del FlexSense
cr350/              el CRBasic del logger
payload.py  test_payload.py  capturar.py  pasos.py  decodificar.py
datos/access_times.csv   los pasos satelitales exportados de Device Manager
preparar.sh  compilar.sh  flashear.sh  verificar.sh  respaldo.sh
docs/diagramas/     los diagramas del manual
```

### NO versionado — cada uno con su método

| Qué | Por qué no está en git | Cómo se recupera |
|---|---|---|
| `Flex-SDK/`, `Flex-Reference-Applications/` | clones de upstream | `./preparar.sh` |
| `libflex-v1.8.0.a`, `system_image-*.bin` | requieren credenciales | `download_binaries.py`, o desde un respaldo |
| `DISPOSITIVO.md` | lleva el código de registro del módulo | `./flashear.sh --info`, o desde un respaldo |

| `registros/*.log` | logs de campo, irrepetibles | **solo desde un respaldo** |
| `docs/*.pdf` | manuales con copyright | URLs en CONEXIONES.md |
| `Flex-SDK/.venv/` | entorno Python | `./preparar.sh` |
| `Flex-SDK/build*/` | artefactos de compilación | `./compilar.sh` |

> **Lo único verdaderamente irrecuperable son los logs de campo.** Todo lo demás se
> vuelve a conseguir. Por eso existe `./respaldo.sh`.

---

## Reconstruir el proyecto entero desde cero

```bash
git clone <url-del-repo> myriota && cd myriota
./preparar.sh
```

Eso deja todo listo menos los dos binarios del SDK, que piden credenciales
(ver [TUTORIAL.md sección 4](TUTORIAL.md#4-los-dos-binarios-del-sdk)).

Para confirmar que quedó bien:

```bash
./verificar.sh
```

---

## Respaldos de lo que no está en git

```bash
./respaldo.sh              # crear un respaldo con fecha
./respaldo.sh --listar     # ver los que hay
./respaldo.sh --restaurar ~/respaldos-myriota/myriota-AAAAMMDD-HHMMSS.tar.gz
```

Guarda en `~/respaldos-myriota/`: los binarios del SDK, `DISPOSITIVO.md`, los Access
Times y los logs de campo. Pesa menos de 1 MB.

**Conviene correrlo después de cada salida de campo** y después de descargar los
binarios del SDK.

---

## Recuperar con git

### Ver la historia de un archivo

```bash
git log --oneline -- firmware/main.c       # commits que lo tocaron
git log -p -- firmware/main.c              # con los cambios completos
```

### Recuperar una versión anterior

```bash
git show <commit>:firmware/main.c                    # verla sin tocar nada
git show <commit>:firmware/main.c > /tmp/vieja.c     # guardarla aparte
git checkout <commit> -- firmware/main.c             # restaurarla en el working tree
```

### Deshacer cambios no commiteados

```bash
git diff                          # ver qué cambió
git checkout -- <archivo>         # descartar los cambios de un archivo
git stash                         # guardarlos aparte por si acaso
git stash pop                     # recuperarlos
```

### Recuperar un archivo borrado

```bash
git log --diff-filter=D --oneline -- <ruta>   # en qué commit se borró
git checkout <commit>~1 -- <ruta>             # traerlo del commit anterior
```

### Buscar en qué commit apareció un texto

```bash
git log -S "FLEX_MessageSave" --oneline       # commits que agregaron o quitaron eso
git grep "FLEX_MessageSave" $(git rev-list --all)   # buscarlo en toda la historia
```

### "Perdí un commit"

`git reflog` guarda todo lo que hizo HEAD, incluso lo que ya no está en ninguna rama.
Sobrevive a `reset --hard`, a rebases y a cambios de rama.

```bash
git reflog                        # listar todo
git checkout <hash>               # ir a mirarlo
git branch rescate <hash>         # rescatarlo a una rama
```

Un commit "perdido" sigue en el repositorio unos 90 días antes de que el recolector de
basura lo borre. Si pasó hace poco, está.

### Deshacer un commit ya hecho

```bash
git reset --soft HEAD~1    # deshace el commit, DEJA los cambios en el índice
git reset --mixed HEAD~1   # deshace el commit, deja los cambios sin indexar
git revert <commit>        # crea un commit nuevo que lo deshace (seguro si ya pusheaste)
```

`git reset --hard` **borra los cambios del working tree**. Es el único de estos tres
que pierde trabajo. Si lo corriste por error, `git reflog` te salva el commit, pero no
lo que no estaba commiteado.

---

## Recuperar los datos del módulo

Si `DISPOSITIVO.md` se perdió, los datos se vuelven a leer del hardware:

```bash
./flashear.sh --info
```

Imprime Module ID, código de registro y versiones. Reconectá el USB cuando lo pida.

---

## Recuperar el firmware si el symlink se rompe

El firmware vive en `firmware/main.c` (versionado) y `Flex-SDK/src/main.c` es un
**symlink** que apunta ahí. Si alguien lo reemplaza por un archivo común:

```bash
ls -l Flex-SDK/src/main.c           # debe decir -> ../../firmware/main.c
./preparar.sh                       # lo rehace
```

Si el archivo real quedó en `Flex-SDK/src/main.c` con cambios que querés conservar,
copialos a `firmware/main.c` **antes** de correr `preparar.sh`, porque el script
sobrescribe el symlink.

La plantilla original del SDK está en `Flex-SDK/src/main.c.orig-sdk`.

---

## Trampas conocidas

### No correr `git` adentro de `Flex-SDK/`

`Flex-SDK/` y `Flex-Reference-Applications/` son **repositorios git propios** (clones de
Myriota). Un `git add -A && git commit` ejecutado con el shell adentro de esas carpetas
commitea en el repo equivocado — y como contienen el `.venv`, puede commitear miles de
archivos.

**Ya pasó en este proyecto.** Se revirtió con `git reset --mixed HEAD~1`, que deshace el
commit sin tocar los archivos.

Para evitarlo, usá rutas absolutas o `git -C`:

```bash
git -C /home/martinmora/myriota status
```

Para verificar en qué repo estás parado:

```bash
git rev-parse --show-toplevel
```

### El `.gitignore` excluye cosas a propósito

`DISPOSITIVO.md` está ignorado porque lleva el código de registro del módulo, que
vincula el hardware a una cuenta de Device Manager. **No lo fuerces a entrar en un
repositorio público.**

También están ignorados `docs/*.pdf` (copyright del fabricante) y `registros/`.

### El código de registro quedó en el historial de git

El código de registro del módulo estuvo en archivos versionados durante los primeros
commits. **Se limpió del historial** con `git-filter-repo` antes de hacer público el
repositorio, así que ya no está en ninguna parte.

Si alguna vez volvés a meter un dato sensible y necesitás sacarlo del historial:

```bash
pip install git-filter-repo
echo 'EL-DATO-SENSIBLE==><PLACEHOLDER>' > /tmp/reemplazos.txt
cp -r .git /tmp/git-respaldo          # SIEMPRE respaldar antes
git filter-repo --replace-text /tmp/reemplazos.txt --force
git remote add origin <url>           # filter-repo borra los remotos
git push --force origin main
```

Eso **reescribe todos los hashes** del historial. Si alguien ya clonó el repositorio,
su copia queda desincronizada y tiene que volver a clonar.

Y lo más importante: **un dato que ya se publicó hay que considerarlo comprometido**.
Limpiar el historial evita que siga expuesto, pero no deshace el tiempo que estuvo
visible. Si el dato era una credencial, rotala.

---

## Reconstruir desde los repositorios de upstream

Si se perdió todo menos este documento:

| Qué | Dónde |
|---|---|
| Flex-SDK | https://github.com/Myriota/Flex-SDK |
| Apps de referencia | https://github.com/Myriota/Flex-Reference-Applications |
| Manual del FlexSense | https://downloads.myriota.com/Developer+Site/FlexSense/Myriota+FlexSense+User+Guide+v4-0.pdf |
| Manual del CR350 | https://s.campbellsci.com/documents/au/manuals/cr350.pdf |
| Specs del CR350 | https://s.campbellsci.com/documents/us/product-brochures/s_cr350-series.pdf |
| Device Manager | https://devicemanager.myriota.com/ |
| Proyecto anterior (UltraLite) | https://github.com/martinnmg1809/Modulo-Myriota |

El manual del FlexSense y los del CR350 son **públicos, no requieren login**.
