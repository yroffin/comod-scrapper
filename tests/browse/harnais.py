"""Exécute une commande `main(argv)` hors ligne et capture ce qu'elle produit.

Le réseau est simulé en remplaçant `requests.Session.get` : chaque chemin est
servi depuis un dictionnaire de routes (HTML ou code HTTP). `time.sleep` est
neutralisé pour que les pauses de politesse ne ralentissent pas les tests.
"""

from __future__ import annotations

import contextlib
import http
import io
import os
import sys
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import requests

BASE = "https://www.coursesu.com"
PROG = "coursesu-produits"

# Une route : le HTML servi (HTTP 200), ou (code HTTP, HTML).
Route = str | tuple[int, str]


@dataclass
class Resultat:
    stdout: str
    stderr: str
    code: int
    exception: str | None
    urls: list[str]
    fichiers: dict[str, str] = field(default_factory=dict)


def _reponse(url: str, route: Route | None) -> requests.Response:
    if route is None:
        statut, html = 404, "<html>introuvable</html>"
    elif isinstance(route, tuple):
        statut, html = route
    else:
        statut, html = 200, route
    r = requests.Response()
    r.status_code = statut
    r._content = html.encode("utf-8")
    r.encoding = "utf-8"
    r.url = url
    r.reason = http.HTTPStatus(statut).phrase
    return r


@contextlib.contextmanager
def _reseau_simule(routes: dict[str, Route], urls: list[str]) -> Iterator[None]:
    def get(_self: requests.Session, url: str, **_kwargs: Any) -> requests.Response:
        urls.append(url)
        chemin = url.removeprefix(BASE)
        return _reponse(url, routes.get(chemin))

    origine_get, origine_sleep = requests.Session.get, time.sleep
    requests.Session.get = get  # type: ignore[assignment,method-assign]
    time.sleep = lambda _s: None
    try:
        yield
    finally:
        requests.Session.get = origine_get  # type: ignore[method-assign]
        time.sleep = origine_sleep


def _code_sortie(e: SystemExit, stderr: io.StringIO) -> int:
    """Reproduit l'interpréteur : sys.exit("msg") écrit msg et sort en 1."""
    if e.code is None:
        return 0
    if isinstance(e.code, int):
        return e.code
    print(e.code, file=stderr)
    return 1


def executer(
    main: Callable[[list[str] | None], object],
    argv: list[str],
    routes: dict[str, Route],
    dossier: Path,
) -> Resultat:
    """Lance `main(argv)` dans `dossier` avec le réseau simulé."""
    out, err = io.StringIO(), io.StringIO()
    urls: list[str] = []
    code, exception = 0, None
    cwd, argv0 = Path.cwd(), sys.argv[0]
    os.chdir(dossier)
    sys.argv[0] = PROG
    try:
        with (
            _reseau_simule(routes, urls),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            try:
                main(argv)
            except SystemExit as e:
                code = _code_sortie(e, err)
            except Exception as e:  # noqa: BLE001 - équivaut à une trace non capturée
                code = 1
                exception = f"{type(e).__module__}.{type(e).__name__}: {e}"
    finally:
        os.chdir(cwd)
        sys.argv[0] = argv0
    fichiers = {
        p.name: p.read_text(encoding="utf-8")
        for p in sorted(dossier.iterdir())
        if p.is_file()
    }
    return Resultat(out.getvalue(), err.getvalue(), code, exception, urls, fichiers)
