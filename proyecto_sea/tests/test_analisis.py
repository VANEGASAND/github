import numpy as np
import pytest

from analizar import ajustar


def test_blanco_con_offset_constante():
    x = np.linspace(0, 1, 41)
    b, a, rms = ajustar(x, np.full_like(x, 0.1))
    assert b == pytest.approx(0.1)
    assert a == pytest.approx(0)
    assert rms == pytest.approx(0)
