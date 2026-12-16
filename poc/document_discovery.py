"""Discover PDF links on explicitly approved source pages for later review."""
import argparse
import json
import re
import sqlite3
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import parse_qs, urldefrag, urljoin, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

from . import news


class AllowedRedirects(HTTPRedirectHandler):
    def __init__(self, hosts):
        self.hosts = hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urlparse(newurl)
        if parsed.scheme != 'https' or parsed.hostname not in self.hosts:
            raise ValueError('redirect to an unapproved host')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def viewer_pdfs(html, base, allowed_hosts):
    candidates = re.findall(r'''(?:https?://[^\s"'`<>]+?\.pdf)''', html, re.I)
    parser = LinkParser()
    parser.feed(html)
    candidates.extend(href for href, _ in parser.links)
    found = []
    for href in candidates:
        url = urldefrag(urljoin(base, href)).url
        parsed = urlparse(url)
        if (parsed.scheme == 'https' and parsed.hostname in allowed_hosts
                and parsed.path.lower().endswith('.pdf') and url not in found):
            found.append(url)
    return found


def resolve_viewer(url, source):
    hosts = source.get('viewer_hosts', source['allowed_hosts'])
    parsed = urlparse(url)
    if parsed.scheme != 'https' or parsed.hostname not in hosts:
        raise ValueError('viewer is not on an allowed host')
    request = Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; HoonKlaiTua/1.0; educational prototype)'})
    with build_opener(AllowedRedirects(hosts)).open(request, timeout=30) as response:
        raw = response.read(3_000_001)
    if len(raw) > 3_000_000:
        raise ValueError('viewer page too large')
    links = viewer_pdfs(raw.decode('utf-8', errors='replace'), url, hosts)
    if len(links) != 1:
        raise ValueError('viewer does not identify exactly one allowed PDF')
    return links[0]


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.href = None
        self.text = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.href = dict(attrs).get('href')
            self.text = []

    def handle_data(self, data):
        if self.href is not None:
            self.text.append(data)

    def handle_endtag(self, tag):
        if tag == 'a' and self.href is not None:
            self.links.append((self.href, ' '.join(''.join(self.text).split())))
            self.href = None


def pdf_links(html, source):
    if source.get('parser') == 'cpall_news':
        return [{'url': item['url'], 'title': item['title']} for item in news.parse(html)]
    parser = LinkParser()
    parser.feed(html)
    found = {}
    for href, title in parser.links:
        redirect = parse_qs(urlparse(href).query).get('redirect')
        if redirect:
            href = redirect[0]
        url = urldefrag(urljoin(source['url'], href)).url
        parts = urlparse(url)
        path = parts.path.lower()
        if (parts.scheme == 'https' and parts.hostname in source['allowed_hosts']
                and (path.endswith('.pdf') or '/document/viewer/' in path)):
            found.setdefault(url, {'url': url, 'title': title or url.rsplit('/', 1)[-1]})
    return list(found.values())


def fetch_page(source):
    request = Request(source['url'], headers={'User-Agent': 'Mozilla/5.0 (compatible; HoonKlaiTua/1.0; educational prototype)',
                                              'Accept': 'text/html'})
    with urlopen(request, timeout=30) as response:
        final = urlparse(response.geturl())
        if final.scheme != 'https' or final.hostname not in source['allowed_hosts']:
            raise ValueError('source redirected to an unapproved host')
        raw = response.read(3_000_001)
    if len(raw) > 3_000_000:
        raise ValueError('source page too large')
    return raw.decode('utf-8', errors='replace')


def scan(db_path, source, fetch=fetch_page):
    if source.get('permission') != 'approved':
        raise ValueError('source permission is not approved')
    parsed = urlparse(source['url'])
    if parsed.scheme != 'https' or parsed.hostname not in source['allowed_hosts']:
        raise ValueError('source page must be on an approved HTTPS host')
    with sqlite3.connect(str(db_path), timeout=30) as db:
        db.executescript('''CREATE TABLE IF NOT EXISTS scan_sources (
              id TEXT PRIMARY KEY, company TEXT NOT NULL, url TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS candidates (
              source_id TEXT NOT NULL, url TEXT NOT NULL, title TEXT NOT NULL,
              first_seen TEXT NOT NULL, last_seen TEXT NOT NULL,
              PRIMARY KEY (source_id, url));
            CREATE TABLE IF NOT EXISTS scan_runs (
              id INTEGER PRIMARY KEY, source_id TEXT NOT NULL, checked_at TEXT NOT NULL,
              status TEXT NOT NULL, count INTEGER NOT NULL, error TEXT);''')
        current = db.execute('SELECT company, url FROM scan_sources WHERE id = ?', (source['id'],)).fetchone()
        if current and current != (source['company'], source['url']):
            raise ValueError('source ID already belongs to another company or URL')
        db.execute('INSERT OR IGNORE INTO scan_sources VALUES (?, ?, ?)',
                   (source['id'], source['company'], source['url']))
        checked = datetime.now(timezone.utc).isoformat(timespec='seconds')
        try:
            links = pdf_links(fetch(source), source)
            if not links:
                raise ValueError('no PDF links found; check whether source markup changed')
        except Exception as error:
            db.execute('INSERT INTO scan_runs (source_id, checked_at, status, count, error) VALUES (?, ?, ?, ?, ?)',
                       (source['id'], checked, 'error', 0, type(error).__name__))
            db.commit()
            raise
        for item in links:
            db.execute('''INSERT INTO candidates VALUES (?, ?, ?, ?, ?)
                          ON CONFLICT(source_id, url) DO UPDATE SET title=excluded.title, last_seen=excluded.last_seen''',
                       (source['id'], item['url'], item['title'], checked, checked))
        db.execute('INSERT INTO scan_runs (source_id, checked_at, status, count) VALUES (?, ?, ?, ?)',
                   (source['id'], checked, 'ok', len(links)))
    return {'source': source['id'], 'checkedAt': checked, 'count': len(links), 'candidates': links}


def main():
    parser = argparse.ArgumentParser(description='Discover document links from an approved source')
    parser.add_argument('--db', required=True)
    parser.add_argument('--registry', required=True, help='JSON file containing a list of source entries')
    args = parser.parse_args()
    with open(args.registry, encoding='utf-8') as file:
        sources = json.load(file)
    failed = False
    for source in sources:
        if source.get('permission') != 'approved':
            print(json.dumps({'source': source['id'], 'status': 'skipped_permission'}, ensure_ascii=False))
            continue
        try:
            print(json.dumps(scan(args.db, source), ensure_ascii=False))
        except (OSError, ValueError) as error:
            failed = True
            print(json.dumps({'source': source['id'], 'status': 'error', 'error': type(error).__name__}))
    if failed:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
