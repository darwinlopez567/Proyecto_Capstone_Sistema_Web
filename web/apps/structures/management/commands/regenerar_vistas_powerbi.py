from django.core.management.base import BaseCommand

from apps.structures.services.powerbi_views import PowerBIViews, view_name
from core.models import Category


class Command(BaseCommand):
    help = "Vuelve a crear la vista de Power BI de cada categoría con estructura vigente."

    def handle(self, *args, **options):
        views = PowerBIViews()
        for category in Category.objects.order_by("name"):
            if views.refresh(category):
                self.stdout.write(f"Vista dbo.{view_name(category)} actualizada")
