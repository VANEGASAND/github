"""Autoprueba del entorno. Requiere biofet-lab iniciar, sin compilar la práctica."""
from .soporte import control, placa


def test_arranque_y_lecturas_del_banco():
    arquitectura = placa("uname", "-m").stdout.strip()
    print(f"Placa: {arquitectura}")
    assert arquitectura == "aarch64", "La placa debe arrancar en ARM64"
    control("escenario", "1nM", "--semilla", "42")
    print("Escenario: 1 nM, semilla 42")
    for codigo, esperado in ((2048, (1, 33136, 32934)), (0, (2, 32769, 32770))):
        lectura = control("manual", str(codigo), str(codigo))
        observado = tuple(lectura[campo] for campo in ("n", "adc0", "adc1"))
        numero, adc0, adc1 = observado
        print(f"Disparo {numero}, DAC ({codigo}, {codigo}): ADC ({adc0}, {adc1})")
        assert observado == esperado
