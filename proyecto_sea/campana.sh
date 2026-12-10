#!/usr/bin/env bash
# Desde Mint: bash proyecto_sea/campana.sh [PUESTO [directorio_resultados [semilla_base]]]
set -euo pipefail

if (( $# > 3 )); then echo 'Uso: campana.sh [PUESTO [directorio [semilla_base]]]' >&2; exit 2; fi
if (( $# == 0 )); then
    printf 'Número del puesto (1–14): ' >&2
    read -r puesto || { echo 'Falta el número de puesto.' >&2; exit 2; }
else
    puesto=$1
fi
[[ $puesto =~ ^(0?[1-9]|1[0-4])$ ]] || { echo 'Puesto: entero de 1 a 14.' >&2; exit 2; }
puesto=$((10#$puesto))
destino=${2-resultados}
# Las campañas oficiales toman la primera semilla asignada al puesto.
# El tercer argumento permite explorar con otra semilla fuera de la entrega.
semilla=$((42 + 5 * (puesto - 1)))
if (( $# == 3 )); then semilla=$3; fi
[[ $semilla =~ ^[0-9]{1,6}$ ]] || { echo 'Semilla base: entero de 0 a 999999.' >&2; exit 2; }
semilla=$((10#$semilla))
[[ -n $destino ]] || { echo 'Indique un directorio para los resultados.' >&2; exit 2; }
destino=$(realpath -m -- "$destino")
if [[ -e $destino ]] && { [[ ! -d $destino ]] || [[ -n $(ls -A -- "$destino") ]]; }; then
    echo 'Elegid un directorio nuevo o vacío para esta campaña.' >&2
    exit 2
fi

control=${BIOFET_CTL:-biofet-ctl}
runner=${BIOFET_RUN:-biofet-run}
cliente=${BIOFET_CLIENTE:-/usr/local/bin/biofet-adquirir}
orden=("$runner" "$cliente")
if [[ $runner == local ]]; then orden=("$cliente"); fi
opciones=(--pasos 41 --repeticiones 3)
if [[ -n ${BIOFET_RUTA:-} ]]; then opciones+=(--ruta "$BIOFET_RUTA"); fi
codigo=$(cd -- "$(dirname -- "$0")" && pwd)
padre=$(dirname -- "$destino")
mkdir -p -- "$padre"
temporal=$(mktemp -d -- "$padre/.biofet-XXXXXX")
trap 'rm -rf -- "$temporal"' EXIT
printf 'escenario,semilla,puesto,concentracion_M\n' > "$temporal/ensayos.csv"

escenarios=(1fM 100fM 10pM 1nM incognita)
concentraciones=(1e-15 1e-13 1e-11 1e-9 '')
for i in "${!escenarios[@]}"; do
    escenario=${escenarios[i]}
    # P6: configurad la muestra con "$control" y su semilla. Solo la incógnita
    # requiere --puesto "$puesto". Después lanzad el barrido con "${orden[@]}"
    # y "${opciones[@]}" y guardad su salida en "$temporal/$escenario.csv".
    printf '%s,%s,%s,%s\n' "$escenario" "$semilla" "$puesto" "${concentraciones[i]}" >> "$temporal/ensayos.csv"
    semilla=$((semilla + 1))
done

"${PYTHON:-python3}" "$codigo/analizar.py" "$temporal"
mv -T -- "$temporal" "$destino"
