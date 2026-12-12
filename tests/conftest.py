import pytest

from tests import synthetic


@pytest.fixture(scope="session")
def dicom_case(tmp_path_factory):
    """DICOM folder of the synthetic case, shared by the tests of every block."""
    return synthetic.write_dicom(tmp_path_factory.mktemp("case"))
