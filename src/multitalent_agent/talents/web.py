from __future__ import annotations

import base64
import ipaddress
import json
import re
import socket
from html.parser import HTMLParser
from typing import Any, Dict, List
from urllib.parse import parse_qs, urlparse

import httpx

from ..config import Config
from .base import Tool, ToolError, ToolRegistry

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0 Safari/537.36 MTA/1.0"
)
MAX_FETCH_BYTES = 1_500_000
MAX_FETCH_CHARS = 12_000
SKIP_TAGS = {"script", "style", "noscript", "svg", "template", "iframe"}


def _assert_public_url(url: str, allow_local: bool) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise ToolError("Hanya URL http/https yang diizinkan.")
    host = parsed.hostname
    if not host:
        raise ToolError(f"URL tidak valid: {url}")
    if allow_local:
        return
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise ToolError(f"Host '{host}' tidak dapat di-resolve: {exc}")
    for info in infos:
        address = info[4][0].split("%")[0]
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            continue
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            raise ToolError(
                f"Akses ke alamat lokal/privat ({host} -> {ip}) diblokir demi keamanan. "
                "Set MTA_ALLOW_LOCAL_FETCH=1 bila memang perlu mengakses server lokal."
            )


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: List[str] = []
        self.title_parts: List[str] = []
        self._skip_depth = 0
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag in SKIP_TAGS:
            self._skip_depth += 1
        if tag == "title":
            self._in_title = True
        if tag in {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "pre", "blockquote"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)
        elif self._skip_depth == 0:
            self.parts.append(data)


def _collapse(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t\f\v]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def html_to_text(html: str) -> tuple:
    parser = _TextExtractor()
    parser.feed(html)
    parser.close()
    title = _collapse(" ".join(parser.title_parts))
    return title, _collapse("".join(parser.parts))


def fetch_url(config: Config, url: str, max_chars: int = MAX_FETCH_CHARS) -> str:
    url = (url or "").strip()
    if not url:
        raise ToolError("URL kosong.")
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    _assert_public_url(url, config.allow_local_fetch)
    max_chars = max(1000, min(int(max_chars or MAX_FETCH_CHARS), 40_000))
    headers = {"User-Agent": USER_AGENT, "Accept": "text/html,application/json,text/plain,*/*"}
    try:
        with httpx.stream("GET", url, headers=headers, follow_redirects=True, timeout=25.0) as response:
            _assert_public_url(str(response.url), config.allow_local_fetch)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "").lower()
            chunks: List[bytes] = []
            total = 0
            for chunk in response.iter_bytes():
                total += len(chunk)
                if total > MAX_FETCH_BYTES:
                    break
                chunks.append(chunk)
            raw = b"".join(chunks)
            encoding = response.encoding or "utf-8"
            text = raw.decode(encoding, errors="replace")
            final_url = str(response.url)
    except httpx.HTTPStatusError as exc:
        raise ToolError(f"HTTP {exc.response.status_code} saat mengambil {url}")
    except httpx.HTTPError as exc:
        raise ToolError(f"Gagal mengambil {url}: {exc}")

    title = ""
    if "json" in content_type:
        try:
            body = json.dumps(json.loads(text), indent=2, ensure_ascii=False)
        except json.JSONDecodeError:
            body = text
    elif "html" in content_type or text.lstrip().startswith("<"):
        title, body = html_to_text(text)
    else:
        body = text

    body = body[:max_chars]
    header = [f"URL: {final_url}"]
    if title:
        header.append(f"Judul: {title}")
    header.append(f"Tipe: {content_type or 'tidak diketahui'}")
    return "\n".join(header) + "\n---\n" + body


class _DuckParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.results: List[Dict[str, str]] = []
        self._current: Dict[str, str] = None  # type: ignore[assignment]
        self._in_title = False
        self._in_snippet = False

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        attributes = dict(attrs)
        classes = attributes.get("class", "") or ""
        if tag == "a" and "result__a" in classes:
            self._finish()
            self._current = {"title": "", "url": attributes.get("href", ""), "snippet": ""}
            self._in_title = True
        elif self._current and ("result__snippet" in classes):
            self._in_snippet = True

    def handle_endtag(self, tag: str) -> None:
        if tag in ("a", "div", "td"):
            if self._in_title and tag == "a":
                self._in_title = False
            if self._in_snippet:
                self._in_snippet = False

    def handle_data(self, data: str) -> None:
        if not self._current:
            return
        if self._in_title:
            self._current["title"] += data
        elif self._in_snippet:
            self._current["snippet"] += data

    def _finish(self) -> None:
        if self._current and self._current["title"].strip():
            self.results.append(self._current)
        self._current = None

    def close(self) -> None:
        super().close()
        self._finish()


def _clean_ddg_url(href: str) -> str:
    if not href:
        return ""
    if href.startswith("//"):
        href = "https:" + href
    parsed = urlparse(href)
    if parsed.netloc.endswith("duckduckgo.com") and parsed.path.startswith("/l/"):
        query = parse_qs(parsed.query)
        if query.get("uddg"):
            return query["uddg"][0]
    return href


def parse_ddg_html(html: str, max_results: int) -> List[Dict[str, str]]:
    parser = _DuckParser()
    parser.feed(html)
    parser.close()
    results = []
    for item in parser.results[:max_results]:
        results.append(
            {
                "title": _collapse(item["title"]),
                "url": _clean_ddg_url(item["url"]),
                "snippet": _collapse(item["snippet"])[:400],
            }
        )
    return results


class _BingParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.results: List[Dict[str, str]] = []
        self._current: Dict[str, str] = None  # type: ignore[assignment]
        self._in_algo = False
        self._in_title = False
        self._in_snippet = False
        self._in_readmore = False

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        attributes = dict(attrs)
        classes = attributes.get("class", "") or ""
        if tag == "li" and "b_algo" in classes:
            self._finish()
            self._current = {"title": "", "url": "", "snippet": ""}
            self._in_algo = True
        elif self._current and self._in_algo:
            if tag == "h2":
                self._in_title = True
            elif tag == "a" and self._in_title and not self._current["url"]:
                self._current["url"] = attributes.get("href", "")
            elif tag == "a" and "b_algoReadMore" in classes:
                self._in_readmore = True
            elif tag == "p":
                self._in_snippet = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "h2":
            self._in_title = False
        elif tag == "p":
            self._in_snippet = False
        elif tag == "a":
            self._in_readmore = False

    def handle_data(self, data: str) -> None:
        if not self._current or self._in_readmore:
            return
        if self._in_title:
            self._current["title"] += data
        elif self._in_snippet:
            self._current["snippet"] += data

    def _finish(self) -> None:
        if self._current and self._current["title"].strip() and self._current["url"]:
            self.results.append(self._current)
        self._current = None
        self._in_algo = False

    def close(self) -> None:
        super().close()
        self._finish()


def _clean_bing_url(href: str) -> str:
    if not href:
        return ""
    if href.startswith("//"):
        href = "https:" + href
    parsed = urlparse(href)
    if parsed.netloc.endswith("bing.com") and parsed.path.startswith("/ck/a"):
        query = parse_qs(parsed.query)
        encoded = (query.get("u") or [""])[0]
        if encoded.startswith("a1"):
            payload = encoded[2:]
            payload += "=" * (-len(payload) % 4)
            try:
                return base64.urlsafe_b64decode(payload).decode("utf-8", errors="replace")
            except Exception:
                return href
    return href


def parse_bing_html(html: str, max_results: int) -> List[Dict[str, str]]:
    parser = _BingParser()
    parser.feed(html)
    parser.close()
    results = []
    for item in parser.results[:max_results]:
        results.append(
            {
                "title": _collapse(item["title"]),
                "url": _clean_bing_url(item["url"]),
                "snippet": _collapse(item["snippet"])[:400],
            }
        )
    return results


def _format_results(query: str, source: str, results: List[Dict[str, str]]) -> str:
    if not results:
        return f"Tidak ada hasil untuk '{query}' dari {source}. Coba kata kunci lain."
    lines = [f"Hasil pencarian '{query}' ({source}, {len(results)} hasil):"]
    for index, item in enumerate(results, 1):
        lines.append(f"{index}. {item['title']}\n   {item['url']}")
        if item.get("snippet"):
            lines.append(f"   {item['snippet']}")
    return "\n".join(lines)


def _tavily_search(api_key: str, query: str, max_results: int) -> List[Dict[str, str]]:
    response = httpx.post(
        "https://api.tavily.com/search",
        json={
            "api_key": api_key,
            "query": query,
            "max_results": max_results,
            "search_depth": "basic",
            "include_answer": False,
        },
        timeout=30.0,
        headers={"User-Agent": USER_AGENT},
    )
    response.raise_for_status()
    data = response.json()
    results = []
    for item in data.get("results", []):
        results.append(
            {
                "title": str(item.get("title", "")),
                "url": str(item.get("url", "")),
                "snippet": str(item.get("content", ""))[:400],
            }
        )
    return results


def _ddg_search(query: str, max_results: int) -> List[Dict[str, str]]:
    response = httpx.get(
        "https://html.duckduckgo.com/html/",
        params={"q": query},
        headers={"User-Agent": USER_AGENT, "Accept-Language": "id,en;q=0.8"},
        follow_redirects=True,
        timeout=25.0,
    )
    response.raise_for_status()
    if "anomaly" in response.text.lower() and "result__a" not in response.text:
        raise ToolError("DuckDuckGo meminta verifikasi (rate limit). Coba lagi nanti atau set TAVILY_API_KEY.")
    return parse_ddg_html(response.text, max_results)


def _bing_search(query: str, max_results: int) -> List[Dict[str, str]]:
    response = httpx.get(
        "https://www.bing.com/search",
        params={"q": query},
        headers={"User-Agent": USER_AGENT, "Accept-Language": "id,en;q=0.8"},
        follow_redirects=True,
        timeout=25.0,
    )
    response.raise_for_status()
    return parse_bing_html(response.text, max_results)


def web_search(config: Config, query: str, max_results: int = 5) -> str:
    query = (query or "").strip()
    if not query:
        raise ToolError("Query pencarian kosong.")
    max_results = max(1, min(int(max_results or 5), 10))
    errors: List[str] = []

    if config.tavily_api_key:
        try:
            results = _tavily_search(config.tavily_api_key, query, max_results)
            if results:
                return _format_results(query, "Tavily", results)
        except Exception as exc:
            errors.append(f"Tavily: {exc}")

    for name, search in (("DuckDuckGo", _ddg_search), ("Bing", _bing_search)):
        try:
            results = search(query, max_results)
            if results:
                return _format_results(query, name, results)
            errors.append(f"{name}: tidak ada hasil")
        except Exception as exc:
            errors.append(f"{name}: {exc}")

    raise ToolError(
        "Pencarian web gagal (" + " | ".join(errors) + "). "
        "Coba lagi nanti atau set TAVILY_API_KEY untuk pencarian yang lebih andal."
    )


def register(registry: ToolRegistry, config: Config) -> None:
    registry.register(
        Tool(
            name="web_search",
            description="Cari informasi terbaru di internet. Kembalikan judul, URL, dan cuplikan.",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Kata kunci pencarian."},
                    "max_results": {"type": "integer", "description": "Jumlah hasil (1-10).", "default": 5},
                },
                "required": ["query"],
            },
            func=lambda query, max_results=5: web_search(config, query, max_results),
            tags=["web"],
        )
    )
    registry.register(
        Tool(
            name="fetch_url",
            description="Ambil isi halaman web atau API (HTML/JSON/teks) sebagai teks bersih.",
            parameters={
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "URL http/https yang akan diambil."},
                    "max_chars": {"type": "integer", "description": "Batas karakter hasil (1000-40000).", "default": MAX_FETCH_CHARS},
                },
                "required": ["url"],
            },
            func=lambda url, max_chars=MAX_FETCH_CHARS: fetch_url(config, url, max_chars),
            tags=["web"],
        )
    )
