"""Contrôle du catalogue et des PDF réellement servis par GitHub Pages après déploiement."""
from hashlib import sha256
import json
import re
import sys
import time
from urllib.request import build_opener, Request

from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent))
from lecture import NoRedirect
from documents import CHUNK, retry

BASE = "https://f1asmr-v6.github.io/lhavy-secours/"
CLIENT = build_opener(NoRedirect())


def get(path):
    return CLIENT.open(Request(BASE + path, headers={"Accept-Encoding": "identity"}), timeout=60)


def inventory(expected):
    # La nouvelle version peut prendre un moment pour atteindre le point de présence.
    if not re.fullmatch("[a-f0-9]{64}", expected):
        raise ValueError("Empreinte de publication manquante.")
    for attempt in range(10):
        try:
            with get("pdf-inventaire.json?v=" + expected[:16]) as response:
                data = response.read(2_000_000)
            if sha256(data).hexdigest() == expected:
                return json.loads(data)
        except OSError:
            pass
        time.sleep(8)
    raise RuntimeError("Le nouvel inventaire n’est pas encore visible sur GitHub Pages.")


def check_pdf(file):
    sha = sha256()
    size = 0
    with get(file["url"]) as response:
        if response.status != 200 or response.headers.get_content_type() != "application/pdf":
            raise ValueError("Le serveur ne renvoie pas un PDF.")
        while part := response.read(CHUNK):
            sha.update(part)
            size += len(part)
            if size > file["bytes"]:
                raise ValueError("Fichier trop volumineux.")
    if size != file["bytes"] or sha.hexdigest() != file["sha256"]:
        raise ValueError("Fichier tronqué ou modifié en ligne.")


def verify(expected, full):
    files = inventory(expected)
    def catalogue():
        with get("pdf.html?v=" + expected[:16]) as response:
            html = response.read(4_000_000).decode()
        listed = set(re.findall(r'href="(pdf/[a-f0-9]{16}/[A-Za-z0-9_-]+\.pdf)"', html))
        if not files or len(listed) != len(files) or listed != {item["url"] for item in files}:
            raise ValueError("Le catalogue en ligne est incomplet.")
    retry(catalogue)
    sample = files if full else [min(files, key=lambda x: x["bytes"])]
    for i, item in enumerate(sample, 1):
        try:
            retry(lambda: check_pdf(item))
        except Exception as error:
            raise RuntimeError("Échec du contrôle en ligne de " + item["url"]) from error
        if i % 20 == 0:
            print(f"{i}/{len(sample)} fichiers vérifiés.", flush=True)
    print(f"Catalogue en ligne : {len(files)} liens. Copie conforme sur GitHub Pages : "
          f"{len(sample)}/{len(sample)} PDF contrôlés, {sum(x['bytes'] for x in sample)} octets.")


if __name__ == "__main__":
    verify(sys.argv[1], "--complet" in sys.argv[2:])
