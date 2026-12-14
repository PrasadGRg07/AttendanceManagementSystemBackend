from rest_framework.permissions import BasePermission

from .models import UserProfile


class IsAdminRole(BasePermission):
    """Allow access only to active users with the admin role or superuser status."""

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not user or not user.is_authenticated or not user.is_active:
            return False
        if user.is_superuser:
            return True
        profile = getattr(user, 'profile', None)
        return (
            profile is not None
            and not profile.is_blocked
            and profile.role == UserProfile.Role.ADMIN
        )
