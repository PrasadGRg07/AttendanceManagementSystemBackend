from django.conf import settings
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver


class UserProfile(models.Model):
    """Stores application role and block status for each Django user."""

    class Role(models.TextChoices):
        ADMIN = 'admin', 'Admin'
        GUARD = 'guard', 'Guard'

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.GUARD,
    )
    is_blocked = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f'{self.user.username} ({self.role})'

    def set_blocked(self, blocked: bool) -> None:
        """Update block status, sync user.is_active, and revoke tokens when blocked."""
        self.is_blocked = blocked
        self.save(update_fields=['is_blocked', 'updated_at'])
        if self.user.is_active == blocked:
            self.user.is_active = not blocked
            self.user.save(update_fields=['is_active'])
        if blocked:
            from rest_framework.authtoken.models import Token
            Token.objects.filter(user=self.user).delete()


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_user_profile(sender, instance, created, **kwargs):
    """Ensure every User has an associated UserProfile."""
    if created:
        default_role = (
            UserProfile.Role.ADMIN if instance.is_superuser else UserProfile.Role.GUARD
        )
        UserProfile.objects.get_or_create(
            user=instance,
            defaults={
                'role': default_role,
                'is_blocked': not instance.is_active,
            },
        )
