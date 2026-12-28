from django.db import transaction
from cms.models import SitePage, PageSection

images = {
    "about-us": (
        "About TixTransfer",
        "https://listmyticket.s3.eu-west-2.amazonaws.com/backend-uploads/tixtransfer/cms/tixtransfer-about-fans-ff7453a6.webp",
    ),
    "contact-us": (
        "Contact TixTransfer",
        "https://listmyticket.s3.eu-west-2.amazonaws.com/backend-uploads/tixtransfer/cms/tixtransfer-contact-stadium-concert-v2-c2c9abf1.webp",
    ),
}

with transaction.atomic():
    for slug, (title, url) in images.items():
        page, _ = SitePage.objects.get_or_create(
            slug=f"tix-{slug}",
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
