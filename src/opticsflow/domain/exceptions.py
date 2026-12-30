class InvalidProductError(ValueError):
    """Datos de producto inválidos."""


class DuplicateProductError(ValueError):
    """El código ya pertenece a una ficha diferente."""


class VariantConflictError(ValueError):
    """La variante ya pertenece a otro código."""


class LabelValidationError(ValueError):
    """La ficha se conserva, pero requiere ajustes para este formato."""
