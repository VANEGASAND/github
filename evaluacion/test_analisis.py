"""Vectores de referencia de la diferencia entre canales, con resultados independientes."""
import importlib.util
from pathlib import Path

import numpy as np
import pytest


NIVELES = (0, 0.07, 0.16, 0.24, 0.33, 0.43, 0.52, 0.65, 0.74, 0.85, 0.93, 1)
CASOS = [
    pytest.param((-0.47,) * 12, (-0.47, 0.0, 0.0), id="blanco-con-offset"),
    pytest.param((-0.47, -0.46173468, -0.27339570, 0.33150497, 1.53347948,
                  2.84088407, 3.15127540, 1.83046908, 0.56069037, -0.31494709,
                  -0.46173468, -0.47), (-0.47, 3.65, 0.0), id="deriva-comun"),
    pytest.param((0.3, 1.1, 0.7, 0.9, 1.7, 2.1, 2.8, 1.65, 0.85, 0.4, 0.75, 0.55),
                 (0.55659678, 1.93436372, 0.24039861), id="ruido-y-cuantizacion"),
]


@pytest.mark.parametrize("diferencia,referencia", CASOS)
def test_coeficientes_y_residuo(diferencia, referencia):
    fuente = Path("proyecto_sea/analizar.py")
    assert fuente.is_file(), "Ejecutad pytest desde ~/practica_6"
    spec = importlib.util.spec_from_file_location("analisis_de_la_pareja", fuente)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    obtenido = modulo.ajustar(np.array(NIVELES), np.array(diferencia))
    np.testing.assert_allclose(obtenido, referencia, rtol=1e-6, atol=1e-7,
                               err_msg="Revisad el orden y las unidades del offset, la amplitud y el RMS")
