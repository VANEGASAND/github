"""Operaciones compartidas por las pruebas públicas. Ejecutar desde ~/practica_6."""
import csv
import io
import json
import math
from pathlib import Path
import subprocess

import pytest


CLIENTE_ARM = "/usr/local/bin/biofet-adquirir"
PATRONES_M = {"1fM": 1e-15, "100fM": 1e-13, "10pM": 1e-11, "1nM": 1e-9}
ESCENARIOS = (*PATRONES_M, "incognita")
CAMPOS = ("paso", "repeticion", "dac0", "dac1", "adc0", "adc1", "i0_nA", "i1_nA", "dif_nA")


def ejecutar(*orden, correcto=True, timeout=90):
    try:
        p = subprocess.run(orden, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError as e:
        pytest.fail(f"No se encuentra {e.filename}. Ejecutad la prueba en Mint desde ~/practica_6.")
    except subprocess.TimeoutExpired:
        pytest.fail(f"La orden {orden[0]} superó {timeout} segundos.")
    if correcto and p.returncode:
        pytest.fail(f"Falló {' '.join(map(str, orden))} (código {p.returncode}).\n{p.stderr}\n{p.stdout[-800:]}")
    return p


def placa(*args, **kw):
    return ejecutar("biofet-run", *args, **kw)


def control(*args):
    return json.loads(ejecutar("biofet-ctl", *args).stdout)


def filas_csv(texto):
    lector = csv.DictReader(io.StringIO(texto))
    assert tuple(lector.fieldnames or ()) == CAMPOS, f"Cabecera CSV esperada: {','.join(CAMPOS)}"
    filas = list(lector)
    assert all(len(f) == len(CAMPOS) and None not in f.values() for f in filas), "Fila CSV incompleta o con columnas adicionales"
    return filas


def leer_csv(ruta):
    assert ruta.is_file(), f"Falta {ruta.name} en el directorio de la campaña"
    with ruta.open(encoding="utf-8", newline="") as fichero:
        return list(csv.DictReader(fichero))


def comprobar_fila(fila, paso, repeticion, dac0, dac1):
    for campo, esperado in zip(CAMPOS[:4], (paso, repeticion, dac0, dac1)):
        assert int(fila[campo]) == esperado, f"Paso {paso}, repetición {repeticion}: {campo} debe valer {esperado}"
    adc0, adc1 = int(fila["adc0"]), int(fila["adc1"])
    assert 0 <= adc0 <= 65535 and 0 <= adc1 <= 65535, "ADC fuera de 16 bits"
    i0, i1, diferencia = (float(fila[campo]) for campo in CAMPOS[-3:])
    assert all(map(math.isfinite, (i0, i1, diferencia))), "El CSV debe contener corrientes finitas"
    assert diferencia == pytest.approx(i0 - i1, rel=0, abs=1e-6), (
        f"Paso {paso}: la corriente diferencial debe ser i0_nA menos i1_nA"
    )


def comprobar_rampa(filas, pasos, repeticiones):
    assert len(filas) == pasos * repeticiones, f"Se esperaban {pasos * repeticiones} filas"
    for n, fila in enumerate(filas):
        k, rep = divmod(n, repeticiones)
        codigo = (2 * 4095 * k + pasos - 1) // (2 * (pasos - 1))
        comprobar_fila(fila, k, rep, codigo, codigo)



def leer_barrido(directorio, nombre):
    ruta = directorio / f"{nombre}.csv"
    assert ruta.is_file(), f"Falta {ruta}"
    try:
        filas = filas_csv(ruta.read_text(encoding="utf-8"))
        comprobar_rampa(filas, 41, 3)
    except (AssertionError, ValueError) as error:
        raise AssertionError(f"{ruta}: {error}") from error
    return filas


def comprobar_registro_oficial(directorio):
    ruta = directorio / "ensayos.csv"
    assert ruta.is_file(), f"Falta {ruta}"
    registro = leer_csv(ruta)
    campos = ("escenario", "semilla", "puesto", "concentracion_M")
    assert len(registro) == len(ESCENARIOS) and all(
        tuple(fila) == campos and None not in fila.values() for fila in registro
    ), f"{ruta}: se esperan cinco escenarios con sus semillas, puesto y concentración"
    assert [fila["escenario"] for fila in registro] == list(ESCENARIOS), (
        f"{ruta}: deben figurar los cuatro patrones en orden y después la incógnita"
    )

    puesto = int(registro[0]["puesto"])
    assert 1 <= puesto <= 14 and all(int(fila["puesto"]) == puesto for fila in registro), (
        f"{ruta}: los cinco escenarios deben usar el mismo puesto (1–14)"
    )
    inicial = 42 + 5 * (puesto - 1)
    assert [int(fila["semilla"]) for fila in registro] == list(range(inicial, inicial + len(ESCENARIOS))), (
        f"{ruta}: se esperan las semillas oficiales consecutivas a partir de {inicial} para el puesto {puesto}"
    )
    for fila in registro[:-1]:
        nombre = fila["escenario"]
        assert float(fila["concentracion_M"]) == PATRONES_M[nombre], f"{ruta}: concentración incorrecta en {nombre}"
    assert not registro[-1]["concentracion_M"].strip(), f"{ruta}: dejad vacía la concentración de la incógnita"
    return puesto, registro


def cliente_nativo():
    ruta = Path("proyecto_sea/build-native/biofet-adquirir").resolve()
    assert ruta.is_file(), "Compilad el binario nativo en proyecto_sea/build-native mediante CMake (Debug)."
    return str(ruta)
