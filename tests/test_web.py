from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from multitalent_agent.talents.base import ToolError
from multitalent_agent.talents.web import (
    _assert_public_url,
    _clean_bing_url,
    fetch_url,
    html_to_text,
    parse_bing_html,
    parse_ddg_html,
)

DDG_HTML = """
<html><body>
<div class="result results_links">
  <h2 class="result__title">
    <a rel="nofollow" class="result__a"
       href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fartikel&amp;rut=abc">Contoh Artikel</a>
  </h2>
  <a class="result__snippet" href="#">Ini cuplikan hasil pertama.</a>
</div>
<div class="result results_links">
  <h2 class="result__title">
    <a rel="nofollow" class="result__a" href="https://example.org/dua">Hasil Kedua</a>
  </h2>
  <div class="result__snippet">Cuplikan kedua.</div>
</div>
</body></html>
"""


def test_html_to_text_strips_scripts_and_keeps_title():
    html = (
        "<html><head><title>Judul Halaman</title>"
        "<script>alert('x')</script><style>.a{}</style></head>"
        "<body><h1>Halo</h1><p>Dunia <b>nyata</b>.</p></body></html>"
    )
    title, text = html_to_text(html)
    assert title == "Judul Halaman"
    assert "Halo" in text
    assert "Dunia nyata" in text
    assert "alert" not in text
    assert ".a{}" not in text


def test_parse_ddg_html_extracts_results_and_decodes_redirect():
    results = parse_ddg_html(DDG_HTML, max_results=5)
    assert len(results) == 2
    assert results[0]["title"] == "Contoh Artikel"
    assert results[0]["url"] == "https://example.com/artikel"
    assert "cuplikan hasil pertama" in results[0]["snippet"]
    assert results[1]["url"] == "https://example.org/dua"


BING_HTML = """
<ol id="b_results">
  <li class="b_algo">
    <h2><a href="https://www.bing.com/ck/a?!&amp;&amp;p=abc&amp;u=a1aHR0cHM6Ly93d3cucHl0aG9uLm9yZy8&amp;ntb=1">
      Welcome to <strong>Python</strong>.org</a></h2>
    <div class="b_caption"><p class="b_lineclamp2">Get started with Python programming.<a class="b_algoReadMore" href="#">Baca selengkapnya</a></p></div>
  </li>
  <li class="b_algo">
    <h2><a href="https://example.net/belajar">Belajar Python</a></h2>
    <div class="b_caption"><p>Tutorial bahasa Python.</p></div>
  </li>
</ol>
"""


def test_parse_bing_html_decodes_redirect_and_extracts_results():
    results = parse_bing_html(BING_HTML, max_results=5)
    assert len(results) == 2
    assert results[0]["title"] == "Welcome to Python.org"
    assert results[0]["url"] == "https://www.python.org/"
    assert "Python programming" in results[0]["snippet"]
    assert "Baca selengkapnya" not in results[0]["snippet"]
    assert results[1]["url"] == "https://example.net/belajar"


def test_clean_bing_url_leaves_normal_urls_untouched():
    assert _clean_bing_url("https://example.com/a") == "https://example.com/a"


def test_public_url_guard_blocks_loopback():
    with pytest.raises(ToolError):
        _assert_public_url("http://127.0.0.1/admin", allow_local=False)
    with pytest.raises(ToolError):
        _assert_public_url("http://localhost/admin", allow_local=False)


def test_public_url_guard_allows_public_ip():
    _assert_public_url("http://93.184.216.34/", allow_local=False)


def test_public_url_guard_allows_local_when_enabled():
    _assert_public_url("http://127.0.0.1:8080/", allow_local=True)


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = (
            "<html><head><title>Tes Lokal</title><script>bad()</script></head>"
            "<body><h1>Halo Lokal</h1><p>Konten uji.</p></body></html>"
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def test_fetch_url_against_real_local_server(make_config):
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/halaman"
        result = fetch_url(make_config(allow_local_fetch=True), url)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    assert "Judul: Tes Lokal" in result
    assert "Halo Lokal" in result
    assert "bad()" not in result


def test_fetch_url_blocks_local_by_default(make_config):
    with pytest.raises(ToolError):
        fetch_url(make_config(allow_local_fetch=False), "http://127.0.0.1:9/")
