"""Ejercicio 2. Cliente C++ nativo y ARM, rampa, CSV y disparo común."""
import json
from pathlib import Path
import shlex

from .soporte import (CLIENTE_ARM, cliente_nativo, comprobar_fila, comprobar_rampa,
                      control, ejecutar, filas_csv, placa)


def test_cmake_compila_en_cpp17_con_avisos(tmp_path):
    # GCC de Mint ya usa C++17 por defecto. Un valor inicial anterior permite
    # observar si el proyecto declara realmente el estándar que necesita.
    ejecutar("cmake", "-S", "proyecto_sea", "-B", tmp_path, "-DCMAKE_BUILD_TYPE=Debug",
             "-DCMAKE_CXX_COMPILER=g++;-std=c++14", "-DCMAKE_EXPORT_COMPILE_COMMANDS=ON",
             "-DCMAKE_CXX_FLAGS:STRING=")
    ejecutar("cmake", "--build", tmp_path, "--target", "biofet-adquirir")
    fuentes = {Path("proyecto_sea", nombre).resolve() for nombre in ("adquirir.cpp", "instrumento.cpp")}
    comandos = json.loads((tmp_path / "compile_commands.json").read_text())
    observadas = set()
    for entrada in comandos:
        fuente = Path(entrada["file"]).resolve()
        if fuente not in fuentes:
            continue
        observadas.add(fuente)
        opciones = shlex.split(entrada["command"])
        dialectos = [op for op in opciones if op.startswith("-std=") or op == "-ansi"]
        assert dialectos and dialectos[-1] in ("-std=c++17", "-std=gnu++17", "-std=c++1z", "-std=gnu++1z"), (
            f"{fuente.name}: declarad C++17 en CMake. Dialectos observados: {dialectos}"
        )
        assert "-w" not in opciones, f"{fuente.name}: la opción -w silencia los avisos"
        grupos = (("-Wall", ("-Wall",), "-Wno-all"),
                  ("-Wextra", ("-Wextra", "-W"), "-Wno-extra"),
                  ("-Wpedantic", ("-Wpedantic", "-pedantic", "-pedantic-errors"), "-Wno-pedantic"))
        for nombre, activan, desactiva in grupos:
            efectivas = [op for op in opciones if op in activan or op == desactiva]
            assert efectivas and efectivas[-1] in activan, f"{fuente.name}: faltan los avisos {nombre} en la compilación"
    assert observadas == fuentes, "El proyecto debe compilar las dos unidades de adquisición"


def test_consignas_y_rampa_nativas(tmp_path, monkeypatch):
    adc0, adc1 = 12345, 45678
    for nombre, inicial in (("dac0", -1), ("dac1", -1), ("trigger", 0), ("adc0", adc0), ("adc1", adc1)):
        (tmp_path / nombre).write_text(f"{inicial}\n")
    salida = ejecutar(cliente_nativo(), "fijo", "--ruta", tmp_path, "--dac0", "11", "--dac1", "3971")
    filas = filas_csv(salida.stdout)
    assert len(filas) == 1
    assert (int(filas[0]["adc0"]), int(filas[0]["adc1"])) == (adc0, adc1)
    comprobar_fila(filas[0], 0, 0, 11, 3971)
    assert [int((tmp_path / n).read_text()) for n in ("dac0", "dac1", "trigger")] == [11, 3971, 1]
    monkeypatch.setenv("BIOFET_RUTA", str(tmp_path))
    barrido = ejecutar(cliente_nativo(), "barrido", "--pasos", "7", "--repeticiones", "2")
    comprobar_rampa(filas_csv(barrido.stdout), 7, 2)
    (tmp_path / "adc0").write_text("65536\n")
    assert ejecutar(cliente_nativo(), "fijo", "--ruta", tmp_path, correcto=False).returncode != 0, "Un ADC fuera de rango debe producir error"


def test_fijo_y_rampa_en_arm():
    assert placa("uname", "-m").stdout.strip() == "aarch64"
    for modo in ("fijo", "barrido"):
        control("escenario", "100fM", "--semilla", "17")
        opciones = ("--dac0", "4095", "--dac1", "37") if modo == "fijo" else ("--pasos", "7")
        p = placa(CLIENTE_ARM, modo, *opciones, "--repeticiones", "2")
        filas = filas_csv(p.stdout)
        if modo == "fijo":
            assert len(filas) == 2
            for n, fila in enumerate(filas):
                comprobar_fila(fila, 0, n, 4095, 37)
        else:
            comprobar_rampa(filas, 7, 2)
        traza = control("traza")
        assert len(traza) == len(filas), "El banco debe recibir un disparo por fila CSV"
        for fila, disparo in zip(filas, traza):
            for campo in ("dac0", "dac1", "adc0", "adc1"):
                assert int(fila[campo]) == disparo[campo], f"El campo {campo} difiere de la traza real del banco"
    p = placa(CLIENTE_ARM, "fijo", "--dac0", "4096", correcto=False)
    assert p.returncode != 0, "El cliente ARM debe comunicar por su retorno el error en la consigna"
