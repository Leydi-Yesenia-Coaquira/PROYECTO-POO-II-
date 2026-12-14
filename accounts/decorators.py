"""Decoradores de control de acceso basados en los roles del sistema."""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def permission_required(predicate_name):
    """Exige que el usuario autenticado cumpla un predicado de rol.

    El predicado es un método sin argumentos del modelo ``User``, por ejemplo
    ``has_inventory_access`` o ``has_reports_access``. Los superusuarios
    siempre tienen acceso. Si el usuario no cumple el predicado se lanza
    ``PermissionDenied`` (HTTP 403).
    """

    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def _wrapped(request, *args, **kwargs):
            user = request.user
            predicate = getattr(user, predicate_name, None)
            if user.is_superuser or (callable(predicate) and predicate()):
                return view_func(request, *args, **kwargs)
            raise PermissionDenied

        return _wrapped

    return decorator
