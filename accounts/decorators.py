"""Decoradores para controlar el acceso según el rol del usuario."""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse


def acceso_requerido(nombre_permiso):
    """Exige que el usuario haya iniciado sesión y tenga el permiso indicado.

    `nombre_permiso` es el nombre de un método del modelo User, por ejemplo
    'has_purchase_access' o 'has_reports_access'.

    Uso:
        @acceso_requerido('has_purchase_access')
        def purchase_list(request):
            ...
    """
    def decorador(vista):
        @wraps(vista)
        @login_required
        def envoltura(request, *args, **kwargs):
            verificar = getattr(request.user, nombre_permiso, None)
            if verificar is None or not verificar():
                # Las peticiones POST vienen del JavaScript y esperan JSON.
                if request.method == 'POST':
                    return JsonResponse({'error': 'No tienes permiso para realizar esta acción.'}, status=403)
                # Las demás muestran la página 403 del sistema.
                raise PermissionDenied
            return vista(request, *args, **kwargs)
        return envoltura
    return decorador