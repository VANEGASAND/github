"""Device Tree y drivers en C. Requiere el árbol y los módulos compilados y cargados."""
from pathlib import Path
from .soporte import control, ejecutar, placa

# Contrato de registros del banco disponible en la guía del entorno.
CANALES = (("dac0", "dac", 0x47F00000), ("dac1", "dac", 0x47F01000),
           ("adc0", "adc", 0x47F02000), ("adc1", "adc", 0x47F03000),
           ("trigger", "trigger", 0x47F04000))


def test_dt_compilado_y_modulos_cargados():
    dtb = Path("kernel/build/biofet.dtb")
    assert dtb.is_file(), "Construid el árbol y los módulos con make -C kernel y reiniciad la placa."
    modulos = {l.split()[0].replace("-", "_") for l in placa("cat", "/proc/modules").stdout.splitlines()}
    for alias, tipo, direccion in CANALES:
        nodo = f"/{tipo}@{direccion:x}"
        compatible = ejecutar("fdtget", "-t", "s", dtb, nodo, "compatible").stdout.split()
        assert f"sea,biofet-{tipo}" in compatible, f"Cadena compatible incorrecta en {nodo}"
        reg = ejecutar("fdtget", "-t", "x", dtb, nodo, "reg").stdout.split()
        assert [int(v, 16) for v in reg] == [0, direccion, 0, 0x1000], f"Revisad reg en {nodo}"
        assert f"biofet_{tipo}" in modulos, f"Falta el módulo del canal {alias} en el kernel ARM"


def test_vinculacion_en_la_placa_arrancada():
    for alias, tipo, direccion in CANALES:
        dispositivo = f"/sys/bus/platform/devices/{direccion:x}.{tipo}"
        enlace = placa("readlink", "/dev/biofet/" + alias).stdout.strip()
        assert enlace == dispositivo + "/raw", f"{alias} debe apuntar al atributo raw del dispositivo {direccion:x}.{tipo}"
        placa("cat", "/dev/biofet/" + alias)
        driver = placa("readlink", dispositivo + "/driver").stdout.strip().split("/")[-1]
        assert driver == f"biofet-{tipo}", f"El driver de {alias} debería ser biofet-{tipo}"


def test_registros_conversion_y_limite_dac():
    control("escenario", "1nM", "--semilla", "75")
    for d0, d1 in ((2048, 0), (0, 2048)):
        p = placa("sh", "-ec",
                  'echo "$1" > /dev/biofet/dac0; echo "$2" > /dev/biofet/dac1; '
                  'echo 1 > /dev/biofet/trigger; cat /dev/biofet/adc0 /dev/biofet/adc1',
                  "prueba", str(d0), str(d1))
        estado = control("estado")
        assert (estado["dac0"], estado["dac1"]) == (d0, d1), "Las consignas deben llegar a registros distintos"
        assert estado["adc0"] != estado["adc1"], "El banco debería distinguir la consigna central del extremo"
        assert [int(v) for v in p.stdout.split()] == [estado["adc0"], estado["adc1"]], "Comprobad el recurso propio de cada ADC"
    for canal in ("dac0", "dac1"):
        salida = placa("sh", "-c", 'echo 4096 > "/dev/biofet/$1"', "prueba", canal, correcto=False)
        assert salida.returncode != 0, f"{canal} ha aceptado el código 4096"
        estado = control("estado")
        assert (estado["dac0"], estado["dac1"]) == (0, 2048), "Una escritura rechazada ha alterado los registros"
