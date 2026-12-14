"""Backend de autenticación que respeta la baja lógica del personal."""
from django.contrib.auth.backends import ModelBackend


class ActiveStaffBackend(ModelBackend):
    """Bloquea el acceso de usuarios marcados como ``is_active_staff=False``.

    La gestión de usuarios desactiva a un empleado con ``is_active_staff``,
    pero el backend estándar solo revisa ``is_active``. Este backend une ambos
    indicadores para que un usuario dado de baja no pueda iniciar sesión ni
    mantener una sesión abierta.
    """

    def user_can_authenticate(self, user):
        return super().user_can_authenticate(user) and getattr(
            user, 'is_active_staff', True
        )
