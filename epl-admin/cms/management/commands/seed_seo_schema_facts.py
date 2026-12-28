"""Import verified venue and event schema values by catalogue ID."""
import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from api.models import Event, Venue

VENUE_FIELDS = {'address', 'city_name', 'country_code', 'address_region', 'postal_code', 'latitude', 'longitude'}
EVENT_FIELDS = {'organizer_name', 'organizer_url', 'ticket_sale_start'}
CARDIFF = {'678a1491514b7f1006d605e9161946b1': {
    # https://tickets.cardiffcityfc.co.uk/
    'address': 'Leckwith Road', 'city_name': 'Cardiff',
    'country_code': 'GB', 'postal_code': 'CF11 8AZ',
}}


class Command(BaseCommand):
    help = 'Preview or seed missing SEO schema facts from verified catalogue records.'

    def add_arguments(self, parser):
        parser.add_argument('--file', type=Path, help='JSON with venues and events objects keyed by catalogue ID.')
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--reference-geo', action='store_true', help='Persist verified coordinate pairs already bundled with the venue guides.')

    @transaction.atomic
    def handle(self, *args, **options):
        try:
            data = json.loads(options['file'].read_text(encoding='utf-8')) if options['file'] else {}
            venues = data.get('venues', {}) if options['file'] else {pk: dict(facts) for pk, facts in CARDIFF.items()}
            if options['reference_geo']:
                from cms.venue_references import reference_coordinates

                for pk in Venue.objects.filter(latitude=None, longitude=None).values_list('pk', flat=True):
                    if coordinates := reference_coordinates(pk):
                        fields = venues.setdefault(str(pk), {})
                        for field, value in zip(('latitude', 'longitude'), coordinates):
                            fields.setdefault(field, f'{value:.6f}')
            groups = ((Venue, VENUE_FIELDS, venues),
                      (Event, EVENT_FIELDS, data.get('events', {})))
            updated = 0
            for model, allowed, records in groups:
                for pk, values in records.items():
                    if set(values) - allowed:
                        raise ValueError(f'Unsupported fields for {pk}')
                    row = model.objects.select_for_update().get(pk=pk)
                    updates = {}
                    for key, value in values.items():
                        if value in (None, '') or getattr(row, key) not in (None, ''):
                            continue
                        if key == 'ticket_sale_start':
                            stamp = parse_datetime(value)
                            if stamp is None or timezone.is_naive(stamp):
                                raise ValueError(f'{pk} requires an ISO sale start with timezone')
                        field = model._meta.get_field(key)
                        cleaned = field.clean(value, row)
                        if key in ('latitude', 'longitude') and abs(cleaned) > (90 if key == 'latitude' else 180):
                            raise ValueError(f'{pk} has out-of-range {key}')
                        updates[key] = cleaned
                    if updates:
                        updated += 1
                        if options['apply']:
                            model.objects.filter(pk=pk).update(**updates)
        except (AttributeError, TypeError, OSError, ValueError, ValidationError, Venue.DoesNotExist, Event.DoesNotExist) as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(f'{updated} records with new facts. ' + ('Saved.' if options['apply'] else 'Preview only.'))
