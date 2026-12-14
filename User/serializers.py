from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers
from rest_framework.authtoken.models import Token

from .models import UserProfile

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """Serializer for full user CRUD with role and block management."""

    role = serializers.ChoiceField(
        choices=UserProfile.Role.choices,
        default=UserProfile.Role.GUARD,
    )
    is_blocked = serializers.BooleanField(default=False)
    password = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=False,
        style={'input_type': 'password'},
    )

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'password',
            'role',
            'is_blocked',
            'is_active',
            'date_joined',
        ]
        read_only_fields = ['id', 'is_active', 'date_joined']

    def to_representation(self, instance):
        data = super().to_representation(instance)
        profile = getattr(instance, 'profile', None)
        if profile is None:
            profile, _ = UserProfile.objects.get_or_create(
                user=instance,
                defaults={
                    'role': (
                        UserProfile.Role.ADMIN
                        if instance.is_superuser
                        else UserProfile.Role.GUARD
                    ),
                    'is_blocked': not instance.is_active,
                },
            )
        data['role'] = profile.role
        data['is_blocked'] = profile.is_blocked
        return data

    def validate_password(self, value: str) -> str:
        validate_password(value)
        return value

    def validate(self, attrs):
        if self.instance is None and not attrs.get('password'):
            raise serializers.ValidationError({'password': 'Password is required.'})
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        role = validated_data.pop('role', UserProfile.Role.GUARD)
        is_blocked = validated_data.pop('is_blocked', False)
        password = validated_data.pop('password')

        user = User.objects.create_user(
            password=password,
            is_active=not is_blocked,
            **validated_data,
        )
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.role = role
        profile.is_blocked = is_blocked
        profile.save(update_fields=['role', 'is_blocked', 'updated_at'])
        user.profile = profile
        return user

    @transaction.atomic
    def update(self, instance, validated_data):
        role = validated_data.pop('role', None)
        is_blocked = validated_data.pop('is_blocked', None)
        password = validated_data.pop('password', None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        if password:
            instance.set_password(password)

        if is_blocked is not None:
            instance.is_active = not is_blocked

        instance.save()

        profile, _ = UserProfile.objects.get_or_create(user=instance)
        updated_fields = []
        if role is not None and profile.role != role:
            profile.role = role
            updated_fields.append('role')
        if is_blocked is not None and profile.is_blocked != is_blocked:
            profile.is_blocked = is_blocked
            updated_fields.append('is_blocked')
        if updated_fields:
            updated_fields.append('updated_at')
            profile.save(update_fields=updated_fields)
        instance.profile = profile

        if is_blocked:
            Token.objects.filter(user=instance).delete()

        return instance


class RegisterSerializer(serializers.ModelSerializer):
    """Serializer for registering a new guard or admin user."""

    role = serializers.ChoiceField(
        choices=UserProfile.Role.choices,
        default=UserProfile.Role.GUARD,
    )
    password = serializers.CharField(
        write_only=True,
        required=True,
        style={'input_type': 'password'},
    )

    class Meta:
        model = User
        fields = [
            'id',
            'username',
            'email',
            'first_name',
            'last_name',
            'password',
            'role',
        ]
        read_only_fields = ['id']

    def validate_password(self, value: str) -> str:
        validate_password(value)
        return value

    @transaction.atomic
    def create(self, validated_data):
        role = validated_data.pop('role', UserProfile.Role.GUARD)
        password = validated_data.pop('password')
        user = User.objects.create_user(password=password, **validated_data)
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.role = role
        profile.save(update_fields=['role', 'updated_at'])
        user.profile = profile
        return user


class LoginSerializer(serializers.Serializer):
    """Serializer for username/password login."""

    username = serializers.CharField(required=True)
    password = serializers.CharField(
        required=True,
        write_only=True,
        style={'input_type': 'password'},
    )
