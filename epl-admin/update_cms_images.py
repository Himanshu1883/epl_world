from django.conf import settings
from django.db import transaction
from cms.models import SitePage, PageSection

images = {
    "about-us": (
        "About EPL World",
        f"{settings.FRONTEND_URL}/stand-roar.webp",
    ),
    "contact-us": (
        "Contact EPL World",
        f"{settings.FRONTEND_URL}/stand-roar.webp",
    ),
}

with transaction.atomic():
    for slug, (title, url) in images.items():
        page, _ = SitePage.objects.get_or_create(
            slug=f"epl-company-{slug}",
            defaults={
                "title": title,
                "page_type": "content",
                "seo_title": title,
                "is_published": True,
            },
        )

        hero, _ = PageSection.objects.get_or_create(
            page=page,
            key="hero",
            defaults={"heading": title},
        )

        hero.background_image_url = url
        hero.save(update_fields=["background_image_url", "updated_at"])

        print(f"Updated {page.slug}: {hero.background_image_url}")
