from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

from .models import UserProfile

User = get_user_model()


class UserCrudAndAuthTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='admin1',
            email='admin1@example.com',
            password='StrongPassword123!',
        )
        self.admin.profile.role = UserProfile.Role.ADMIN
        self.admin.profile.save(update_fields=['role'])

        self.guard = User.objects.create_user(
            username='guard1',
            email='guard1@example.com',
            password='StrongPassword123!',
        )

    def test_register_guard_and_admin(self):
        res_guard = self.client.post(
            '/api/users/register/',
            {
                'username': 'newguard',
                'email': 'newguard@example.com',
                'password': 'StrongPassword123!',
                'role': 'guard',
            },
            format='json',
        )
        self.assertEqual(res_guard.status_code, status.HTTP_201_CREATED)
        self.assertIn('token', res_guard.data)
        self.assertEqual(res_guard.data['user']['role'], 'guard')

        res_admin = self.client.post(
            '/api/users/register/',
            {
                'username': 'newadmin',
                'email': 'newadmin@example.com',
                'password': 'StrongPassword123!',
                'role': 'admin',
            },
            format='json',
        )
        self.assertEqual(res_admin.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_admin.data['user']['role'], 'admin')

    def test_login_logout_and_me(self):
        login_res = self.client.post(
            '/api/users/login/',
            {'username': 'guard1', 'password': 'StrongPassword123!'},
            format='json',
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        token = login_res.data['token']
        self.assertEqual(login_res.data['user']['role'], 'guard')

        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token}')
        me_res = self.client.get('/api/users/me/')
        self.assertEqual(me_res.status_code, status.HTTP_200_OK)
        self.assertEqual(me_res.data['username'], 'guard1')

        logout_res = self.client.post('/api/users/logout/')
        self.assertEqual(logout_res.status_code, status.HTTP_200_OK)

        me_after_logout = self.client.get('/api/users/me/')
        self.assertEqual(me_after_logout.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_guard_cannot_access_admin_crud(self):
        self.client.force_authenticate(user=self.guard)
        res = self.client.get('/api/users/')
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_crud_block_unblock_and_delete(self):
        self.client.force_authenticate(user=self.admin)

        # Create
        create_res = self.client.post(
            '/api/users/',
            {
                'username': 'guard2',
                'email': 'guard2@example.com',
                'password': 'StrongPassword123!',
                'role': 'guard',
            },
            format='json',
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        user_id = create_res.data['id']

        # List with role filter
        list_res = self.client.get('/api/users/?role=guard')
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        usernames = {u['username'] for u in list_res.data}
        self.assertIn('guard2', usernames)
        self.assertNotIn('admin1', usernames)

        # Update role
        patch_res = self.client.patch(
            f'/api/users/{user_id}/',
            {'role': 'admin'},
            format='json',
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_res.data['role'], 'admin')

        # Block user and verify login is rejected with 403
        block_res = self.client.post(f'/api/users/{user_id}/block/')
        self.assertEqual(block_res.status_code, status.HTTP_200_OK)
        self.assertTrue(block_res.data['is_blocked'])
        self.assertFalse(block_res.data['is_active'])

        self.client.force_authenticate(user=None)
        blocked_login = self.client.post(
            '/api/users/login/',
            {'username': 'guard2', 'password': 'StrongPassword123!'},
            format='json',
        )
        self.assertEqual(blocked_login.status_code, status.HTTP_403_FORBIDDEN)

        # Unblock user and verify login succeeds
        self.client.force_authenticate(user=self.admin)
        unblock_res = self.client.post(f'/api/users/{user_id}/unblock/')
        self.assertEqual(unblock_res.status_code, status.HTTP_200_OK)
        self.assertFalse(unblock_res.data['is_blocked'])
        self.assertTrue(unblock_res.data['is_active'])

        # Delete user
        delete_res = self.client.delete(f'/api/users/{user_id}/')
        self.assertEqual(delete_res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(User.objects.filter(pk=user_id).exists())

    def test_admin_cannot_block_or_delete_self(self):
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(
            self.client.post(f'/api/users/{self.admin.pk}/block/').status_code,
            status.HTTP_400_BAD_REQUEST,
        )
        self.assertEqual(
            self.client.delete(f'/api/users/{self.admin.pk}/').status_code,
            status.HTTP_400_BAD_REQUEST,
        )
