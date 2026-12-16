"""Validate locally, or explicitly publish to Firestore. Never mutates seed data."""
import argparse
import json
from pathlib import Path
from Backend.repositories.catalog_snapshot import Catalog
from Backend.repositories.firestore_catalog import FirestoreCatalogRepository
from Backend.settings import get_settings


def validated_file(path):
    if path.stat().st_size > 700_000:
        raise ValueError('Catalog import is limited to 700 KB.')
    snapshot = Catalog(json.loads(path.read_text(encoding='utf-8')))
    if {d['name'] for d in snapshot.destinations()} != {'Hunza', 'Skardu', 'Murree', 'Swat', 'Lahore'}:
        raise ValueError('Published v1 catalogs must retain all five supported destinations.')
    return snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    parser.add_argument('--publish', action='store_true')
    parser.add_argument('--expected-revision', help='Current active revision; omit only for an empty database.')
    args = parser.parse_args()
    try:
        snapshot = validated_file(args.path)
        if args.publish:
            settings = get_settings()
            if settings.catalog_backend != 'firestore':
                raise ValueError('Publishing requires explicit CATALOG_BACKEND=firestore.')
            repository = FirestoreCatalogRepository(settings.firestore_project_id, settings.firestore_database,
                                                   settings.firestore_emulator_host)
            repository.publish(snapshot.destinations(), args.expected_revision)
        print(f'{"Published" if args.publish else "Validated"} catalog revision {snapshot.revision}; five destinations.')
    except Exception:
        # Input/provider exceptions may contain credentials or untrusted data.
        parser.exit(1, 'Catalog import failed. Check schema, connection and expected revision. No fallback was published.\n')


if __name__ == '__main__':
    main()
