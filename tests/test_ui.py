from pathlib import Path
import json
import shutil
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import numpy as np

from muscledecode.report.template import GAP
from muscledecode.ui.cases import Cases
from muscledecode.ui.server import App, serve
from tests import synthetic


class ThighSegmenter:
    """The labels of the quantification test, at any scale."""

    name = "fake"

    def segment(self, volume, scale):
        labels = np.zeros(volume.data.shape, np.int16)
        labels[volume.data == synthetic.MUSCLE] = 7101                          # vastus lateralis L
        labels[volume.data == synthetic.INFILTRATED] = 7111                     # vastus intermedius L
        labels[np.isin(volume.data, (synthetic.CORTEX, synthetic.MARROW))] = 6171   # femur L
        return labels


def test_a_case_with_only_fat_suppressed_series_is_shown_but_never_graded(tmp_path):
    (tmp_path / "dmd").mkdir()
    synthetic.write_dicom(tmp_path / "dmd", description="tirm_tra")
    cases = Cases(tmp_path, ThighSegmenter())
    cases._run()
    server = serve(App(cases), 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/"

    def get(path):
        with urllib.request.urlopen(base + urllib.parse.quote(path)) as response:
            return json.loads(response.read())

    [series] = get("api/estat")["series"]
    assert series["estat"] == "fet" and series["nomes_visualitzacio"]          # segmented, not excluded
    patient = get("api/pacient/Cas 01")
    assert patient["nomes_visualitzacio"] and "taula" not in patient and "top" not in patient
    assert get("api/m/pila/Cas 01")["talls"]                                       # the images can be browsed
    with urllib.request.urlopen(base + "font/raleway.ttf") as response:              # report typeface, served locally
        assert response.headers["Content-Type"] == "font/ttf" and len(response.read()) > 100_000
    try:
        urllib.request.urlopen(base + urllib.parse.quote("api/m/informe/Cas 01"), b"{}")
        raise AssertionError("a view-only case must have no report")
    except urllib.error.HTTPError as error:
        assert error.code == 404
    server.shutdown()


def test_viewer_serves_the_synthetic_case(dicom_case, tmp_path):
    shutil.copytree(dicom_case, tmp_path / "tk2")                 # folder named after a disease
    cases = Cases(tmp_path, ThighSegmenter())
    cases._run()                                                  # synchronously, instead of start()
    server = serve(App(cases), 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"

    def call(path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        with urllib.request.urlopen(base + urllib.parse.quote(path), data) as response:
            return response.read() if path.endswith(".png") else json.loads(response.read())

    status = call("/api/estat")
    [series] = status["series"]
    assert series["pacient"] == "Cas 01" and series["estat"] == "fet"   # the folder name never leaves the server

    patient = call("/api/pacient/Cas 01")
    row = next(r for r in patient["taula"] if r["id"] == "vastus_intermedius")
    assert row["E"]["grau"] == 2 and len(patient["top"]) == 3

    fixed = call("/api/pacient/Cas 01", {"correccions": {"vastus_intermedius": {"E": 0}}})
    row = next(r for r in fixed["taula"] if r["id"] == "vastus_intermedius")
    assert fixed["recalculat"] and row["E"]["grau"] == 0 and row["E"]["grau_model"] == 2

    assert call(f"/capa/{series['key']}/3.png").startswith(b"\x89PNG")
    report = call("/api/m/informe/Cas 01", {})
    assert "Vast intermedi (grau 2)".lower() in report["resum"].lower()   # summary built from the grades
    assert report["interpretacio"] == GAP                               # no LLM: a gap for the specialist
    with urllib.request.urlopen(base + "/api/m/cientific/Cas%2001", b'{"correccions": {"vastus_intermedius": {"E": 0}}}') as r:
        page = r.read().decode()                                        # the long report, same data as the viewer
    assert page.startswith("<!DOCTYPE html>") and "<script" not in page and "@font-face" in page
    assert "Vast intermedi" in page and "0*" in page and "tk2" not in page   # the correction is marked; no folder name
    server.shutdown()


def test_the_reports_and_the_viewer_share_one_palette():
    from muscledecode.report.style import PALETTE
    viewer = (Path(__file__).parents[1] / "muscledecode" / "ui" / "visor.html").read_text(encoding="utf-8").lower()
    assert all(colour in viewer for colour in PALETTE.values())
    assert all(f'html[data-theme="{t}"]' in viewer for t in ("vh", "fosc", "dalt"))   # the screen themes


def test_a_case_uploaded_from_the_viewer_is_processed_under_its_name(dicom_case, tmp_path):
    (tmp_path / "tk2").mkdir()
    shutil.copytree(dicom_case, tmp_path / "tk2" / "t1")
    cases = Cases(tmp_path, ThighSegmenter(), names=True)
    cases._run()
    server = serve(App(cases), 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/"
    assert cases.patients["Cas 01"].label == "tk2"                  # --names: the folder name is shown

    for i, f in enumerate(sorted(p for p in dicom_case.rglob("*") if p.is_file())):
        urllib.request.urlopen(urllib.request.Request(base + f"api/pujar/u1/{i}", f.read_bytes()))
    with urllib.request.urlopen(base + "api/pujar/u1/fi", json.dumps({"nom": "Nou cas"}).encode()) as response:
        assert json.loads(response.read()) == {"pacient": "Cas 02"}
    for _ in range(600):                                           # processed in the background
        if cases.finished:
            break
        time.sleep(0.1)

    with urllib.request.urlopen(base + "api/estat") as response:
        rows = [r for r in json.loads(response.read())["series"] if r["pacient"] == "Cas 02"]
    assert rows and all(r["estat"] == "fet" and r["etiqueta"] == "Nou cas" for r in rows)
    assert not cases.patients["Cas 02"].folder.exists()            # the temporary copy is gone
    server.shutdown()


def test_patient_stack_shows_each_height_once_from_the_widest_series():
    from muscledecode.contract import Volume
    from muscledecode.ui.cases import duplicates, viewer_stack

    def series(origin_z, n, pixel):                          # 8 mm slices, 100×100 pixels
        return Volume(np.zeros((n, 100, 100), np.float32), (pixel, pixel, 8.0), (0.0, 0.0, origin_z),
                      (1.0, 0, 0, 0, 1.0, 0, 0, 0, 1.0), "T1")

    narrow, wide = series(-1.0, 10, 0.7), series(0.0, 12, 0.9)   # same heights, 1 mm apart, out of order
    stack = viewer_stack([narrow, wide], [set(range(10)), set(range(12))])
    heights = [h for _, _, h in stack]
    assert heights == sorted(heights, reverse=True) and len(stack) == 12
    assert {i for i, _, _ in stack} == {1}                   # never jumps to the narrow series
    assert duplicates([narrow, wide], stack) == {0: 1}       # the narrow one is marked as a duplicate of the wide

    # stations with the table moved: every station has the same heights, the region decides the order
    leg, pelvis, thigh = series(0.0, 12, 0.9), series(2.0, 12, 0.9), series(-3.0, 12, 0.9)
    main = ["leg", "pelvis", "thigh"]
    stack = viewer_stack([leg, pelvis, thigh], [set(range(12))] * 3, main)
    assert [i for i, _, _ in stack] == [1] * 12 + [2] * 12 + [0] * 12
    assert duplicates([leg, pelvis, thigh], stack, main) == {}


def test_the_vall_dhebron_logo_is_served_unmodified_and_nothing_else_under_logo(tmp_path):
    import hashlib
    server = serve(App(Cases(tmp_path, ThighSegmenter())), 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    with urllib.request.urlopen(base + "/logo/vh.svg") as response:
        assert response.status == 200 and response.headers["Content-Type"] == "image/svg+xml"
        assert hashlib.sha256(response.read()).hexdigest().startswith("0fdcf160e561f5e0")   # the owner's file, as is
    for path in ("/logo/other.svg", "/logo/", "/logo/vh.svg.bak"):
        try:
            urllib.request.urlopen(base + path)
            raise AssertionError(f"{path} must not be served")
        except urllib.error.HTTPError as error:
            assert error.code == 404
    server.shutdown()


def test_the_scientific_report_embeds_the_logo_and_loads_nothing_from_outside(dicom_case, tmp_path):
    import base64
    import re
    shutil.copytree(dicom_case, tmp_path / "tk2")
    cases = Cases(tmp_path, ThighSegmenter())
    cases._run()
    server = serve(App(cases), 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}/api/m/cientific/Cas%2001", b"{}") as r:
        page = r.read().decode()
    server.shutdown()
    logo = re.search(r'<img class="vhlogo" src="data:image/svg\+xml;base64,([^"]+)" alt="([^"]+)"', page)
    assert logo and logo.group(2) == "Vall d&#x27;Hebron Barcelona Hospital Campus"
    original = Path(__file__).parents[1] / "muscledecode" / "ui" / "logo" / "vh.svg"
    assert base64.b64decode(logo.group(1)) == original.read_bytes()
    assert all(link.startswith("data:") for link in re.findall(r'(?:src=|href=|url\()"?([^")\s]+)', page))
    assert '<html lang="ca">' in page
