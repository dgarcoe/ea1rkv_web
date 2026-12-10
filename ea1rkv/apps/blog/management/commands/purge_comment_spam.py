from django.core.management.base import BaseCommand
from ...spam import purge_spam


class Command(BaseCommand):
    help = "Elimina sólo comentarios que llevan más de 30 días en Spam"

    def handle(self, *args, **options):
        self.stdout.write(f"Comentarios spam eliminados: {purge_spam()}")
