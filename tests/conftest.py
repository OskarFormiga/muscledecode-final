import pytest

from tests import sintetico


@pytest.fixture(scope="session")
def caso_dicom(tmp_path_factory):
    """Carpeta DICOM del caso sintético, compartida por los tests de todos los bloques."""
    return sintetico.escribir_dicom(tmp_path_factory.mktemp("caso"))
