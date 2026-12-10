import os
from pathlib import Path
import subprocess
import sys

import pytest

ALUMNO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ALUMNO))


@pytest.fixture(scope="session")
def cliente(tmp_path_factory):
    if "BIOFET_CLIENTE_NATIVO" in os.environ:
        return os.environ["BIOFET_CLIENTE_NATIVO"]
    build = tmp_path_factory.mktemp("cliente")
    subprocess.run(["cmake", "-S", str(ALUMNO), "-B", str(build), "-DCMAKE_BUILD_TYPE=Debug"], check=True)
    subprocess.run(["cmake", "--build", str(build)], check=True)
    return str(build / "biofet-adquirir")


@pytest.fixture
def atributos(tmp_path):
    for nombre, valor in {"dac0": 0, "dac1": 0, "adc0": 33011, "adc1": 32917, "trigger": 0}.items():
        (tmp_path / nombre).write_text(f"{valor}\n")
    return tmp_path
