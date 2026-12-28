from types import SimpleNamespace
from django.test import SimpleTestCase
from storefront.routing import nest_tournament_events


class TournamentRoutes(SimpleTestCase):
    def test_aliases_duplicates_and_future_imports(self):
        events = [SimpleNamespace(pk=str(i), tournament_id='league', tournament_name='Premier League',
                                  match_name='Liverpool vs Tottenham Hotspur') for i in range(4)]
        events[2].tournament_id = None
        events[2].tournament_name = 'Summer Games 2028'
        old = 'premier-league-liverpool-vs-tottenham-hotspur-tickets'
        rows = {'events/' + e.pk: dict(kind='event', target=e.pk, canonical='/en/concert/show-tickets')
                for e in events}
        rows[old] = dict(kind='event', target='0')
        nest_tournament_events(rows, events, {}, {'league': 'premier-league'}, {'3'})
        expected = '/en/premier-league/liverpool-vs-tottenham-hotspur-tickets'
        self.assertEqual(rows[old]['canonical'], expected)
        self.assertEqual(rows['events/0']['ticket_slug'], expected[4:])
        self.assertNotEqual(rows['events/1']['canonical'], expected)
        self.assertEqual(rows['events/2']['canonical'], expected.replace('premier-league', 'summer-games'))
        self.assertEqual(rows['events/3']['canonical'], '/en/concert/show-tickets')
        for i in range(3):
            self.assertEqual(rows[rows['events/' + str(i)]['ticket_slug']]['target'], str(i))
