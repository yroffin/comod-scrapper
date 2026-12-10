"""PocketBase jetable (docker) pour les tests d'intégration du catalogue.

- Image construite depuis ./Dockerfile (PocketBase 0.40.6).
- Superutilisateur et bot créés avec des mots de passe générés au lancement :
  aucun secret n'est écrit dans le dépôt (ADR 0002). L'application reçoit un
  jeton « impersonate » du bot, généré par le superutilisateur.
- Schéma importé depuis le bloc JSON de docs/specs/catalogue.md.
- Collection `courseu_bots` minimale, créée seulement ici (hors périmètre).
- Collections du catalogue vidées avant chaque test.
"""

from __future__ import annotations

import json
import re
import secrets
import subprocess
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import pytest
import requests

from scrapper.catalogue.infrastructure.pocketbase.config import ConfigPocketBase
from scrapper.catalogue.infrastructure.pocketbase.fabrique import (
    DepotsPocketBase,
    connecter,
)

ICI = Path(__file__).parent
SPEC = ICI.parents[2] / "docs" / "specs" / "catalogue.md"
IMAGE = "scrapper-pocketbase-test:0.40.6"
DUREE_JETON_S = 3600
PAR_PAGE_TEST = 3  # petite page : « plus de produits qu'une page » avec peu de données
# Ordre de vidage : d'abord ce qui référence les autres collections.
COLLECTIONS = [
    "courseu_prices",
    "courseu_scrape_runs",
    "courseu_products",
    "courseu_categories",
    "courseu_stores",
]


@dataclass
class InstancePocketBase:
    url: str
    admin: requests.Session
    bot: ConfigPocketBase = field(repr=False)

    def creer_bot(self) -> str:
        """Nouvel enregistrement de `courseu_bots` ; renvoie son id."""
        mdp = secrets.token_urlsafe(24)
        r = _verifier(
            self.admin.post(
                f"{self.url}/api/collections/courseu_bots/records",
                json={
                    "email": f"bot-{secrets.token_hex(4)}@test.local",
                    "password": mdp,
                    "passwordConfirm": mdp,
                },
            )
        )
        return str(r.json()["id"])

    def jeton(self, bot_id: str, duree_s: int = DUREE_JETON_S) -> str:
        """Jeton impersonate (non renouvelable) du bot, par le superutilisateur."""
        r = _verifier(
            self.admin.post(
                f"{self.url}/api/collections/courseu_bots/impersonate/{bot_id}",
                json={"duration": duree_s},
            )
        )
        return str(r.json()["token"])

    def changer_mot_de_passe(self, bot_id: str) -> None:
        """Change le mot de passe du bot : tous ses jetons sont révoqués."""
        mdp = secrets.token_urlsafe(24)
        _verifier(
            self.admin.patch(
                f"{self.url}/api/collections/courseu_bots/records/{bot_id}",
                json={"password": mdp, "passwordConfirm": mdp},
            )
        )

    def compter(self, collection: str) -> int:
        """Nombre d'enregistrements, vu par le superutilisateur."""
        r = self.admin.get(
            f"{self.url}/api/collections/{collection}/records", params={"perPage": 1}
        )
        r.raise_for_status()
        return int(r.json()["totalItems"])


def schema_depuis_spec() -> list[dict[str, object]]:
    texte = SPEC.read_text(encoding="utf-8")
    bloc = re.search(
        r"## Modèle de données \(export PocketBase\).*?```json\n(.*?)\n```", texte, re.S
    )
    if bloc is None:
        raise RuntimeError(f"Bloc JSON du schéma introuvable dans {SPEC}")
    schema: list[dict[str, object]] = json.loads(bloc.group(1))
    return schema


def _docker(*args: str) -> str:
    return subprocess.run(
        ["docker", *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def _attendre(url: str) -> None:
    for _ in range(60):
        try:
            if requests.get(f"{url}/api/health", timeout=1).ok:
                return
        except requests.RequestException:
            pass
        time.sleep(0.25)
    raise RuntimeError("PocketBase ne démarre pas")


def _verifier(r: requests.Response) -> requests.Response:
    if not r.ok:
        raise RuntimeError(
            f"{r.request.method} {r.url} : HTTP {r.status_code} {r.text}"
        )
    return r


def _preparer(url: str, conteneur: str) -> InstancePocketBase:
    email_admin, mdp_admin = "admin@test.local", secrets.token_urlsafe(24)
    _docker(
        "exec",
        conteneur,
        "/pb/pocketbase",
        "superuser",
        "upsert",
        email_admin,
        mdp_admin,
        "--dir=/pb/pb_data",
    )
    admin = requests.Session()
    auth = _verifier(
        admin.post(
            f"{url}/api/collections/_superusers/auth-with-password",
            json={"identity": email_admin, "password": mdp_admin},
        )
    )
    admin.headers["Authorization"] = auth.json()["token"]
    collections = f"{url}/api/collections"
    _verifier(
        admin.put(f"{collections}/import", json={"collections": schema_depuis_spec()})
    )
    _verifier(admin.post(collections, json={"name": "courseu_bots", "type": "auth"}))
    instance = InstancePocketBase(url, admin, ConfigPocketBase(url, ""))
    bot_id = instance.creer_bot()
    instance.bot = ConfigPocketBase(url, instance.jeton(bot_id))
    return instance


@pytest.fixture(scope="session")
def pocketbase() -> Iterator[InstancePocketBase]:
    _docker("build", "-q", "-t", IMAGE, str(ICI))
    conteneur = _docker("run", "-d", "--rm", "-p", "127.0.0.1::8090", IMAGE)
    try:
        hote = _docker("port", conteneur, "8090").splitlines()[0]
        url = f"http://{hote}"
        _attendre(url)
        yield _preparer(url, conteneur)
    finally:
        subprocess.run(
            ["docker", "rm", "-f", conteneur], capture_output=True, check=False
        )


@pytest.fixture
def depots(pocketbase: InstancePocketBase) -> DepotsPocketBase:
    for collection in COLLECTIONS:
        _verifier(
            pocketbase.admin.delete(
                f"{pocketbase.url}/api/collections/{collection}/truncate"
            )
        )
    return connecter(pocketbase.bot, par_page=PAR_PAGE_TEST)
