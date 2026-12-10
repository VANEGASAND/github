import csv
import math
import subprocess

import pytest


def adquirir(cliente, atributos, *opciones):
    return subprocess.run([cliente, *opciones, "--ruta", str(atributos)], capture_output=True, text=True)


def test_adquisicion_fija_y_consignas(cliente, atributos):
    proc = adquirir(cliente, atributos, "fijo", "--dac0", "7", "--dac1", "3500")
    assert proc.returncode == 0, proc.stderr
    fila, = csv.DictReader(proc.stdout.splitlines())
    assert [int(fila[nombre]) for nombre in ("paso", "repeticion", "dac0", "dac1")] == [0, 0, 7, 3500]
    assert [int(fila[nombre]) for nombre in ("adc0", "adc1")] == [33011, 32917]
    i0, i1, diferencia = (float(fila[nombre]) for nombre in ("i0_nA", "i1_nA", "dif_nA"))
    assert all(map(math.isfinite, (i0, i1, diferencia)))
    assert diferencia == pytest.approx(i0 - i1)
    assert (atributos / "dac0").read_text().strip() == "7"
    assert (atributos / "dac1").read_text().strip() == "3500"
    assert (atributos / "trigger").read_text().strip() == "1"


def test_extremos_de_la_rampa(cliente, atributos):
    proc = adquirir(cliente, atributos, "barrido", "--pasos", "3", "--repeticiones", "2")
    assert proc.returncode == 0, proc.stderr
    filas = list(csv.DictReader(proc.stdout.splitlines()))
    assert [int(f["dac0"]) for f in filas] == [0, 0, 2048, 2048, 4095, 4095]
    assert all(f["dac0"] == f["dac1"] for f in filas)
    assert [int(f["repeticion"]) for f in filas] == [0, 1, 0, 1, 0, 1]


def test_codigo_adc_invalido(cliente, atributos):
    (atributos / "adc1").write_text("65536\n")
    assert adquirir(cliente, atributos, "fijo").returncode != 0


def test_periferico_ausente(cliente, atributos):
    (atributos / "trigger").unlink()
    assert adquirir(cliente, atributos, "fijo").returncode != 0
    assert not (atributos / "trigger").exists()
