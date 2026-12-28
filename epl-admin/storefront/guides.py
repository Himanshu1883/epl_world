"""Build the guide routing index off the request path."""
import re
from django.utils.text import slugify
from api.models import Category, City, Event, Performer, Tournament, Venue
from cms.supplier_media import hosted_supplier_image
from api.serializers import TournamentListSerializer
from .models import GuideEntry


def route_slug(value):
    # Match the existing frontend's name-based routes, including underscore handling.
    return re.sub(r'[^a-z0-9]+', '-', slugify(value).replace('_', '-')).strip('-')


def save_manual_guide(performer):
    """Make a new performer available in the CMS picker before the next layout build."""
    kind = 'clubs' if performer.pk.startswith('custom-team-') else 'artists'
    path = GuideEntry.objects.filter(kind=kind, source_id=performer.pk).values_list('path', flat=True).first()
    image = (performer.image or performer.bg_image) if kind == 'clubs' else (performer.bg_image or performer.image)
    GuideEntry.objects.update_or_create(
        path=path or f'{kind}/{route_slug(performer.name)}', source_id=performer.pk,
        defaults={'kind': kind, 'name': performer.name, 'detail': 'Club' if kind == 'clubs' else 'Artist',
                  'image': hosted_supplier_image(image) if image else ''})


def rebuild_guides():
    rows = {}
    def artwork(*values):
        for value in values:
            if value and not value.split('?', 1)[0].endswith('/'):
                return hosted_supplier_image(value)
        return ''
    def add(kind, source_id, name, detail='', image='', slug=''):
        suffix = slug or route_slug(name)
        if not suffix or not name:
            return
        path = f'{kind}/{suffix}'
        rows.setdefault(path, GuideEntry(path=path, kind=kind, source_id=str(source_id),
            name=name, detail=detail, image=image))
    tournaments = list(Tournament.objects.select_related('category').order_by('pk'))
    for tournament, row in zip(tournaments, TournamentListSerializer(tournaments, many=True, context={'locale': 'en'}).data):
        add('competitions', row['tournament_id'], row['tournament_name'], row.get('category_name', ''),
            artwork(tournament.bg_image, row.get('tournament_image'), row.get('bg_image')), row.get('slug', ''))
    from .taxonomy import performer_groups
    manual = {row.source_id: row.path.split('/', 1)[1] for row in
              GuideEntry.objects.filter(source_id__startswith='custom-', kind__in=['artists', 'clubs'])}
    for kind, performers in performer_groups().items():
        for performer in performers:
            images = (performer.image, performer.bg_image) if kind == 'clubs' else (performer.bg_image, performer.image)
            add(kind, performer.pk, performer.name, 'Club' if kind == 'clubs' else 'Artist', artwork(*images), manual.get(performer.pk, ''))
    for row in Venue.objects.order_by('pk').values('venue_id', 'name', 'city_name', 'image', 'bg_image'):
        add('venues', row['venue_id'], row['name'], row['city_name'], artwork(row['bg_image'], row['image']))
    cities = set(Venue.objects.exclude(city_name='').values_list('city_name', flat=True))
    cities.update(Event.objects.exclude(city_name='').values_list('city_name', flat=True))
    city_images = {route_slug(name): image for name, image in City.objects.filter(is_published=True).exclude(image='').values_list('name', 'image')}
    for city in sorted(cities):
        add('cities', city, city, 'City guide', artwork(city_images.get(route_slug(city))))
    for row in Category.objects.order_by('pk').values('id', 'name', 'bg_image'):
        if not re.search(r'concert|music', row['name'], re.I):
            add('sports', row['id'], row['name'], 'Category', row['bg_image'])
    existing = GuideEntry.objects.in_bulk(rows)
    fields = ('kind', 'source_id', 'name', 'detail', 'image')
    GuideEntry.objects.bulk_create([row for key, row in rows.items() if key not in existing], batch_size=100)
    GuideEntry.objects.bulk_update([row for key, row in rows.items() if key in existing and
        any(getattr(row, f) != getattr(existing[key], f) for f in fields)], fields, batch_size=100)
    GuideEntry.objects.exclude(pk__in=rows).delete()


def entry(row):
    return {'name': row.name, 'path': row.path, 'detail': row.detail, 'image': row.image}
