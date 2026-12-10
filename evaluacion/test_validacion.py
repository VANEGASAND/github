"""Ejercicio 5. Resolución por el CSV y validación de un patrón apartado."""
import csv
import math
from pathlib import Path
import sys

import numpy as np
import pytest

from .soporte import (CAMPOS, CLIENTE_ARM, ESCENARIOS, PATRONES_M, cliente_nativo,
                      comprobar_registro_oficial, control, ejecutar, filas_csv,
                      leer_barrido, leer_csv, placa)
from .test_campana import comprobar_calibracion


def comprobar_corrientes(fila):
    adc0, adc1 = int(fila["adc0"]), int(fila["adc1"])
    cuentas = (adc0 - 32768, adc1 - 32768, adc0 - adc1)
    for campo, esperada in zip(CAMPOS[-3:], cuentas):
        assert float(fila[campo]) == pytest.approx(esperada * 0.05, rel=0, abs=1e-6), (
            f"{campo}: el CSV no respeta la escala de 0,05 nA por cuenta con ADC {adc0}, {adc1}"
        )


def test_resolucion_nativa(tmp_path):
    for nombre in ("dac0", "dac1", "trigger"):
        (tmp_path / nombre).touch()
    for adc0, adc1 in ((32767, 32768), (32768, 32769), (32769, 32768), (0, 65535), (65535, 0)):
        (tmp_path / "adc0").write_text(f"{adc0}\n")
        (tmp_path / "adc1").write_text(f"{adc1}\n")
        fila, = filas_csv(ejecutar(cliente_nativo(), "fijo", "--ruta", tmp_path).stdout)
        assert tuple(int(fila[nombre]) for nombre in ("adc0", "adc1")) == (adc0, adc1)
        comprobar_corrientes(fila)


def test_resolucion_en_arm():
    assert placa("uname", "-m").stdout.strip() == "aarch64"
    control("escenario", "1nM", "--semilla", "42")
    capturas = filas_csv(placa(CLIENTE_ARM, "fijo", "--dac0", "0", "--dac1", "0",
                              "--repeticiones", "16").stdout)
    assert len(capturas) == 16
    for fila in capturas:
        comprobar_corrientes(fila)


def escribir_ensayo(ruta, amplitud):
    with ruta.open("w", newline="", encoding="utf-8") as fichero:
        escritor = csv.writer(fichero)
        escritor.writerow(CAMPOS)
        for paso, dac in enumerate((0, 2048, 4095)):
            cuentas = round(amplitud / 0.05) if dac == 2048 else 0
            corriente = f"{0.05 * cuentas:.2f}"
            escritor.writerow((paso, 0, dac, dac, 32768 + cuentas, 32768, corriente, "0.00", corriente))


def escribir_campana(directorio, amplitud, semilla_base=72):
    with (directorio / "ensayos.csv").open("w", newline="", encoding="utf-8") as fichero:
        escritor = csv.writer(fichero)
        escritor.writerow(("escenario", "semilla", "puesto", "concentracion_M"))
        for semilla, nombre in enumerate(ESCENARIOS, start=semilla_base):
            escritor.writerow((nombre, semilla, 7, PATRONES_M.get(nombre, "")))
    for nombre, respuesta in zip(PATRONES_M, (1.0, 4.0, amplitud, 10.0)):
        escribir_ensayo(directorio / f"{nombre}.csv", respuesta)


@pytest.mark.parametrize("amplitud,error,cumple", [
    (7.15, 0.10, True),
    (7.60, 0.40, False),
    (6.40, -0.40, False),
])
def test_validacion_aparta_10pm_y_respeta_el_limite(tmp_path, amplitud, error, cumple):
    escribir_campana(tmp_path, amplitud)

    # La validación trabaja con los patrones y conserva la calibración de cuatro puntos.
    calibracion = tmp_path / "calibracion.csv"
    calibracion.write_text("producto de la calibración con cuatro patrones\n", encoding="utf-8")
    conservados = {ruta.name: ruta.read_bytes() for ruta in tmp_path.iterdir()}
    resultado = ejecutar(sys.executable, "proyecto_sea/analizar.py", tmp_path, "--validar")
    assert {ruta.name: ruta.read_bytes() for ruta in tmp_path.iterdir() if ruta.name != "validacion.csv"} == conservados
    assert f"Cumple: {'si' if cumple else 'no'}." in resultado.stdout
    datos, = leer_csv(tmp_path / "validacion.csv")
    assert datos["puesto"] == "7"
    assert datos["patron_validacion"] == "10pM"
    assert datos["patrones_ajuste"].split() == ["1fM", "100fM", "1nM"]
    assert float(datos["pendiente_nA_decada"]) == pytest.approx(1.5)
    assert float(datos["intercepto_nA"]) == pytest.approx(23.5)
    assert float(datos["concentracion_referencia_M"]) == PATRONES_M["10pM"]
    cociente = float(datos["concentracion_estimada_M"]) / PATRONES_M["10pM"]
    assert math.log10(cociente) == pytest.approx(error, abs=1e-6)
    assert float(datos["error_decadas"]) == pytest.approx(abs(error), abs=1e-6)
    assert float(datos["limite_decadas"]) == 0.15
    assert datos["cumple"] == ("si" if cumple else "no")


@pytest.mark.parametrize("problema", ["semillas exploratorias", "captura ausente"])
def test_error_de_ejecucion_se_distingue_y_no_sobrescribe_evidencias(tmp_path, problema):
    escribir_campana(tmp_path, 7.15, semilla_base=42 if problema == "semillas exploratorias" else 72)
    if problema == "captura ausente":
        (tmp_path / "10pM.csv").unlink()
    (tmp_path / "validacion.csv").write_text("Validación previa\n", encoding="utf-8")
    conservados = {ruta.name: ruta.read_bytes() for ruta in tmp_path.iterdir()}
    resultado = ejecutar(sys.executable, "proyecto_sea/analizar.py", tmp_path, "--validar", correcto=False)
    assert resultado.returncode != 0
    assert "El análisis de validación no se completó" in resultado.stderr
    assert "Cumple:" not in resultado.stdout
    assert {ruta.name: ruta.read_bytes() for ruta in tmp_path.iterdir()} == conservados



def test_validacion_de_la_entrega():
    final = Path("resultados/final")
    puesto, _ = comprobar_registro_oficial(final)
    for nombre in ESCENARIOS:
        for fila in leer_barrido(final, nombre):
            try:
                comprobar_corrientes(fila)
            except AssertionError as error:
                raise AssertionError(
                    f"{final}/{nombre}.csv, paso {fila['paso']}, repetición {fila['repeticion']}: {error}"
                ) from error

    amplitudes = comprobar_calibracion(final, puesto)
    referencia = PATRONES_M["10pM"]
    otros = [nombre for nombre in PATRONES_M if nombre != "10pM"]
    log_c = np.log10([PATRONES_M[nombre] for nombre in otros])
    intercepto, pendiente = np.polynomial.polynomial.polyfit(log_c, [amplitudes[nombre] for nombre in otros], 1)
    assert pendiente > 0, "La recta de los tres patrones debe ser creciente"
    estimada = 10 ** ((amplitudes["10pM"] - intercepto) / pendiente)
    error = abs(math.log10(estimada) - math.log10(referencia))
    limite = 0.15

    ruta = final / "validacion.csv"
    assert ruta.is_file(), f"Falta {ruta}. Ejecutad analizar.py resultados/final --validar"
    filas = leer_csv(ruta)
    assert len(filas) == 1, f"{ruta}: se espera un único resultado del patrón reservado"
    datos = filas[0]
    assert int(datos["puesto"]) == puesto, f"{ruta}: el puesto debe coincidir con ensayos.csv"
    assert datos["patron_validacion"] == "10pM", f"{ruta}: el patrón reservado debe ser 10pM"
    assert datos["patrones_ajuste"].split() == otros, f"{ruta}: ajustad la recta con 1fM, 100fM y 1nM"
    assert float(datos["concentracion_referencia_M"]) == referencia, f"{ruta}: referencia de 10 pM en mol/L"
    assert float(datos["limite_decadas"]) == limite, f"{ruta}: aplicad el límite de 0,15 décadas"
    magnitudes = {"pendiente_nA_decada": pendiente, "intercepto_nA": intercepto,
                  "concentracion_estimada_M": estimada}
    for campo, esperado in magnitudes.items():
        assert float(datos[campo]) == pytest.approx(esperado, rel=1e-6, abs=0), (
            f"{ruta}: {campo} debe coincidir con el valor recalculado desde las corrientes: {esperado:.9g}"
        )
    assert float(datos["error_decadas"]) == pytest.approx(error, rel=1e-6, abs=1e-9), (
        f"{ruta}: el error recalculado desde las corrientes es {error:.9g} décadas"
    )
    decision = "si" if error <= limite else "no"
    assert datos["cumple"] == decision, (
        f"{ruta}: con error {error:.6g} y límite {limite:g}, debe constar cumple={decision}"
    )


def test_reproducibilidad_de_la_entrega():
    provisional = Path("resultados/provisional")
    final = Path("resultados/final")
    puesto_inicial, _ = comprobar_registro_oficial(provisional)
    puesto_final, _ = comprobar_registro_oficial(final)
    assert puesto_inicial == puesto_final, (
        f"Las campañas deben usar el mismo puesto y sus mismas semillas: "
        f"provisional usa {puesto_inicial}, final usa {puesto_final}"
    )
    for nombre in ESCENARIOS:
        anteriores = leer_barrido(provisional, nombre)
        corregidas = leer_barrido(final, nombre)
        for anterior, corregida in zip(anteriores, corregidas):
            for campo in CAMPOS[:6]:
                assert int(anterior[campo]) == int(corregida[campo]), (
                    f"{nombre}, paso {corregida['paso']}, repetición {corregida['repeticion']}: "
                    f"{campo} difiere entre provisional ({anterior[campo]}) y final ({corregida[campo]})"
                )
