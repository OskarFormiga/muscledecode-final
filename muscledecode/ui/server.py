"""§6 Local viewer: a small HTTP server on 127.0.0.1 that serves visor.html and the pipeline outputs.

Usage:  python -m muscledecode.ui <cases folder> --musclemap <MuscleMap clone> [--papers <PDF folder>] [--llm]
        [--names] [--port 8765]

Nothing is reachable from another computer. An uploaded case is written to a temporary folder only
while it is read, then deleted.
"""

import argparse
import json
import re
import tempfile
import urllib.parse
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from muscledecode import comparator
from muscledecode.comparator.sheets import load_sheets
from muscledecode.report.template import GAP
from muscledecode.ui import views
from muscledecode.ui.cases import Cases

VISOR = Path(__file__).with_name("visor.html")
FONT = Path(__file__).with_name("fonts") / "Raleway-wght.ttf"   # report typeface (SIL OFL 1.1, fonts/OFL.txt)
LOGO = Path(__file__).with_name("logo") / "vh.svg"             # Vall d'Hebron logo (trademark of its owner)
MAX_BODY = 64 * 1024
MAX_FILE = 64 * 1024 * 1024                   # one DICOM file of an uploaded case
MAX_FILES = 5000
LOOPBACK = ("127.0.0.1", "localhost")


class App:
    """What the handler needs: the cases, the sheets and, optionally, the LLM (the library comes from Cases)."""

    def __init__(self, cases, llm=None):
        self.cases, self.llm, self.sheets = cases, llm, load_sheets()
        self.reports = {}                     # (patient, corrections) → report: the LLM is slow, ask it once
        self.uploads = {}                     # upload id → {index: bytes}, until the viewer says it is complete

    def patient(self, pid, graded=True):
        """A processed case; with graded=False also a view-only one (image and segmentation only)."""
        p = self.cases.patients.get(pid)
        if p is None:
            return None
        return p if p.results is not None or (not graded and p.view_only and p.stack) else None


class Handler(BaseHTTPRequestHandler):
    def __init__(self, *args, app, **kwargs):
        self.app = app
        super().__init__(*args, **kwargs)

    def log_message(self, *args):             # no request log: URLs carry case ids
        pass

    def _send(self, status, body, kind="application/json; charset=utf-8"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _route(self, routes):
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        if host not in LOOPBACK:                                  # DNS rebinding: only this computer's own names
            return self._send(403, {"error": "forbidden"})
        path = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
        for pattern, action in routes:
            match = re.fullmatch(pattern, path)
            if match:
                try:
                    result = action(*match.groups())
                except (ValueError, KeyError, TypeError) as error:
                    return self._send(400, {"error": str(error)})
                except OSError:
                    return self._send(503, {"error": "local LLM not reachable"})
                if result is None:
                    return self._send(404, {"error": "not found"})
                return self._send(200, *result) if isinstance(result, tuple) else self._send(200, result)
        self._send(404, {"error": "not found"})

    def do_GET(self):
        app = self.app
        self._route([
            (r"/", lambda: (VISOR.read_bytes(), "text/html; charset=utf-8")),
            (r"/font/raleway\.ttf", lambda: (FONT.read_bytes(), "font/ttf")),
            (r"/logo/vh\.svg", lambda: (LOGO.read_bytes(), "image/svg+xml")),
            (r"/api/estat", lambda: views.status(app.cases)),
            (r"/api/m/fitxes/?", lambda: app.sheets),
            (r"/api/serie/(\w+)", self._series),
            (r"/api/pacient/([\w ]+)", lambda pid: (p := app.patient(pid, graded=False)) and views.patient_view(p, app.sheets)),
            (r"/api/m/pila/([\w ]+)", lambda pid: (p := app.patient(pid, graded=False)) and views.stack(p)),
            (r"/img/(\w+)/(\d+)\.png", lambda k, z: self._image(views.slice_png, k, z)),
            (r"/capa/(\w+)/(\d+)\.png", lambda k, z: self._image(views.layer_png, k, z)),
        ])

    def do_POST(self):
        app = self.app
        self._route([
            (r"/api/pacient/([\w ]+)", lambda pid: (p := app.patient(pid))
             and views.patient_view(p, app.sheets, self._body().get("correccions"))),
            (r"/api/m/informe/([\w ]+)", self._report),
            (r"/api/m/cientific/([\w ]+)", self._scientific),
            (r"/api/m/llm", self._chat),
            (r"/api/pujar/(\w{1,40})/(\d{1,5})", self._upload_file),
            (r"/api/pujar/(\w{1,40})/fi", self._upload_end),
        ])

    def _upload_file(self, uid, index):
        size = int(self.headers.get("Content-Length") or 0)
        files = self.app.uploads.setdefault(uid, {})
        if size > MAX_FILE or len(files) >= MAX_FILES:
            raise ValueError("file too large or too many files")
        files[int(index)] = self.rfile.read(size)
        return {"ok": True}

    def _upload_end(self, uid):
        name = str(self._body().get("nom", ""))[:60]
        files = self.app.uploads.pop(uid, None)
        if not files:
            return None
        folder = Path(tempfile.mkdtemp(prefix="muscledecode-"))
        for index, data in files.items():
            (folder / f"{index:05d}.dcm").write_bytes(data)
        return {"pacient": self.app.cases.add(folder, name)}

    def _body(self):
        size = int(self.headers.get("Content-Length") or 0)
        if size > MAX_BODY:
            raise ValueError("request too large")
        return json.loads(self.rfile.read(size) or b"{}")

    def _series(self, key):
        s = self.app.cases.series(key)
        return views.series(s, self.app.cases.patients[s.patient], self.app.sheets) if s and s.status == "fet" else None

    def _image(self, draw, key, z):
        s, z = self.app.cases.series(key), int(z)
        if not s or s.status != "fet" or z >= len(s.volume.data):
            return None
        return draw(s, z), "image/png"

    def _report(self, pid, corrections=None):
        p = self.app.patient(pid)
        corrections = self._body().get("correccions") or {} if corrections is None else corrections
        if p is None:
            return None
        key = (pid, json.dumps(corrections, sort_keys=True))
        if key in self.app.reports:
            return self.app.reports[key]
        report = views.report_view(p, corrections, self.app.sheets, self.app.cases.library, self.app.llm)
        if self.app.llm is None or (report["resum"], report["interpretacio"]) != (GAP, GAP):
            self.app.reports[key] = report        # a report whose LLM call failed is not kept: the next request retries
        return report

    def _scientific(self, pid):
        """The long report: the same data as the printable one (and the same cached LLM text), as an HTML page."""
        corrections = self._body().get("correccions") or {}
        report = self._report(pid, corrections)
        return report and (views.scientific_view(self.app.patient(pid), corrections, self.app.sheets, report),
                           "text/html; charset=utf-8")

    def _chat(self):
        if self.app.llm is None:              # the viewer then answers by searching the sheets' quotes
            return None
        body = self._body()
        context, question = body.get("context") or {}, str(body.get("pregunta", ""))[:500]
        p = self.app.patient(str(context.get("pacient", "")))
        if p is None or not question.strip():
            return None
        return views.chat_view(p, context.get("correccions"), question, self.app.sheets, self.app.cases.library,
                               self.app.llm)


class Server(ThreadingHTTPServer):
    allow_reuse_address = False               # on Windows reuse would let two servers share one port


def serve(app, port):
    """Start the HTTP server on 127.0.0.1 (port 0 = any free port). Returns the server; call serve_forever()."""
    return Server(("127.0.0.1", port), partial(Handler, app=app))


def main(argv=None):
    from muscledecode.report.library import build_library
    from muscledecode.report.writer import DEFAULT_MODEL, OllamaClient
    from muscledecode.segmentation.musclemap import MuscleMapSegmenter

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("cases", type=Path, help="one subfolder per case")
    parser.add_argument("--musclemap", required=True, type=Path)
    parser.add_argument("--papers", type=Path, help="folder with the papers (one subfolder per disease)")
    parser.add_argument("--llm", action="store_true", help=f"report paragraphs and chat with Ollama ({DEFAULT_MODEL})")
    parser.add_argument("--names", action="store_true",
                        help="show each case's folder name (often the disease) instead of Cas 01, Cas 02…")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--ranking", choices=("compat", "chance"), default="compat",
                        help="ranking strategy: compat (default) or chance (excess over shuffled grades)")
    args = parser.parse_args(argv)
    comparator.use(args.ranking)

    library = partial(build_library, args.papers, load_sheets()) if args.papers else None
    cases = Cases(args.cases, MuscleMapSegmenter(args.musclemap), library, names=args.names)
    server = serve(App(cases, OllamaClient() if args.llm else None), args.port)
    cases.start()
    print(f"MuscleDecode: http://127.0.0.1:{server.server_port}/  ({len(cases.patients)} cases, Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
