"""Repository contract and explicit runtime adapter selection."""
from functools import lru_cache
from pathlib import Path
from typing import Protocol
import json
from Backend.repositories.catalog_snapshot import Catalog
from Backend.settings import get_settings

ROOT = Path(__file__).resolve().parents[2]


class CatalogUnavailable(RuntimeError):
    """Safe storage error. No provider exception text is exposed."""


class CatalogRepository(Protocol):
    def snapshot(self, revision: str | None = None) -> Catalog: ...


class JsonCatalogRepository:
    def __init__(self, path: Path):
        self.path = path

    def snapshot(self, revision=None):
        try:
            if self.path.stat().st_size > 700_000:
                raise ValueError('Catalog exceeds supported size.')
            snapshot = Catalog(json.loads(self.path.read_text(encoding='utf-8')))
            if revision is not None and snapshot.revision != revision:
                raise ValueError('Revision unavailable in JSON demo mode.')
            return snapshot
        except (OSError, ValueError, TypeError):
            raise CatalogUnavailable('Catalog could not be loaded or validated.') from None


@lru_cache(maxsize=8)
def _repository(backend, project, database, emulator_host):
    if backend == 'json':
        return JsonCatalogRepository(ROOT / 'Data' / 'destinations.json')
    try:
        from Backend.repositories.firestore_catalog import FirestoreCatalogRepository
        return FirestoreCatalogRepository(project, database, emulator_host)
    except Exception:
        raise CatalogUnavailable('Firestore configuration or credentials are unavailable.') from None


def get_catalog_repository() -> CatalogRepository:
    settings = get_settings()
    return _repository(settings.catalog_backend, settings.firestore_project_id,
                       settings.firestore_database, settings.firestore_emulator_host)
