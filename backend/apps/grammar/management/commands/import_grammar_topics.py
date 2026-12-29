import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.grammar.models import GrammarTopic


class Command(BaseCommand):
    help = (
        "Gramer konularını fixtures/topics.json dosyasından yükler. "
        "Var olan konular koda göre güncellenir, hiçbir konu silinmez."
    )

    def handle(self, *args, **options):
        path = Path(settings.BASE_DIR) / "apps" / "grammar" / "fixtures" / "topics.json"
        with open(path, encoding="utf-8") as f:
            topics = json.load(f)

        created_count = 0
        with transaction.atomic():
            for topic in topics:
                code = topic.pop("code")
                _, created = GrammarTopic.objects.update_or_create(
                    code=code, defaults=topic
                )
                created_count += created

        self.stdout.write(self.style.SUCCESS(
            f"Konu yükleme tamamlandı! Yeni eklenen: {created_count}, "
            f"Güncellenen: {len(topics) - created_count}"
        ))
