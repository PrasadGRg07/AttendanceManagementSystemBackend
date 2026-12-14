from django.db import connection
from django.http import JsonResponse


def health_check(_request):
    """Verify database connectivity and return service health status."""
    with connection.cursor() as cursor:
        cursor.execute('SELECT 1')
        cursor.fetchone()

    return JsonResponse({
        'status': 'ok',
        'service': 'django-backend',
        'database': connection.vendor,
    })
