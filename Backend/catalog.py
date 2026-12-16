"""V1 compatibility facade. Every planning run pins a repository snapshot."""
from Backend.repositories.catalog_snapshot import Catalog, Selection
from Backend.repositories.catalog_repository import get_catalog_repository


class ActiveCatalog:
    def snapshot(self):
        return get_catalog_repository().snapshot()

    @property
    def revision(self):
        return self.snapshot().revision

    def destinations(self):
        return self.snapshot().destinations()

    def destination(self, name):
        return self.snapshot().destination(name)

    def resolve(self, name, proposal, day_count):
        return self.snapshot().resolve(name, proposal, day_count)


catalog = ActiveCatalog()
