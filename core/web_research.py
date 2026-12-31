
"""
ULTRON Web Research
Uses DuckDuckGo's HTML search page and httpx.
Does not use DDGS, primp, or native search DLLs.
"""

from __future__ import annotations

import ipaddress
import re
import socket
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from urllib.parse import (
    urlparse,
    urldefrag,
    parse_qs,
    unquote,
)

import httpx


MAX_RESULTS = 6
MAX_PAGES = 3
MAX_PAGE_CHARS = 1500

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
)


def should_search_web(text: str) -> bool:
    patterns = (
        r"\b(search|look up|find|check)\s+(?:the\s+)?(?:web|internet|online)\b",
        r"\bon the internet\b",
        r"\bonline sources?\b",
        r"\bweb search\b",
        r"\bsearch online\b",
        r"\bsearch the web\b",
        r"\blatest\b",
        r"\bcurrent(?:ly)?\b",
        r"\btoday(?:'s)?\b",
        r"\bright now\b",
        r"\bthis week\b",
        r"\brecent news\b",
        r"\bnews today\b",
        r"\b202[6-9]\b",
    )

    value = text.lower()
    return any(re.search(pattern, value) for pattern in patterns)


class SearchParser(HTMLParser):
    """Extract DuckDuckGo HTML search results."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.results = []
        self.current = None
        self.capture = None
        self.buffer = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get("class", "")

        if tag == "a" and "result__a" in classes:
            self.current = {
                "url": attrs.get("href", ""),
                "title": "",
                "snippet": "",
            }
            self.capture = "title"
            self.buffer = []

        elif self.current and "result__snippet" in classes:
            self.capture = "snippet"
            self.buffer = []

    def handle_data(self, data):
        if self.current and self.capture:
            self.buffer.append(data)

    def handle_endtag(self, tag):
        if not self.current:
            return

        if tag == "a" and self.capture == "title":
            self.current["title"] = " ".join(self.buffer).strip()
            self.capture = None
            self.buffer = []

            if self.current["title"]:
                self.results.append(self.current)
                self.current = None

        elif self.capture == "snippet":
            self.current["snippet"] = " ".join(self.buffer).strip()
            self.capture = None
            self.buffer = []


class PageParser(HTMLParser):
    """Extract visible text from an HTML page."""

    SKIP_TAGS = {
        "script", "style", "noscript", "svg", "canvas",
        "iframe", "nav", "footer", "header", "aside",
        "form", "button"
    }

    BLOCK_TAGS = {
        "p", "div", "article", "section", "main",
        "h1", "h2", "h3", "h4", "li", "br",
        "tr", "blockquote"
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip_depth = 0
        self.parts = []
        self.title_parts = []
        self.in_title = False

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()

        if tag in self.SKIP_TAGS:
            self.skip_depth += 1

        if tag == "title":
            self.in_title = True

        if self.skip_depth == 0 and tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        tag = tag.lower()

        if tag == "title":
            self.in_title = False

        if tag in self.SKIP_TAGS and self.skip_depth:
            self.skip_depth -= 1

        if self.skip_depth == 0 and tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)

        if self.skip_depth == 0:
            cleaned = re.sub(r"\s+", " ", data).strip()
            if cleaned:
                self.parts.append(cleaned)

    def get_text(self):
        title = " ".join(self.title_parts).strip()
        text = "\n".join(self.parts)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n\s*\n+", "\n\n", text)

        return title, text.strip()


def clean_result_url(url):
    """Resolve DuckDuckGo redirect links and remove fragments."""

    if not url:
        return ""

    try:
        parsed = urlparse(url)

        if "duckduckgo.com" in (parsed.hostname or ""):
            params = parse_qs(parsed.query)
            target = params.get("uddg", [None])[0]

            if target:
                url = unquote(target)

        return urldefrag(url)[0]

    except Exception:
        return ""


def is_public_url(url):
    """Reject local, private, and non-HTTP destinations."""

    try:
        parsed = urlparse(url)

        if parsed.scheme not in ("http", "https"):
            return False

        if not parsed.hostname:
            return False

        host = parsed.hostname.lower()

        if host in {"localhost", "localhost.localdomain"}:
            return False

        if host.endswith((".local", ".internal", ".localhost")):
            return False

        try:
            addresses = [ipaddress.ip_address(host)]
        except ValueError:
            addresses = [
                ipaddress.ip_address(item[4][0])
                for item in socket.getaddrinfo(
                    host, parsed.port or 443
                )
            ]

        return bool(addresses) and all(
            address.is_global for address in addresses
        )

    except Exception:
        return False


def search_web(query):
    """Search DuckDuckGo's HTML endpoint using httpx."""

    search_url = "https://html.duckduckgo.com/html/"

    with httpx.Client(
        timeout=httpx.Timeout(15.0, connect=8.0),
        follow_redirects=True,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html",
        },
    ) as client:

        response = client.get(
            search_url,
            params={"q": query},
        )
        response.raise_for_status()

    parser = SearchParser()
    parser.feed(response.text)

    results = []
    seen = set()

    for item in parser.results:
        url = clean_result_url(item.get("url", ""))

        if not is_public_url(url):
            continue

        if url in seen:
            continue

        seen.add(url)

        results.append({
            "title": item.get("title", "Untitled source"),
            "url": url,
            "snippet": item.get("snippet", ""),
        })

        if len(results) >= MAX_RESULTS:
            break

    return results


def fetch_page(item):
    """Fetch a public HTML page for additional research context."""

    url = item.get("url", "")

    if not is_public_url(url):
        return item

    try:
        with httpx.Client(
            timeout=httpx.Timeout(10.0, connect=6.0),
            follow_redirects=False,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html",
            },
        ) as client:

            response = client.get(url)

        content_type = response.headers.get(
            "content-type", ""
        ).lower()

        if response.status_code != 200:
            return item

        if "html" not in content_type:
            return item

        if len(response.content) > 2_500_000:
            return item

        parser = PageParser()
        parser.feed(response.text)

        title, page_text = parser.get_text()

        if title:
            item["title"] = title[:240]

        if page_text:
            item["content"] = page_text[:MAX_PAGE_CHARS]

    except Exception:
        pass

    return item


def research_web(query):
    """
    Main research function used by ULTRON's main.py.

    Returns:
        {
            "query": str,
            "sources": list,
            "context": str
        }
    """

    results = search_web(query)

    pages_to_fetch = results[:MAX_PAGES]

    with ThreadPoolExecutor(max_workers=3) as executor:
        fetched = list(
            executor.map(fetch_page, pages_to_fetch)
        )

    context_parts = []

    for index, source in enumerate(fetched, start=1):
        domain = urlparse(source["url"]).netloc

        body = (
            source.get("content")
            or source.get("snippet")
            or ""
        )

        context_parts.append(
            f"[{index}] {source['title']}\n"
            f"URL: {source['url']}\n"
            f"Domain: {domain}\n"
            f"Information:\n{body[:MAX_PAGE_CHARS]}"
        )

    return {
        "query": query,
        "sources": [
            {
                "title": item["title"],
                "url": item["url"],
                "domain": urlparse(item["url"]).netloc,
                "snippet": item.get("snippet", "")[:500],
            }
            for item in fetched
        ],
        "context": "\n\n".join(context_parts),
    }
