"""Synchroniser uniquement les PDF publics. Pas de compte WordPress ni de redirections."""
from collections import defaultdict
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import time
from unicodedata import normalize
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, unquote, urljoin, urlsplit
from urllib.request import Request
from http.client import HTTPException


ORIGIN = "https://lhavy.com"
HOSTS = {"lhavy.com", "www.lhavy.com"}
USER_AGENT = "Lhavy-Lecture/1.0 (+https://lhavy.com/)"
MAX_SITE = 1_000_000_000
CHUNK = 512 * 1024
MEDIA = ("/wp-json/wp/v2/media?mime_type=application%2Fpdf&per_page=100"
         "&_fields=id,source_url,media_details,post,status,mime_type&page=")


def retry(operation):
    for attempt in range(3):
        wait = 3 * (attempt + 1)
        try:
            return operation()
        except HTTPError as error:
            error.close()
            if error.code not in (408, 425, 429, 500, 502, 503, 504, 520, 522, 524) or attempt == 2:
                raise
            delay = error.headers.get("Retry-After", "")
            if delay.isdigit():
                wait = max(wait, int(delay))
            if wait > 90:
                raise
        except (URLError, TimeoutError, ConnectionError, HTTPException, ValueError):
            if attempt == 2:
                raise
        time.sleep(wait)


def media_library(read):
    """Contrôler aussi les totaux pour détecter les réponses paginées incomplètes."""
    items = {}
    total = None
    for page in range(1, 101):
        body, headers = retry(lambda: read(MEDIA + str(page)))
        rows = json.loads(body)
        count = int(headers["X-WP-Total"])
        pages = int(headers["X-WP-TotalPages"])
        if (not isinstance(rows, list) or not count or pages != (count + 99) // 100
                or total not in (None, count) or len(rows) != min(100, count - (page - 1) * 100)):
            raise ValueError("Médiathèque PDF incomplète ou modifiée pendant la copie.")
        total = count
        for row in rows:
            if (type(row.get("id")) is not int or row["id"] in items
                    or row.get("status") != "inherit" or row.get("mime_type") != "application/pdf"):
                raise ValueError("Réponse inattendue de la médiathèque PDF.")
            items[row["id"]] = row
        if page == pages:
            return list(items.values())
    raise ValueError("Trop de pages de médias.")


def local_url(href, base):
    if not href or "\\" in href or any(ord(c) < 32 for c in href):
        return None
    try:
        u = urlsplit(urljoin(base, href))
        if (u.scheme in ("https", "http") and u.hostname in HOSTS and u.username is None
                and u.password is None and u.port in (None, 80, 443)):
            return u
    except ValueError:
        pass
    return None


def pdf_path(u):
    """Ne reprendre ni identifiants, ni paramètres privés, ni chemins d'administration."""
    if u is None:
        return None
    path = unquote(u.path, errors="strict")
    if not path.lower().endswith(".pdf"):
        return None
    parts = path.split("/")
    if (len(parts) < 2 or parts[0] or any(not p or p.startswith(".") for p in parts[1:])
            or any(ord(c) < 32 or ord(c) == 127 or c in "\\%?#" for c in path)
            or re.search(r"/(?:wp-admin|wp-json|wp-includes|wp-login|private|protected|token)(?:[./_-]|$)", path, re.I)
            or re.search(r"(?:token|signature|secret|password|nonce|auth|access.key)", unquote(u.query), re.I)):
        return None
    return quote(path, safe="/-._~")


class References(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        key = {"a": "href", "object": "data", "embed": "src", "iframe": "src", "source": "src"}.get(tag)
        if key and (url := dict(attrs).get(key)):
            self.links.append(url)


def file_label(path):
    name = Path(unquote(path)).stem
    volume = re.fullmatch(r"05K_FR_(\d+)", name, re.I)
    if volume:
        return "Tome " + volume.group(1)
    return re.sub(r"[_-]+", " ", name).strip() or "Document"


def filename(path):
    stem = normalize("NFKD", Path(unquote(path)).stem).encode("ascii", "ignore").decode()
    stem = re.sub(r"[^a-zA-Z0-9_-]+", "-", stem).strip("-_")[:100] or "document"
    # Deux sous-dossiers WordPress peuvent contenir des volumes portant le même nom.
    return "pdf/" + sha256(path.encode()).hexdigest()[:16] + "/" + stem + ".pdf"


def human_size(size):
    if size < 1_000_000:
        return f"{max(1, round(size / 1000))} ko"
    return f"{size / 1_000_000:.1f} Mo".replace(".", ",")


def verify_pdf(file, expected=None):
    """Détecter erreurs HTML, troncatures et incohérences de la table des références."""
    size = file.stat().st_size
    if not 64 <= size <= MAX_SITE or (expected and size != expected):
        raise ValueError(f"Taille PDF incohérente ({size} octets au lieu de {expected}).")
    with file.open("rb") as stream:
        if not re.match(rb"%PDF-[12]\.\d", stream.read(10)):
            raise ValueError("En-tête PDF absent.")
        stream.seek(max(0, size - 8192))
        end = re.search(rb"startxref\s+(\d+)\s+%%EOF[\s\x00]*\Z", stream.read())
        if not end or not 0 < int(end[1]) < size:
            raise ValueError("Fin PDF absente ou incomplète.")
        stream.seek(int(end[1]))
        if not re.match(rb"\s*(?:xref\b|\d+\s+\d+\s+obj\b)", stream.read(80)):
            raise ValueError("Table des références PDF invalide.")
    return size


def digest(file):
    sha = sha256()
    with file.open("rb") as stream:
        while chunk := stream.read(CHUNK):
            sha.update(chunk)
    return sha.hexdigest()


def fetch_pdf(client, path, target, previous, expected, remaining):
    """Une réponse 304 ne suffit que si les octets du cache ont été vérifiés."""
    headers = {"User-Agent": USER_AGENT, "Accept": "application/pdf", "Accept-Encoding": "identity"}
    if (previous and target.is_file() and not target.is_symlink()
            and target.stat().st_size == previous.get("bytes")
            and (not expected or previous["bytes"] == expected)
            and digest(target) == previous.get("sha256")):
        verify_pdf(target, expected)
        for field, validator in (("ETag", "If-None-Match"), ("Last-Modified", "If-Modified-Since")):
            value = previous.get(field)
            if value and re.fullmatch(r"[ -~]{1,250}", value):
                headers[validator] = value

    def download():
        req = Request(ORIGIN + path, headers=headers)
        try:
            response = client.open(req, timeout=60)
        except HTTPError as error:
            if error.code == 304 and any(k.startswith("If-") for k in headers):
                error.close()
                return previous, True
            raise
        with response:
            info = response.headers
            if (response.status != 200 or info.get_content_type() not in ("application/pdf", "application/octet-stream")
                    or info.get("Content-Encoding", "identity") != "identity"):
                raise ValueError("La réponse du serveur ne contient pas un PDF.")
            length = int(info["Content-Length"]) if "Content-Length" in info else None
            if length and length > remaining:
                raise ValueError("Le site dépasserait la capacité de GitHub Pages.")
            tmp = target.with_suffix(".part")
            try:
                written = 0
                sha = sha256()
                with tmp.open("wb") as stream:
                    while chunk := response.read(CHUNK):
                        written += len(chunk)
                        if written > remaining:
                            raise ValueError("Capacité de GitHub Pages dépassée.")
                        stream.write(chunk)
                        sha.update(chunk)
                if length is not None and written != length:
                    raise ValueError("Réponse HTTP tronquée.")
                verify_pdf(tmp, expected)
                tmp.replace(target)
            finally:
                tmp.unlink(missing_ok=True)
            result = {"sha256": sha.hexdigest(), "bytes": written,
                      "ETag": info.get("ETag"), "Last-Modified": info.get("Last-Modified")}
            return result, False
    return retry(download)


class Documents:
    def __init__(self, rows, media):
        self.by_id = {}
        self.expected = {}
        self.groups = defaultdict(list)
        self.aliases = {}
        self.records = {}
        ids = {r["id"] for r in rows}
        folded = defaultdict(set)
        for item in media:
            # L'API sans authentification expose aussi des médias sans parent.
            if item.get("post") and item["post"] not in ids:
                continue
            path = pdf_path(local_url(item["source_url"], ORIGIN))
            if not path:
                raise ValueError("Adresse de média PDF non publiable.")
            self.by_id[str(item["id"])] = path
            size = (item.get("media_details") or {}).get("filesize")
            if size and (type(size) is not int or size < 0):
                raise ValueError("Taille de média inattendue.")
            self.expected[path] = size or None
            folded[unquote(path).casefold()].add(path)
        seen = set()
        for row in rows:
            scan = References()
            scan.feed(row["content"]["rendered"])
            scan.close()
            for href in scan.links:
                path = self.resolve(href, row["link"])
                if not path:
                    continue
                choices = folded[unquote(path).casefold()]
                # La médiathèque fait foi si la casse d'un lien diffère et le nom est unique.
                if path not in self.expected and len(choices) == 1:
                    self.aliases[path] = next(iter(choices))
                    path = self.aliases[path]
                self.expected.setdefault(path, None)
                if path not in seen:
                    self.groups[row["id"]].append(path)
                    seen.add(path)
        for path in sorted(set(self.expected) - seen, key=file_label):
            self.groups[None].append(path)
        if not self.expected:
            raise ValueError("Aucun PDF trouvé.")
        self.names = {path: filename(path) for path in self.expected}
        if len(set(self.names.values())) != len(self.names):
            raise ValueError("Collision entre deux noms de fichier.")
        print(f"PDF publics : {len(self.expected)} au total, dont {len(set(self.by_id.values()))} de la médiathèque "
              f"et {len(self.expected) - len(set(self.by_id.values()))} issus des liens. "
              f"Liens dont la casse a été corrigée : {len(self.aliases)}.", flush=True)

    def resolve(self, href, base):
        u = local_url(href, base)
        if u is None:
            return None
        path = pdf_path(u)
        if path:
            return self.aliases.get(path, path)
        for arg in ("attachment_id", "p"):
            values = parse_qs(u.query).get(arg)
            if values and values[0] in self.by_id:
                return self.by_id[values[0]]
        return None

    def link(self, href, base):
        path = self.resolve(href, base)
        if not path:
            return None
        ref = self.names[path]
        frag = urlsplit(href).fragment
        if re.fullmatch(r"[\w=.&,+-]{1,100}", frag):
            ref += "#" + frag
        return ref

    def copy(self, client, out, cache):
        cache.mkdir(exist_ok=True)
        state = cache / "etat.json"
        old = json.loads(state.read_text("utf-8")) if state.is_file() else {}
        new = {}
        total = reused = 0
        for i, (path, name) in enumerate(sorted(self.names.items()), 1):
            key = sha256(path.encode()).hexdigest() + ".pdf"
            src = cache / key
            try:
                data, hit = fetch_pdf(client, path, src, old.get(key), self.expected[path], MAX_SITE - total)
            except Exception as error:
                raise RuntimeError(f"Échec du PDF {i}/{len(self.names)} ({name}) : {error}") from error
            new[key] = data
            total += data["bytes"]
            reused += int(hit)
            if total >= MAX_SITE:
                raise ValueError("Budget de publication épuisé.")
            dest = out / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
            self.records[path] = {"url": name, "bytes": data["bytes"], "sha256": data["sha256"]}
            if i % 20 == 0:
                print(f"{i} PDF vérifiés sur {len(self.names)}.", flush=True)
            time.sleep(0.15)
        for f in cache.glob("*.pdf"):
            if f.name not in new:
                f.unlink()
        state.write_text(json.dumps(new, sort_keys=True), encoding="utf-8")
        manifest = out / "pdf-inventaire.json"
        manifest.write_text(json.dumps(list(self.records.values()), indent=2) + "\n", encoding="utf-8")
        self.total = total
        print(f"{len(new)} PDF validés, {total} octets. {reused} fichiers inchangés réutilisés.", flush=True)
        return old != new

    def catalogue(self, rows, title):
        blocks = [f'<p class="intro">{len(self.records)} documents · {human_size(self.total)}. '
                  'Chaque PDF s’ouvre depuis la bibliothèque de secours.</p>']
        for row in [*rows, None]:
            paths = self.groups.get(row["id"] if row else None)
            if not paths:
                continue
            label = title(row) if row else "Autres documents"
            blocks.append(f'<h2>{label} <small>{len(paths)}</small></h2><ul class="livres">')
            for path in paths:
                data = self.records[path]
                blocks.append(f'<li><a href="{data["url"]}"><span>{escape(file_label(path))}</span>'
                              f'<small>PDF · {human_size(data["bytes"])}</small></a></li>')
            blocks.append('</ul>')
        return "\n".join(blocks)
