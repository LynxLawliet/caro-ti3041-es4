from rest_framework.permissions import SAFE_METHODS, BasePermission


class LecturaPublicaEscrituraPersonal(BasePermission):
    """GET, HEAD y OPTIONS son públicos; POST, PUT, PATCH y DELETE solo para cuentas del personal.

    Sin token la API responde 401 (por el esquema Bearer de JWTAuthentication); con el token de una
    cuenta sin `is_staff` responde 403. Los clientes de la tienda usan sesión y no tienen JWT.
    """

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        return bool(user and user.is_authenticated and user.is_staff)
