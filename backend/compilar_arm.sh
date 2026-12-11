#!/bin/bash
# Compila los módulos ARM64 que ya estén en arm64/ y deja los ejecutables
# en backend/bin/, que es donde los busca casa.py.
# Si el módulo de un compañero todavía no está, solo lo salta.
#
# Uso (en la Raspberry Pi, desde la carpeta backend):   ./compilar_arm.sh

AS=${AS:-as}
LD=${LD:-ld}
AQUI="$(cd "$(dirname "$0")" && pwd)"
ARM="$AQUI/../arm64"
BIN="$AQUI/bin"
TEMP="$(mktemp -d)"
mkdir -p "$BIN"

# nombre del ejecutable  y  carpeta donde se busca
MODULOS="evaluar_gas:gas control_luz:luz timer_garaje:garaje control_bomba:bomba"

for modulo in $MODULOS; do
    nombre="${modulo%%:*}"
    carpeta="${modulo##*:}"

    # el .s puede estar en arm64/<carpeta>/ o directo en arm64/
    fuente=""
    for f in "$ARM/$carpeta/$nombre.s" "$ARM/$nombre.s"; do
        [ -f "$f" ] && fuente="$f" && break
    done
    utils=""
    for f in "$ARM/$carpeta/utils.s" "$ARM/utils.s"; do
        [ -f "$f" ] && utils="$f" && break
    done

    if [ -z "$fuente" ]; then
        echo "FALTA     $nombre  (todavía no está en arm64/)"
        continue
    fi

    objetos="$TEMP/$nombre.o"
    if ! "$AS" -g -o "$TEMP/$nombre.o" "$fuente"; then
        echo "ERROR     $nombre  (revisar $fuente)"
        continue
    fi
    if [ -n "$utils" ]; then
        "$AS" -g -o "$TEMP/${nombre}_utils.o" "$utils" && objetos="$objetos $TEMP/${nombre}_utils.o"
    fi
    if "$LD" -o "$BIN/$nombre" $objetos; then
        echo "OK        $nombre  -> backend/bin/$nombre"
    else
        echo "ERROR     $nombre  (no se pudo enlazar)"
    fi
done

rm -rf "$TEMP"
