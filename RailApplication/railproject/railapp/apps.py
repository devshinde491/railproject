# railapp/apps.py
from django.apps import AppConfig

class RailappConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    label='railapp'
    name = 'railapp'

    def ready(self):
        import railapp.signals   # noqa  keeps signals registered