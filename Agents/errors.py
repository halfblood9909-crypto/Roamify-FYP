class CatalogChoiceError(ValueError):
    def __init__(self, field):
        self.field = field
        super().__init__('Choose an available priced planning option from this destination; reviewed quotes cannot be used as confirmed costs.')


class PlanningOptionsError(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)
