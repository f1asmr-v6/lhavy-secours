"""Copie statique de lecture. Aucune connexion WordPress et aucun secret requis."""
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import time
from urllib.parse import urljoin, urlsplit, unquote, parse_qs
from urllib.request import build_opener, HTTPRedirectHandler, Request

# Le lancement en mode isolé (-I) écarte le répertoire du script.
sys.path.append(str(Path(__file__).resolve().parent))
from documents import Documents, HOSTS, MAX_SITE, ORIGIN as SITE, USER_AGENT, digest, media_library

OUT = Path("_site")
MONTHS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()


def date_fr(value):
    d = datetime.fromisoformat(value)
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


client = build_opener(NoRedirect())


def read(path, limit=10_000_000):
    if not path.startswith("/") or path.startswith("//") or "\\" in path:
        raise ValueError("Chemin inattendu")
    req = Request(SITE + path, headers={"User-Agent": USER_AGENT})
    with client.open(req, timeout=25) as response:
        data = response.read(limit + 1)
        if response.status != 200 or len(data) > limit:
            raise ValueError("Réponse incomplète")
        return data, response.headers


def entries(kind):
    results = []
    page = 1
    while page <= 25:
        path = (f"/wp-json/wp/v2/{kind}?status=publish&context=view&per_page=100&page={page}"
                "&_fields=id,slug,title,status,date,content,link")
        for attempt in range(3):
            try:
                body, head = read(path)
                items = json.loads(body)
                break
            except Exception:
                if attempt == 2:
                    raise
                time.sleep(3 + attempt * 5)
        if not isinstance(items, list):
            raise ValueError("Export inattendu")
        for row in items:
            if (row.get("status") != "publish" or row["content"].get("protected") is not False
                    or type(row["id"]) is not int or urlsplit(row["link"]).hostname not in HOSTS):
                continue
            row["file"] = ("page" if kind == "pages" else "article") + f'-{row["id"]}.html'
            results.append(row)
        if page >= int(head["X-WP-TotalPages"]):
            return results
        page += 1
    raise ValueError("Nombre de pages inattendu")


def key(path):
    return unquote(path).rstrip("/").lower()


class Plain(HTMLParser):
    def __init__(self):
        super().__init__()
        self.text = []
    def handle_data(self, value):
        self.text.append(value)


def title(row):
    p = Plain()
    p.feed(row["title"]["rendered"])
    p.close()
    return escape("".join(p.text).strip() or "Sans titre")


def internal(href, current, mapping, ids):
    if not href or any(ord(c) < 32 for c in href) or "\\" in href:
        return None, False
    try:
        u = urlsplit(urljoin(current, href))
        if (u.scheme not in ("https", "http") or not u.hostname or u.username
                or u.password or u.port not in (None, 80, 443)):
            return None, False
    except ValueError:
        return None, False
    if u.hostname in HOSTS:
        args = parse_qs(u.query)
        for k in ("p", "page_id"):
            if k in args:
                return ids.get(args[k][0]), False
        if key(u.path) in mapping and not args:
            dest = mapping[key(u.path)]
            if re.fullmatch(r"[\w-]{1,100}", u.fragment):
                dest += "#" + u.fragment
            return dest, False
        if any(x in u.path.lower() for x in ("/wp-admin", "/wp-json", "/wp-login", "/xmlrpc", "/wp-comments")):
            return None, False
    if u.query or re.search(r"(?:token|/private/|\.php$)", u.path, re.I):
        return None, False
    return u.geturl(), True


class Reader(HTMLParser):
    """Recompose le texte et les tableaux sans exécuter de code de la source."""
    allowed = set("p div strong em b i u br hr s sub sup blockquote pre code ul ol li h1 h2 h3 h4 h5 h6 figure figcaption table tbody thead tfoot tr th td caption a span mark small cite q dl dt dd details summary".split())
    ignore = set("script style iframe form button object embed noscript template textarea select svg audio video".split())

    def __init__(self, row, mapping, ids, images, documents):
        super().__init__()
        self.row, self.mapping, self.ids, self.images = row, mapping, ids, images
        self.documents = documents
        self.out = []
        self.skip = None
        self.stack = []

    def handle_starttag(self, tag, attrs):
        if self.skip:
            return
        a = {k: v or "" for k, v in attrs}
        if tag in self.ignore:
            if tag in ("object", "embed", "iframe"):
                ref = self.documents.link(a.get("data" if tag == "object" else "src"), self.row["link"])
                if ref:
                    self.out.append(f'<a href="{escape(ref)}">Ouvrir le PDF</a>')
            if tag != "embed":
                self.skip = tag
            return
        if tag == "img":
            alt = escape(a.get("alt", ""))
            src = a.get("src", "")
            if src in self.images:
                self.out.append(f'<img loading="lazy" src="{self.images[src]}" alt="{alt}">')
            elif alt:
                self.out.append(f"<span>{alt}</span>")
            return
        if tag not in self.allowed:
            return
        name = "h2" if tag == "h1" else tag
        props = ""
        if re.fullmatch(r"[\w-]{1,100}", a.get("id", "")):
            props += ' id="' + a["id"] + '"'
        if tag in ("td", "th"):
            for k in ("colspan", "rowspan"):
                if re.fullmatch("[1-9][0-9]?", a.get(k, "")):
                    props += f' {k}="{a[k]}"'
        if tag == "a":
            ref = self.documents.link(a.get("href"), self.row["link"])
            online = False
            if not ref:
                ref, online = internal(a.get("href"), self.row["link"], self.mapping, self.ids)
            if ref:
                props += f' href="{escape(ref)}"'
                if online:
                    props += ' class="online" rel="noreferrer nofollow" title="Lien externe nécessitant une connexion"'
            else:
                name = "span"
        self.out.append(f"<{name}{props}>")
        if tag not in ("br", "hr"):
            self.stack.append((tag, name))

    def handle_endtag(self, tag):
        if self.skip:
            if tag == self.skip:
                self.skip = None
            return
        if tag not in self.allowed or not any(k == tag for k, name in self.stack):
            return
        while self.stack:
            orig, name = self.stack.pop()
            self.out.append(f"</{name}>")
            if orig == tag:
                break

    def handle_data(self, value):
        if not self.skip:
            self.out.append(escape(value, quote=False))

    def render(self):
        self.feed(self.row["content"]["rendered"])
        self.close()
        while self.stack:
            self.out.append(f"</{self.stack.pop()[1]}>")
        return "".join(self.out)


class Pictures(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = set()
    def handle_starttag(self, tag, attrs):
        src = dict(attrs).get("src")
        if tag == "img" and src and re.fullmatch(
                r"https://(?:www\.)?lhavy\.com/wp-content/uploads/[a-zA-Z0-9_./%~-]+\.jpe?g", src, re.I):
            if ".." not in unquote(src):
                self.found.add(src)


def save_images(rows):
    pics = Pictures()
    for row in rows:
        pics.feed(row["content"]["rendered"])
    pics.close()
    images = {}
    total = 0
    for i, url in enumerate(sorted(pics.found)[:40]):
        if total > 20_000_000:
            break
        try:
            data, head = read(urlsplit(url).path, 2_500_000)
            if data.startswith(b"\xff\xd8\xff") and head.get_content_type() == "image/jpeg":
                name = f"illustration-{i}.jpg"
                (OUT / name).write_bytes(data)
                images[url] = name
                total += len(data)
        except Exception:
            print("Illustration indisponible, texte conservé.")
        time.sleep(0.25)
    print(f"Illustrations locales {len(images)}")
    return images


def layout(heading, content, stamp, original, kind="Lecture de secours"):
    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow,noarchive">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self'; style-src 'self'; base-uri 'none'; form-action 'none'">
<title>{heading} · Lhavy</title>
<link rel="stylesheet" href="lecture.css">
</head>
<body id="haut">
<a class="skip" href="#lecture">Aller au texte</a>
<header><a class="brand" href="index.html">Lhavy<span>.</span></a>
<nav aria-label="Sommaire"><a href="index.html#pages">Pages</a><a href="index.html#articles">Articles</a><a href="pdf.html">PDF</a></nav></header>
<main id="lecture">
<div class="kicker">{kind}</div>
<h1>{heading}</h1>{content}
</main>
<footer><a href="#haut">Retour en haut ↑</a><a href="{escape(original)}" rel="noreferrer">Version originale ↗</a>
<p>Copie du {stamp}. Les PDF de Lhavy sont disponibles ici. Les liens ↗ ouvrent d’autres sites.</p></footer>
</body></html>"""


def write(filename, text):
    (OUT / filename).write_text(text, encoding="utf-8")


def main():
    pages = entries("pages")
    posts = entries("posts")
    # Un export tronqué ne doit pas remplacer une copie lisible.
    if len(pages) < 10 or len(posts) < 70:
        raise RuntimeError("Export public incomplet, publication interrompue.")
    rows = pages + posts
    if len({r["id"] for r in rows}) != len(rows):
        raise RuntimeError("Identifiants en double")
    home = next(r for r in pages if r["slug"] == "bienvenue")
    blog = next(r for r in pages if r["slug"] == "blog-spirituel")
    mapping = {key(urlsplit(r["link"]).path): r["file"] for r in rows}
    ids = {str(r["id"]): r["file"] for r in rows}
    pages.sort(key=lambda r: (r != home, r != blog, r["id"]))
    posts.sort(key=lambda r: r["date"], reverse=True)
    stamp = date_fr(datetime.now(ZoneInfo("Europe/Paris")).isoformat())
    OUT.mkdir(exist_ok=True)
    if any(OUT.iterdir()):
        raise RuntimeError("La publication doit démarrer dans un dossier _site vide.")
    rows = pages + posts
    documents = Documents(rows, media_library(read))
    changed = documents.copy(client, OUT, Path(".cache-pdf"))
    write("pdf.html", layout("Les PDF", documents.catalogue(rows, title), stamp, SITE + "/"))
    images = save_images(rows)
    write("lecture.css", Path("lecture.css").read_text(encoding="utf-8"))
    tiles = "".join(f'<li><a href="{r["file"]}">{title(r)}<span>→</span></a></li>' for r in pages)
    links = "".join(f'<li><a href="{r["file"]}"><time>{date_fr(r["date"])}</time>{title(r)}</a></li>' for r in posts)
    listing = f'<ol class="posts">{links}</ol>'
    front = f"""<p class="intro">Retrouve ici les textes et les PDF publics de Lhavy.com, même si le site principal est indisponible.</p>
<p class="stamp">Copie du {stamp} · Lecture seule</p>
<a class="catalogue" href="pdf.html">Consulter les {len(documents.records)} PDF <span aria-hidden="true">→</span></a>
<h2 id="pages">Les pages <small>{len(pages)}</small></h2><ul class="pages">{tiles}</ul>
<h2 id="articles">Tous les articles <small>{len(posts)}</small></h2>{listing}"""
    write("index.html", layout("Bibliothèque de secours", front, stamp, SITE + "/"))
    for r in rows:
        body = Reader(r, mapping, ids, images, documents).render()
        kind = "Page · Lecture seule"
        if r is blog:
            body += listing
        if r in posts:
            kind = date_fr(r["date"]) + " · Lecture seule"
        if not re.sub(r"<[^>]*>", "", body).strip():
            raise RuntimeError(f'Page vide {r["id"]}')
        content = f'<article>{body}</article><p class="back"><a href="index.html">← Retour à la bibliothèque</a></p>'
        write(r["file"], layout(title(r), content, stamp, r["link"], kind))
    files = list(OUT.glob("*.html"))
    if len(files) != len(rows) + 2:
        raise RuntimeError("Nombre de pages HTML incorrect.")
    listed = set()
    for path in files:
        doc = path.read_text(encoding="utf-8")
        if re.search(r"<(?:script|form|iframe|input|object|embed)\b", doc, re.I):
            raise RuntimeError("Contenu actif interdit")
        for ref in re.findall(r'(?:href|src)="([^"]+)"', doc):
            u = urlsplit(ref)
            if u.hostname in HOSTS and unquote(u.path).lower().endswith(".pdf"):
                raise RuntimeError(f"Lien PDF dépendant du site principal dans {path.name}.")
            if path.name == "pdf.html" and u.path.startswith("pdf/"):
                listed.add(u.path)
            if not u.scheme and u.path and not (OUT / u.path).is_file():
                raise RuntimeError("Référence interne invalide")
    if listed != set(documents.names.values()):
        raise RuntimeError("Catalogue PDF incomplet.")
    for data in documents.records.values():
        if digest(OUT / data["url"]) != data["sha256"]:
            raise RuntimeError("La copie d'un PDF diffère du document contrôlé.")
    size = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file())
    if size >= MAX_SITE:
        raise RuntimeError("Capacité de GitHub Pages dépassée. Publication interrompue.")
    if size > 900_000_000:
        print("::warning::Plus de 90 % de la capacité de GitHub Pages est utilisée.")
    summary = (f"Copie complète de {len(pages)} pages, {len(posts)} articles et {len(listed)} PDF. "
               f"Taille du site : {size:,} octets.".replace(",", " "))
    print(summary)
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            print(f"cache_changed={str(changed).lower()}", file=out)
            print("inventory=" + digest(OUT / "pdf-inventaire.json"), file=out)
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
            print(summary, file=out)


if __name__ == "__main__":
    main()
