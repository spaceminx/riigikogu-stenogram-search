"""docs/api.md lists every route (RV-90 of the 2026-12-05 audit)."""

import re
from pathlib import Path

from src.api.routes import router

DOC = Path(__file__).resolve().parent.parent / "docs" / "api.md"


def shape(path: str) -> str:
    return re.sub(r"\{[^}]*\}", "{}", path)


def test_every_route_is_in_the_api_doc():
    documented = {
        (m, shape(p)) for m, p in re.findall(r"`(GET|POST) (/[^`\s?]*)", DOC.read_text("utf-8"))
    }
    missing = [
        (method, route.path)
        for route in router.routes
        for method in sorted(getattr(route, "methods", set()) - {"HEAD", "OPTIONS"})
        if (method, shape(route.path)) not in documented
    ]
    assert missing == []
