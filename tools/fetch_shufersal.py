#!/usr/bin/env python3
"""Fetch a small, explicitly selected set of public Shufersal full snapshots.

Only follow official download links from the retailer's transparency directory.
No authentication, no scraping price-comparison sites, no signed URL persistence.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, unquote
from urllib.request import Request, build_opener, HTTPRedirectHandler

from import_price_feed import ISRAEL, snapshot_time

DIRECTORY = "prices.shufersal.co.il"
BLOB = "pricesprodpublic.blob.core.windows.net"
MAX_BYTES = 8 * 1024 * 1024


class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.hrefs.extend(v for k, v in attrs if k == "href" and v)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def allowed_url(url, host):
    parts = urlsplit(url)
    return (parts.scheme == "https" and parts.netloc.lower() == host
            and not parts.fragment)


def select_links(html, branches, as_of, max_age_hours=48):
    """Return newest links for exact (subchain, branch); do not retain URLs on disk."""
    parser = Links()
    parser.feed(html)
    selected = {}
    for url in parser.hrefs:
        if not allowed_url(url, BLOB):
            continue
        path = unquote(urlsplit(url).path)
        segments = path.strip("/").split("/")
        if len(segments) != 2:
            continue
        container, filename = segments
        kind = {"pricefull": "Price", "promofull": "Promo"}.get(container)
        if not kind or not filename.lower().endswith(".gz"):
            continue
        try:
            (chain, subchain, store), stamp = snapshot_time(filename, kind)
        except ValueError:
            continue
        if chain != "7290027600007" or subchain is None:
            continue
        key = (int(subchain), int(store))
        if key not in branches or not as_of-timedelta(hours=max_age_hours) <= stamp <= as_of:
            continue
        index = (*key, kind)
        old = selected.get(index)
        if old is None or stamp > old[0]:
            selected[index] = (stamp, filename, url)
    return selected


def fetch(url, host, limit=MAX_BYTES):
    if not allowed_url(url, host):
        raise ValueError("Unexpected source host")
    request = Request(url, headers={"User-Agent": "Equator price-transparency prototype/0.1",
                                    "Accept": "*/*"})
    try:
        with build_opener(NoRedirect()).open(request, timeout=20) as response:
            data = response.read(limit + 1)
    except HTTPError as exc:
        raise ValueError(f"Source returned HTTP {exc.code}") from None
    except (URLError, TimeoutError, OSError) as exc:
        raise ValueError(f"Source unavailable ({type(exc).__name__})") from None
    if len(data) > limit:
        raise ValueError("Source response exceeds configured limit")
    return data


def download(directory_urls, branches, output, as_of, fetcher=fetch):
    selected = {}
    for page in directory_urls:
        if not allowed_url(page, DIRECTORY):
            raise ValueError("Only official HTTPS directory pages are accepted")
        html = fetcher(page, DIRECTORY).decode("utf-8-sig", errors="replace")
        for key, entry in select_links(html, branches, as_of).items():
            if key not in selected or entry[0] > selected[key][0]:
                selected[key] = entry
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    downloaded = []
    for key, (_, filename, url) in sorted(selected.items()):
        data = fetcher(url, BLOB)
        if not data.startswith(b"\x1f\x8b"):
            raise ValueError(f"{filename}: response is not GZIP")
        path = output / filename
        # New files only; never overwrite an existing manually obtained snapshot.
        if path.exists():
            if path.read_bytes() != data:
                raise ValueError(f"{filename}: existing local content differs")
        else:
            path.write_bytes(data)
        downloaded.append(filename)
    return downloaded


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--directory", action="append", required=True, help="Official listing page URL; max 3")
    p.add_argument("--branch", action="append", required=True, help="Subchain:store IDs; max 3")
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args(argv)
    try:
        if len(args.directory) > 3 or len(args.branch) > 3:
            raise ValueError("Probe limited to three listing pages and three branches")
        branches = {tuple(map(int, branch.split(":"))) for branch in args.branch}
        if any(len(b) != 2 or min(b) < 0 for b in branches):
            raise ValueError("Branch must be subchain:store")
        files = download(args.directory, branches, args.output, datetime.now(ISRAEL))
        if not files:
            raise ValueError("No selected fresh full snapshots listed")
        for name in files:
            print(name)
        print(f"Downloaded {len(files)} official full snapshots.")
    except (ValueError, OSError) as exc:
        p.exit(1, f"Download failed: {exc}\n")


if __name__ == "__main__":
    main()
