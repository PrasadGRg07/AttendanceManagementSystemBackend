from django.http import JsonResponse


def health_check(_request):
    """Return a basic health status payload for frontend connectivity checks."""
    return JsonResponse({
        'status': 'ok',
        'service': 'django-backend',
    })
