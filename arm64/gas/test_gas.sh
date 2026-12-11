#!/bin/bash
# Pruebas del módulo evaluar_gas
# Formato: lectura estado_actual esperado descripción

BIN=${BIN:-./evaluar_gas}
pasaron=0
fallaron=0

probar() {
    local lectura=$1 estado=$2 esperado=$3 desc=$4
    $BIN $lectura $estado
    local obtenido=$?
    if [ "$obtenido" -eq "$esperado" ]; then
        echo "OK    ./evaluar_gas $lectura $estado -> $obtenido  ($desc)"
        pasaron=$((pasaron + 1))
    else
        echo "FALLO ./evaluar_gas $lectura $estado -> $obtenido, esperaba $esperado  ($desc)"
        fallaron=$((fallaron + 1))
    fi
}

echo "== Evaluación normal (estado 1 o 2) =="
probar 100 1 1 "aire limpio"
probar 349 1 1 "justo debajo de precaución"
probar 350 1 2 "límite exacto de precaución"
probar 599 2 2 "justo debajo de peligro"
probar 600 1 3 "límite exacto de peligro"
probar 900 2 3 "peligro alto"
probar 320 2 1 "desde precaución baja a limpio"

echo "== Histéresis (estado 3) =="
probar 500 3 3 "sigue en peligro aunque baje de 600"
probar 340 3 3 "sigue en peligro aunque baje de 350"
probar 300 3 3 "300 no es menor que 300, sigue en peligro"
probar 299 3 1 "baja de 300, sale a aire limpio"
probar 700 3 3 "sube otra vez, sigue en peligro"

echo "== Errores de argumentos =="
probar 12a 1 0 "lectura no numérica"
probar "" 1 0 "lectura vacía"

echo
echo "Pasaron: $pasaron   Fallaron: $fallaron"
[ "$fallaron" -eq 0 ]
