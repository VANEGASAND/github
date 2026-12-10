"""Ejercicio 4. Contrasta capturas, salidas y calibración desde las corrientes registradas."""
import csv
import os
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np
import pytest

from .soporte import (CLIENTE_ARM, ESCENARIOS, PATRONES_M, comprobar_registro_oficial,
                      control, ejecutar, leer_barrido, leer_csv, placa)


@pytest.fixture(scope="module")
def campana(tmp_path_factory):
    puesto = 9
    destino = tmp_path_factory.mktemp("barridos")
    ejecutar("bash", "proyecto_sea/campana.sh", str(puesto), destino, timeout=180)
    return destino, puesto


def contrastar_capturas(destino, nombre, semilla, puesto):
    filas = leer_barrido(destino, nombre)
    opciones = ["--puesto", str(puesto)] if nombre == "incognita" else []
    control("escenario", nombre, "--semilla", str(semilla), *opciones)
    placa(CLIENTE_ARM, "barrido", "--pasos", "41", "--repeticiones", "3")
    traza = control("traza")
    assert len(traza) == len(filas), f"{nombre}: se esperaban 123 disparos reales"
    for fila, disparo in zip(filas, traza):
        for campo in ("dac0", "dac1", "adc0", "adc1"):
            assert int(fila[campo]) == disparo[campo], f"{nombre}: {campo} difiere al repetir el ensayo"


def test_registro_de_puesto_semillas_y_capturas(campana, tmp_path):
    destino, puesto = campana
    puesto_registrado, registro = comprobar_registro_oficial(destino)
    assert puesto_registrado == puesto
    for fila in registro:
        contrastar_capturas(destino, fila["escenario"], int(fila["semilla"]), puesto)

    # La elección del puesto también debe funcionar cuando lo pide Mint por teclado.
    # Esta copia evita escribir en el directorio resultados de la pareja.
    carpeta = tmp_path / "proyecto"
    carpeta.mkdir()
    (carpeta / "proyecto_sea").symlink_to(Path("proyecto_sea").resolve(), target_is_directory=True)
    otro_puesto = 2
    interactiva = subprocess.run(["bash", "proyecto_sea/campana.sh"], input=f"{otro_puesto}\n", cwd=carpeta,
                                 text=True, capture_output=True, timeout=180)
    assert interactiva.returncode == 0, f"campana.sh sin argumentos debe preguntar el puesto: {interactiva.stderr}"
    otro = carpeta / "resultados"
    puesto_interactivo, segundo = comprobar_registro_oficial(otro)
    assert puesto_interactivo == otro_puesto
    contrastar_capturas(otro, "incognita", int(segundo[-1]["semilla"]), otro_puesto)

    # Un error de entrada debe detectarse antes de crear archivos o modificar la placa.
    estado = control("estado")
    for invalido in ("0", "15", "mesa"):
        ruta = tmp_path / f"descartado-{invalido}"
        error = ejecutar("bash", "proyecto_sea/campana.sh", invalido, ruta, correcto=False)
        assert error.returncode != 0 and not ruta.exists()
        assert control("estado") == estado


@pytest.fixture
def control_aislado(tmp_path):
    """Registra las peticiones del script sin arrancar el banco ARM."""
    ordenes = tmp_path / "ordenes.txt"
    control = tmp_path / "control"
    control.write_text('#!/bin/bash\nprintf "%s\\n" "$*" >> "$ORDENES"\n', encoding="utf-8")
    control.chmod(0o755)
    entorno = {**os.environ, "BIOFET_CTL": str(control), "BIOFET_RUN": "local",
               "BIOFET_CLIENTE": "/bin/true", "PYTHON": "/bin/true", "ORDENES": str(ordenes)}
    return entorno, ordenes


@pytest.mark.parametrize("puesto,base", [(n, semilla) for n, semilla in enumerate(range(42, 108, 5), start=1)])
def test_semillas_oficiales_asignadas_a_cada_puesto(tmp_path, control_aislado, puesto, base):
    entorno, ordenes = control_aislado
    destino = tmp_path / "campaña"
    resultado = subprocess.run(["bash", "proyecto_sea/campana.sh", f"{puesto:02d}", destino],
                               capture_output=True, text=True, env=entorno, timeout=30)
    assert resultado.returncode == 0, resultado.stderr
    registro = leer_csv(destino / "ensayos.csv")
    assert [int(fila["semilla"]) for fila in registro] == list(range(base, base + len(ESCENARIOS)))
    assert [int(fila["puesto"]) for fila in registro] == [puesto] * len(ESCENARIOS)
    esperadas = [f"escenario {nombre} --semilla {base + indice}" for indice, nombre in enumerate(ESCENARIOS)]
    esperadas[-1] += f" --puesto {puesto}"
    assert ordenes.read_text(encoding="utf-8").splitlines() == esperadas


def test_semilla_explicita_para_exploracion(tmp_path, control_aislado):
    entorno, ordenes = control_aislado
    destino = tmp_path / "exploracion"
    resultado = subprocess.run(["bash", "proyecto_sea/campana.sh", "7", destino, "136"],
                               capture_output=True, text=True, env=entorno, timeout=30)
    assert resultado.returncode == 0, resultado.stderr
    registro = leer_csv(destino / "ensayos.csv")
    assert [int(fila["semilla"]) for fila in registro] == list(range(136, 141))
    assert ordenes.read_text(encoding="utf-8").splitlines()[0] == "escenario 1fM --semilla 136"


def resultados_desde_corrientes(directorio):
    """Calcula los coeficientes sin importar el código que se está evaluando."""
    amplitudes = {}
    resumen = leer_csv(directorio / "resumen.csv")
    assert [f["escenario"] for f in resumen] == list(ESCENARIOS)
    for linea in resumen:
        assert tuple(linea) == ("escenario", "offset_nA", "A_nA", "rms_residuo_nA")
        nombre = linea["escenario"]
        datos = leer_csv(directorio / f"{nombre}.csv")
        x = np.array([int(f["dac0"]) / 4095 for f in datos])
        diferencia = np.array([float(f["i0_nA"]) - float(f["i1_nA"]) for f in datos])
        g = np.sin(np.pi * x) ** 4
        b, a = np.polynomial.polynomial.polyfit(g, diferencia, 1)
        rms = np.sqrt(np.mean((diferencia - (b + a * g)) ** 2))
        obtenidos = [float(linea[c]) for c in ("offset_nA", "A_nA", "rms_residuo_nA")]
        np.testing.assert_allclose(obtenidos, (b, a, rms), rtol=0, atol=0.001,
                                   err_msg=f"{nombre}: el resumen debe coincidir con las corrientes registradas")
        amplitudes[nombre] = a

    log_c = np.log10(list(PATRONES_M.values()))
    patrones = [amplitudes[nombre] for nombre in PATRONES_M]
    intercepto, pendiente = np.polynomial.polynomial.polyfit(log_c, patrones, 1)
    estimada = 10 ** ((amplitudes["incognita"] - intercepto) / pendiente)
    return intercepto, pendiente, estimada, amplitudes


def comprobar_calibracion(directorio, puesto):
    intercepto, pendiente, estimada, amplitudes = resultados_desde_corrientes(directorio)
    filas = leer_csv(directorio / "calibracion.csv")
    assert len(filas) == 1
    registro = filas[0]
    assert tuple(registro) == ("puesto", "pendiente_nA_decada", "intercepto_nA", "concentracion_estimada_M")
    assert int(registro["puesto"]) == puesto
    assert float(registro["pendiente_nA_decada"]) == pytest.approx(pendiente, abs=.001)
    assert float(registro["intercepto_nA"]) == pytest.approx(intercepto, abs=.005)
    assert float(registro["concentracion_estimada_M"]) == pytest.approx(estimada, rel=.005, abs=0)
    return amplitudes


def desplazar_amplitud(origen, destino, cambio):
    filas = leer_csv(origen)
    for f in filas:
        x = int(f["dac0"]) / 4095
        medida = float(f["i0_nA"]) + cambio * np.sin(np.pi * x) ** 4
        f["i0_nA"] = f"{medida:.2f}"
        f["dif_nA"] = f"{float(f['i0_nA']) - float(f['i1_nA']):.2f}"
    with destino.open("w", encoding="utf-8", newline="") as fichero:
        escritor = csv.DictWriter(fichero, fieldnames=filas[0].keys())
        escritor.writeheader()
        escritor.writerows(filas)


def test_calibracion_de_cuatro_patrones_e_incognita(campana, tmp_path):
    from matplotlib.image import imread

    destino, puesto = campana
    esperados = {"ensayos.csv", "resumen.csv", "calibracion.csv", "calibracion.png"}
    esperados.update(f"{nombre}.csv" for nombre in ESCENARIOS)
    assert esperados == {p.name for p in destino.iterdir()}, "La campaña debe producir los nueve archivos del contrato"
    amplitudes = comprobar_calibracion(destino, puesto)
    figura = destino / "calibracion.png"
    pixeles = imread(figura)
    assert figura.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n" and np.ptp(pixeles[..., :3]) > 0

    # Cambian tanto un patrón interior como la incógnita, con el mismo puesto.
    # La concentración publicada debe seguir las corrientes modificadas y la nueva recta.
    shutil.copyfile(destino / "ensayos.csv", tmp_path / "ensayos.csv")
    extremos = [amplitudes["1fM"], amplitudes["1nM"]]
    fraccion = .32 if amplitudes["incognita"] > np.mean(extremos) else .68
    objetivo = extremos[0] + fraccion * (extremos[1] - extremos[0])
    for nombre in ESCENARIOS:
        origen, copia = destino / f"{nombre}.csv", tmp_path / f"{nombre}.csv"
        if nombre == "100fM":
            desplazar_amplitud(origen, copia, .7)
        elif nombre == "incognita":
            desplazar_amplitud(origen, copia, objetivo - amplitudes[nombre])
        else:
            shutil.copyfile(origen, copia)
    ejecutar(sys.executable, "proyecto_sea/analizar.py", tmp_path)
    comprobar_calibracion(tmp_path, puesto)
