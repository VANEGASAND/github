"""Calibra o valida los barridos del instrumento BioFET."""

import argparse
import csv
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np


PATRONES = {"1fM": 1e-15, "100fM": 1e-13, "10pM": 1e-11, "1nM": 1e-9}
ESCENARIOS = (*PATRONES, "incognita")
PATRON_VALIDACION = "10pM"
LIMITE_VALIDACION_DEC = 0.15


def cargar(ruta):
    with ruta.open(encoding="utf-8", newline="") as fichero:
        filas = list(csv.DictReader(fichero))
    if not filas:
        raise ValueError(f"{ruta}: no hay muestras")
    dac0 = np.array([int(f["dac0"]) for f in filas])
    dac1 = np.array([int(f["dac1"]) for f in filas])
    if not np.array_equal(dac0, dac1):
        raise ValueError(f"{ruta}: los dos DAC deben recorrer la misma rampa")
    i0 = np.array([float(f["i0_nA"]) for f in filas])
    i1 = np.array([float(f["i1_nA"]) for f in filas])
    return dac0 / 4095.0, i0, i1


def perfil(x):
    return np.sin(np.pi * x) ** 4


def ajustar(x, diferencia):
    """Devuelve offset, amplitud y RMS de los residuos, expresados en nA."""
    # P6: ajustad una constante y el coeficiente de perfil(x) con np.linalg.lstsq.
    # Calculad los residuos sobre los puntos medidos y su RMS.
    raise NotImplementedError("Completad ajustar().")


def calibrar(concentraciones, amplitudes, amplitud_incognita):
    """Devuelve pendiente, intercepto y concentración estimada en mol/L."""
    # P6: ajustad una recta con los log10(C/1 M) de los patrones recibidos y sus amplitudes medidas.
    # Despejad log10(C/1 M) para la amplitud que se quiere estimar. Volved a mol/L.
    raise NotImplementedError("Completad calibrar().")


def leer_puesto(directorio, *, campana_oficial=False):
    with (directorio / "ensayos.csv").open(newline="", encoding="utf-8") as f:
        registro = list(csv.DictReader(f))
    if [f["escenario"] for f in registro] != list(ESCENARIOS):
        raise ValueError("El registro debe contener los cuatro patrones en orden y la incógnita.")
    puestos = {int(f["puesto"]) for f in registro}
    if len(puestos) != 1 or not 1 <= min(puestos) <= 14:
        raise ValueError("Las cinco muestras deben corresponder al mismo puesto (1–14).")
    for fila in registro[:-1]:
        if float(fila["concentracion_M"]) != PATRONES[fila["escenario"]]:
            raise ValueError(f"Concentración incorrecta del patrón {fila['escenario']}.")
    if registro[-1]["concentracion_M"].strip():
        raise ValueError("La concentración de la incógnita debe estimarse a partir de las medidas.")
    puesto = puestos.pop()
    if campana_oficial:
        inicial = 42 + 5 * (puesto - 1)
        asignadas = list(range(inicial, inicial + len(ESCENARIOS)))
        if [int(fila["semilla"]) for fila in registro] != asignadas:
            raise ValueError(f"El puesto {puesto} requiere las semillas oficiales {asignadas[0]}–{asignadas[-1]}, en ese orden.")
    return puesto


def analizar(directorio):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    puesto = leer_puesto(directorio)
    fig, (bruto, diferencial, curva) = plt.subplots(1, 3, figsize=(15, 4.8), constrained_layout=True)
    rejilla = np.linspace(0, 1, 200)
    resultados = {}
    for nombre in ESCENARIOS:
        x, i0, i1 = cargar(directorio / f"{nombre}.csv")
        diferencia = i0 - i1
        b, a, rms = ajustar(x, diferencia)
        resultados[nombre] = b, a, rms
        if nombre == "1nM":
            bruto.scatter(x, i0, s=12, label="Activo")
            bruto.scatter(x, i1, s=12, marker="x", label="Referencia")
        linea, = diferencial.plot(rejilla, b + a * perfil(rejilla), label=nombre)
        diferencial.scatter(x, diferencia, s=8, alpha=0.36, color=linea.get_color())
    bruto.set(title="Canales del patrón de 1 nM", ylabel="Corriente (nA)")
    diferencial.set(title="Cinco barridos diferenciales", ylabel="Activo − referencia (nA)")
    for eje in (bruto, diferencial):
        eje.set_xlabel("Tensión normalizada (DAC / 4095)")
        eje.legend(fontsize="small")
        eje.grid(alpha=0.2)

    patrones_c = np.array(list(PATRONES.values()))
    patrones_a = np.array([resultados[n][1] for n in PATRONES])
    a_incognita = resultados["incognita"][1]
    pendiente, intercepto, estimada = calibrar(patrones_c, patrones_a, a_incognita)
    eje_c = np.geomspace(patrones_c.min(), patrones_c.max(), 100)
    curva.set_xscale("log")
    curva.plot(eje_c, pendiente * np.log10(eje_c) + intercepto, color="#51606c", label="Recta ajustada")
    curva.scatter(patrones_c, patrones_a, s=40, zorder=3, label="Patrones medidos")
    curva.scatter(estimada, a_incognita, marker="D", s=48, color="#ad491c", zorder=4, label=f"Incógnita · puesto {puesto}")
    curva.axvline(estimada, ls=":", lw=1, color="#ad491c")
    curva.set_xticks(patrones_c, ["1 fM", "100 fM", "10 pM", "1 nM"])
    curva.set(title="Calibración semilogarítmica", xlabel="Concentración (mol/L)", ylabel="Amplitud A (nA)")
    curva.legend(fontsize="small")
    curva.grid(alpha=0.2)
    fig.savefig(directorio / "calibracion.png", dpi=150)
    plt.close(fig)

    with (directorio / "resumen.csv").open("w", encoding="utf-8", newline="") as f:
        escritor = csv.writer(f)
        escritor.writerow(["escenario", "offset_nA", "A_nA", "rms_residuo_nA"])
        for nombre, parametros in resultados.items():
            escritor.writerow([nombre, *(f"{v:.4f}" for v in parametros)])
    with (directorio / "calibracion.csv").open("w", encoding="utf-8", newline="") as f:
        escritor = csv.writer(f)
        escritor.writerow(["puesto", "pendiente_nA_decada", "intercepto_nA", "concentracion_estimada_M"])
        escritor.writerow([puesto, f"{pendiente:.9g}", f"{intercepto:.9g}", f"{estimada:.9g}"])
    print(f"Puesto {puesto}. Concentración estimada: {estimada:.6g} mol/L.")


def validar_patron(directorio):
    """Estima el patrón apartado de una campaña con sus semillas oficiales."""
    puesto = leer_puesto(directorio, campana_oficial=True)
    amplitudes = {}
    for nombre in PATRONES:
        x, i0, i1 = cargar(directorio / f"{nombre}.csv")
        _, amplitudes[nombre], _ = ajustar(x, i0 - i1)

    patrones_ajuste = [nombre for nombre in PATRONES if nombre != PATRON_VALIDACION]
    referencia = PATRONES[PATRON_VALIDACION]
    pendiente, intercepto, estimada = calibrar(
        [PATRONES[nombre] for nombre in patrones_ajuste],
        [amplitudes[nombre] for nombre in patrones_ajuste],
        amplitudes[PATRON_VALIDACION],
    )
    error = abs(np.log10(estimada) - np.log10(referencia))
    cumple = error <= LIMITE_VALIDACION_DEC
    resultado = "si" if cumple else "no"
    fichero = NamedTemporaryFile(mode="w", encoding="utf-8", newline="", dir=directorio,
                                 prefix=".validacion-", delete=False)
    temporal = Path(fichero.name)
    try:
        with fichero:
            escritor = csv.writer(fichero)
            escritor.writerow(["puesto", "patron_validacion", "patrones_ajuste",
                               "concentracion_referencia_M", "concentracion_estimada_M",
                               "pendiente_nA_decada", "intercepto_nA", "error_decadas", "limite_decadas", "cumple"])
            escritor.writerow([puesto, PATRON_VALIDACION, " ".join(patrones_ajuste),
                               f"{referencia:.9g}", f"{estimada:.9g}", f"{pendiente:.9g}", f"{intercepto:.9g}",
                               f"{error:.9g}", f"{LIMITE_VALIDACION_DEC:g}", resultado])
        temporal.replace(directorio / "validacion.csv")
    finally:
        temporal.unlink(missing_ok=True)
    print(f"Patrón apartado: {PATRON_VALIDACION}. Referencia: {referencia:.6g} mol/L. "
          f"Estimación: {estimada:.6g} mol/L. Error: {error:.6g} décadas "
          f"(límite: {LIMITE_VALIDACION_DEC:g}). Cumple: {resultado}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directorio", type=Path)
    parser.add_argument("--validar", action="store_true",
                        help="validar el patrón de 10 pM con los otros tres y escribir validacion.csv")
    args = parser.parse_args()
    if args.validar:
        try:
            validar_patron(args.directorio)
        except (OSError, ValueError, KeyError) as error:
            parser.exit(1, f"El análisis de validación no se completó: {error}\n")
    else:
        analizar(args.directorio)
