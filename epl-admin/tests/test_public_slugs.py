from unittest import TestCase

from storefront.public_slugs import canonicalize, public_slugs, without_years


class PublicSlugTests(TestCase):
    def test_years_and_dates(self):
        for old, new in [
            ('oasis-concerts-2027-tickets', 'oasis-concerts-tickets'),
            ('2028-summer-games-tickets', 'summer-games-tickets'),
            ('stadiums/2028-stadium', 'stadiums/stadium'),
            ('concert/show-2032-05-12-tickets', 'concert/show-05-12-tickets'),
            ('season-2026-27', 'season'),
            ('team-120270', 'team-120270'),
        ]:
            self.assertEqual(without_years(old), new)

    def test_existing_and_future_posts(self):
        names = public_slugs(['tour-2026', 'tour', 'tour-2027'])
        self.assertEqual(names, {'tour': 'tour', 'tour-2026': 'tour-2', 'tour-2027': 'tour-3'})

    def test_event_aliases_preserve_booking_target(self):
        rows = {}
        for year in (2026, 2027):
            path = f'cup-{year}-tickets'
            for alias in (path, f'events/{year}'):
                rows[alias] = dict(target=str(year), canonical='/en/' + path, ticket_slug=path)
        canonicalize(rows)
        for year, clean in [(2026, 'cup-tickets'), (2027, 'cup-2-tickets')]:
            self.assertEqual(rows[clean]['target'], str(year))
            self.assertEqual(rows[f'events/{year}']['ticket_slug'], clean)
            self.assertEqual(rows[f'cup-{year}-tickets']['canonical'], '/en/' + clean)
