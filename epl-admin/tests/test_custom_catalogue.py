from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from api.services.event_inventory import get_display_inventory, get_event_inventory
from api.services.sync import _CatalogIndex, _event_from_item
from dashboard.forms import EventCatalogEditForm, EventForm, ManualPerformerForm
from dashboard.storefront_homepage import event_choices
from storefront.discovery import filtered_events
from storefront.guides import rebuild_guides
from storefront.models import GuideEntry
from storefront.routing import build_route_index


class ManualCatalogue(TestCase):
    def test_manual_artist(self):
        self.assertEqual(reverse('dashboard:performer-add'), '/admin/performers/add/')
        form = ManualPerformerForm({'kind': 'artist', 'name': 'Sample Violet Ensemble'})
        self.assertTrue(form.is_valid(), form.errors)
        artist = form.save()
        self.assertTrue(artist.name_locked and artist.image_locked)
        guide = GuideEntry.objects.get(source_id=artist.pk, kind='artists')
        data = {'performer_a': artist.pk, 'match_name': 'Sample Violet Ensemble Live',
                'match_date': timezone.now() + timedelta(days=60)}
        event_form = EventForm(data)
        self.assertTrue(event_form.is_valid(), event_form.errors)
        event = event_form.save()
        self.assertTrue(event.catalog_locked)
        self.assertEqual(event.team_id_a, artist.pk)
        self.assertEqual(event.team_name_a, artist.name)
        self.assertTrue(event_choices('music').filter(pk=event.pk).exists())
        self.assertTrue(filtered_events(guide).filter(pk=event.pk).exists())
        catalog = _CatalogIndex()
        self.assertIsNone(catalog.performer(artist.pk, 'Unwanted rename', ''))
        self.assertIsNone(_event_from_item({'event_id': event.pk}, catalog, timezone.now()))
        second = ManualPerformerForm({'kind': 'performer', 'name': 'Example Stage Guest'})
        self.assertTrue(second.is_valid(), second.errors)
        guest = second.save()
        self.assertTrue(GuideEntry.objects.filter(kind='artists', source_id=guest.pk).exists())
        team_form = ManualPerformerForm({'kind': 'team', 'name': 'Example Sports Club'})
        self.assertTrue(team_form.is_valid(), team_form.errors)
        team = team_form.save()
        self.assertTrue(GuideEntry.objects.filter(kind='clubs', source_id=team.pk).exists())
        edit = EventCatalogEditForm({**data, 'performer_b': guest.pk, 'price_start_from': 0,
                                     'category_name': 'Concerts'}, instance=event)
        self.assertTrue(edit.is_valid(), edit.errors)
        event = edit.save()
        self.assertEqual(event.team_id_b, guest.pk)
        self.assertTrue(event.catalog_locked)
        rebuild_guides()
        guide.refresh_from_db()
        routes = build_route_index()
        self.assertEqual(routes['sample-violet-ensemble-tickets']['target'], guide.path)
        self.assertEqual(routes['concert/sample-violet-ensemble-tickets']['target'], event.pk)
        with patch('api.services.event_inventory._customer_listings', return_value=[]):
            self.assertFalse(get_display_inventory(event.pk)['available'])
            self.assertFalse(get_event_inventory(event.pk)['available'])
