from django.db.backends.signals import connection_created


def _allow_truncate_in_tests(sender, connection, **kwargs):
    # Test-only. Lets Django's test cleanup (TRUNCATE) pass the audit trigger.
    # Production never loads this file.
    with connection.cursor() as cursor:
        cursor.execute("SET audit.allow_truncate = 'on'")


connection_created.connect(_allow_truncate_in_tests)
