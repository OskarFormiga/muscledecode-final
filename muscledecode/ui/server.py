"""§6 Local viewer: a small HTTP server on 127.0.0.1 that serves visor.html and the pipeline outputs.

Usage:  python -m muscledecode.ui <cases folder> --musclemap <MuscleMap clone> [--papers <PDF folder>] [--llm] [--port 8765]

Nothing is written to disk and nothing is reachable from another computer.
"""

import argparse
import json
import re
import urllib.parse
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from muscledecode.comparator.sheets import load_sheets
from muscledecode.report.template import GAP
from muscledecode.ui import views
from muscledecode.ui.cases import Cases

VISOR = Path(__file__).with_name("visor.html")
MAX_BODY = 64 * 1024
LOOPBACK = ("127.0.0.1", "localhost")


class App:
    """What the handler needs: the cases, the sheets and, optionally, the LLM (the library comes from Cases)."""

    def __init__(self, cases, llm=None):
        self.cases, self.llm, self.sheets = cases, llm, load_sheets()
        self.reports = {}                     # (patient, corrections) → report: the LLM is slow, ask it once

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
            (r"/api/m/llm", self._chat),
        ])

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

    def _report(self, pid):
        p, corrections = self.app.patient(pid), self._body().get("correccions") or {}
        if p is None:
            return None
        key = (pid, json.dumps(corrections, sort_keys=True))
        if key in self.app.reports:
            return self.app.reports[key]
        report = views.report_view(p, corrections, self.app.sheets, self.app.cases.library, self.app.llm)
        if self.app.llm is None or (report["resum"], report["interpretacio"]) != (GAP, GAP):
            self.app.reports[key] = report        # a report whose LLM call failed is not kept: the next request retries
        return report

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
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)

    library = partial(build_library, args.papers, load_sheets()) if args.papers else None
    cases = Cases(args.cases, MuscleMapSegmenter(args.musclemap), library)
    server = serve(App(cases, OllamaClient() if args.llm else None), args.port)
    cases.start()
    print(f"MuscleDecode: http://127.0.0.1:{server.server_port}/  ({len(cases.patients)} cases, Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
