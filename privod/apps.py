from django.apps import AppConfig


class PrivodConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'privod'

    def ready(self):
        from django.db.backends.signals import connection_created

        def configure_sqlite(sender, connection, **kwargs):
            if connection.vendor != 'sqlite':
                return
            with connection.cursor() as cursor:
                cursor.execute('PRAGMA journal_mode=WAL;')
                cursor.execute('PRAGMA busy_timeout=5000;')

        connection_created.connect(configure_sqlite, dispatch_uid='meuro_sqlite_pragmas')
