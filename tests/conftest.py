"""Shared setup for the gmag tests. Nothing here or in the tests uses the internet.

Importing gmag reads ~/.gmag/gmagrc, so a temporary home directory holding one is set up
before gmag is imported. The data websites are replaced by a small HTTP server on localhost
(the ``web`` fixture): the loaders' own download code runs against it unchanged.
"""
import os
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

_HOME = tempfile.TemporaryDirectory(prefix='gmag_tests_')
_home = Path(_HOME.name)
os.environ['HOME'] = os.environ['USERPROFILE'] = str(_home)
# never send the localhost requests through a proxy
os.environ['NO_PROXY'] = os.environ['no_proxy'] = '127.0.0.1'
(_home / '.gmag').mkdir()
(_home / '.gmag' / 'gmagrc').write_text(
    '[DEFAULT]\n'
    f'data_dir = {(_home / "data").as_posix()}\n'
    # port 9 is closed: a test that forgets the web fixture fails instead of going online
    'ca_http = http://127.0.0.1:9/\n'
    'im_http = http://127.0.0.1:9/image?\n'
    'th_http = http://127.0.0.1:9/\n')

from gmag.arrays import canopus, carisma, image, themis  # noqa: E402


class Web:
    """Files served on localhost, and the requests received.

    files : dict of request path (with the query string) -> bytes; anything else is a 404
    headers : dict of request path -> extra response headers
    requests : list of the request paths received, in order
    """

    def __init__(self, url):
        self.url = url
        self.files = {}
        self.headers = {}
        self.requests = []


@pytest.fixture
def web(monkeypatch, tmp_path):
    """Local stand-in for the data websites; the loaders save into tmp_path."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            site.requests.append(self.path)
            body = site.files.get(self.path)
            self.send_response(404 if body is None else 200)
            body = body or b''
            headers = {'Content-Length': str(len(body)), **site.headers.get(self.path, {})}
            for name, value in headers.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(('127.0.0.1', 0), Handler)
    site = Web(f'http://127.0.0.1:{server.server_port}/')
    thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': 0.01})
    thread.start()

    monkeypatch.setattr(carisma, 'http_dir', site.url)
    monkeypatch.setattr(themis, 'http_dir', site.url)
    monkeypatch.setattr(image, 'http_dir', site.url + 'image?')
    for mod in (canopus, carisma, image, themis):
        name = mod.__name__.rsplit('.', 1)[-1].upper()
        monkeypatch.setattr(mod, 'local_dir', str(tmp_path / name))

    yield site

    server.shutdown()
    thread.join()
    server.server_close()
