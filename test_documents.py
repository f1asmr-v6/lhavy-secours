"""Tests hors réseau de la publication des PDF."""
from email.message import Message
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.append(str(Path(__file__).resolve().parent))
import documents as d
import lecture


def pdf(title=b"Copie"):
    data = b"%PDF-1.6\n1 0 obj\n<< /Title (" + title + b") >>\nendobj\n"
    return data + b"xref\n0 1\n0000000000 65535 f\ntrailer\n<< /Size 1 >>\nstartxref\n%d\n%%%%EOF\n" % len(data)


class Response(BytesIO):
    def __init__(self, data, mime="application/pdf", etag='"v1"'):
        super().__init__(data)
        self.status = 200
        self.headers = Message()
        self.headers["Content-Type"] = mime
        self.headers["Content-Length"] = str(len(data))
        self.headers["ETag"] = etag


class Server:
    def __init__(self):
        self.calls = []
        self.version = b"Copie"

    def open(self, request, timeout):
        self.calls.append(request)
        tag = '"' + self.version.decode() + '"'
        if request.get_header("If-none-match") == tag:
            raise HTTPError(request.full_url, 304, "inchangé", Message(), None)
        return Response(pdf(self.version), etag=tag)


def media(i, name="ouvrage.pdf", parent=None):
    return {"id": i, "source_url": d.ORIGIN + "/" + name, "post": parent,
            "mime_type": "application/pdf", "status": "inherit"}


def row(html):
    return {"id": 8, "link": d.ORIGIN + "/chapitre/", "content": {"rendered": html},
            "title": {"rendered": "Lecture"}}


class Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.cache = self.folder / "cache"
        self.server = Server()
        pause = patch("documents.time.sleep")
        pause.start()
        self.addCleanup(pause.stop)

    def test_inventory(self):
        pages = [row('<a href="/livres/Tome_04.PDF#page=8">Tome</a>'
                     '<a href="//www.lhavy.com/non-repertorie.pdf?ver=1">PDF</a>'
                     '<a href="https://exemple.org/tiers.pdf">Lien</a>'
                     '<a href="?attachment_id=2">Média</a>'
                     '<object data="/nouveau/titre%20avec%20espaces.pdf"></object>')]
        docs = d.Documents(pages, [media(1,"livres/tome_04.pdf"), media(2), media(3,"autre/ouvrage.pdf"),
                                   media(4,"non-public.pdf", 99)])
        self.assertEqual(len(docs.names), 5)
        self.assertIn("/non-repertorie.pdf", docs.names)
        self.assertEqual(len(set(docs.names.values())), 5)
        self.assertNotIn("/non-public.pdf", docs.names)
        html = lecture.Reader(pages[0], {}, {}, {}, docs).render()
        self.assertIn('tome_04.pdf#page=8', html)
        self.assertIn('titre-avec-espaces.pdf', html)
        self.assertNotIn('lhavy.com', html)
        self.assertIn('https://exemple.org/tiers.pdf', html)
        docs.copy(self.server, self.folder, self.cache)
        self.assertEqual(docs.catalogue(pages, lecture.title).count('href="pdf/'), 5)
        self.assertEqual(len(list((self.folder / "pdf").rglob("*.pdf"))), 5)

    def test_safe_paths(self):
        for addr in ["//lhavy.com.example.org/a.pdf", "//user@lhavy.com/a.pdf",
                     "https://lhavy.com:444/a.pdf", "javascript:a.pdf", "/%2e%2e/a.pdf",
                     "/%2Fespace/a.pdf", "/private/a.pdf", "/wp-admin/a.pdf", "/a.pdf?token=test",
                     "/%252e%252e/a.pdf","https://lhavy.com/x%00.pdf","https://lhavy.com/\\a.pdf"]:
            self.assertIsNone(d.pdf_path(d.local_url(addr, d.ORIGIN)), addr)

    def test_pagination(self):
        items = [media(i, f"{i}.pdf") for i in range(114)]
        def read(path):
            offset = 0 if path.endswith("=1") else 100
            return json.dumps(items[offset:offset+100]).encode(), {"X-WP-TotalPages":"2","X-WP-Total":"114"}
        self.assertEqual(len(d.media_library(read)), 114)
        items.pop()
        with self.assertRaises(ValueError):
            d.media_library(read)

    def test_cache(self):
        docs = d.Documents([], [media(1)])
        self.assertTrue(docs.copy(self.server, self.folder, self.cache))
        self.assertFalse(docs.copy(self.server, self.folder, self.cache))
        self.assertEqual(self.server.calls[-1].get_header("If-none-match"), '"Copie"')
        self.server.version = b"Suite"
        self.assertTrue(docs.copy(self.server, self.folder, self.cache))
        self.assertEqual(next((self.folder/"pdf").rglob("*.pdf")).read_bytes(), pdf(b"Suite"))
        next(self.cache.glob("*.pdf")).write_bytes(pdf(b"faux!"))
        docs.copy(self.server, self.folder, self.cache)
        self.assertIsNone(self.server.calls[-1].get_header("If-none-match"))
        self.assertEqual(next(self.cache.glob("*.pdf")).read_bytes(), pdf(b"Suite"))

    def test_failure_does_not_replace_valid_bytes(self):
        docs = d.Documents([], [media(1)])
        docs.copy(self.server, self.folder, self.cache)
        for data in (b"<html>Erreur</html>", pdf()[:-6], pdf().replace(b"xref\n0", b"none\n0")):
            with patch.object(self.server, "open", side_effect=lambda *a, **k: Response(data)):
                with self.assertRaises(RuntimeError):
                    docs.copy(self.server, self.folder, self.cache)
            self.assertEqual(next(self.cache.glob("*.pdf")).read_bytes(), pdf())
        with patch.object(self.server, "open", side_effect=TimeoutError()):
            with self.assertRaises(RuntimeError):
                docs.copy(self.server, self.folder, self.cache)
        self.assertEqual(next(self.cache.glob("*.pdf")).read_bytes(), pdf())

    def test_wrong_size(self):
        docs = d.Documents([], [dict(media(1), media_details={"filesize":1234})])
        with self.assertRaises(RuntimeError):
            docs.copy(self.server, self.folder, self.cache)


if __name__ == "__main__":
    unittest.main()
