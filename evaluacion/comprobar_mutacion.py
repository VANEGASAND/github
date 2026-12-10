"""Comprueba la eficacia de las pruebas propias de E3 y conserva tres registros."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

import pytest


PROYECTO = Path("proyecto_sea")
PRUEBAS = PROYECTO / "tests" / "test_pareja.py"
FASES = ("antes", "mutacion", "despues")
MUTACION_DETECTADA = 10


class Ejecucion:
    def __init__(self):
        self.aprobadas = 0
        self.fallos = 0
        self.incidencias = 0
        self.aserciones = []

    def pytest_runtest_logreport(self, report):
        if report.skipped or hasattr(report, "wasxfail"):
            self.incidencias += 1
        elif report.when == "call":
            self.aprobadas += int(report.passed)
            self.fallos += int(report.failed)
        else:
            self.incidencias += int(report.failed)

    def pytest_exception_interact(self, node, call, report):
        if report.when == "call" and call.excinfo.errisinstance(AssertionError):
            self.aserciones.append(node.nodeid)


def pytest_en_fase(fase):
    if fase == "mutacion":
        sys.path.insert(0, str(PROYECTO.resolve()))
        import analizar

        original = analizar.ajustar

        def ajuste_mutado(*args, **kwargs):
            offset, amplitud, rms = original(*args, **kwargs)
            return offset, amplitud + 0.5, rms

        analizar.ajustar = ajuste_mutado
        print("Mutación temporal: +0,5 nA en la amplitud devuelta por ajustar().", flush=True)

    ejecucion = Ejecucion()
    codigo = pytest.main(["-q", "--tb=short", "-p", "no:cacheprovider", str(PRUEBAS)],
                         plugins=[ejecucion])
    print(f"Código de salida de pytest: {int(codigo)}")
    if ejecucion.incidencias:
        print("Hay pruebas omitidas o con un estado inesperado.")
        return 2
    if fase == "mutacion":
        cumple = (codigo == pytest.ExitCode.TESTS_FAILED and ejecucion.aserciones
                  and ejecucion.fallos == len(ejecucion.aserciones)
                  and ejecucion.aprobadas + ejecucion.fallos >= 2)
        if cumple:
            print("Aserciones que detectaron la mutación:")
            for nombre in ejecucion.aserciones:
                print(f"  {nombre}")
            return MUTACION_DETECTADA
        print("Se requieren al menos dos pruebas ejecutadas y un fallo de aserción con la mutación.")
        return 2
    if codigo == pytest.ExitCode.OK and ejecucion.aprobadas >= 2:
        return 0
    print("Las dos pruebas propias deben pasar con la implementación correcta.")
    return 2


def comprobar(directorio):
    if not PRUEBAS.is_file():
        raise ValueError(f"No se encuentra {PRUEBAS}. Ejecutad el comando desde la raíz de la práctica.")
    directorio.mkdir(parents=True, exist_ok=True)
    entorno = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    estados = []
    for fase in FASES:
        registro = directorio / f"pytest-{fase}.txt"
        with registro.open("w", encoding="utf-8") as salida:
            proceso = subprocess.run(
                [sys.executable, "-m", "evaluacion.comprobar_mutacion", "--fase", fase],
                stdout=salida, stderr=subprocess.STDOUT, env=entorno, timeout=120,
            )
        estados.append(proceso.returncode)
        print(f"{fase}: {registro}")
    if estados != [0, MUTACION_DETECTADA, 0]:
        print("La secuencia debe ser pasa, detecta la mutación, pasa. Revisad los tres registros.", file=sys.stderr)
        return 1
    print("Las pruebas pasan, detectan la mutación y vuelven a pasar.")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directorio", type=Path, nargs="?", default=Path("evidencias"),
                        help="destino de los tres registros")
    parser.add_argument("--fase", choices=FASES, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.fase:
        return pytest_en_fase(args.fase)
    try:
        return comprobar(args.directorio)
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        parser.exit(2, f"No se ha completado la comprobación: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
