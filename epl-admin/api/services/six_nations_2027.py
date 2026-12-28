"""Verified kick-offs for identified supplier records in the 2027 men's Six Nations."""
from datetime import datetime
from zoneinfo import ZoneInfo

# Times are GMT in the organiser's publication:
# https://www.sixnationsrugby.com/en/news/1206461/2027-guinness-mens-six-nations-fixtures-schedule-confirmed
# The February Dublin listing has conflicting opponents and the London finale lists
# Cardiff as its venue. Neither is eligible for a time-only correction.
FIXTURES = {
    '2fc4a68635c26db1019047965180ce1b': ('France vs Wales', '2027-02-06T16:40Z', 'Europe/Paris'),
    'b53086d558f1127993271e8c504ded45': ('Scotland vs Italy', '2027-02-06T14:10Z', 'Europe/London'),
    'b63c87b0a41016ad29313f0d7393cee8': ('Scotland vs Wales', '2027-02-13T16:40Z', 'Europe/London'),
    '792b765aa995daf26cf6f17f519c949d': ('England vs France', '2027-02-14T15:10Z', 'Europe/London'),
    'b750f74544cb00c138079607276995e9': ('Wales vs Ireland', '2027-02-20T14:10Z', 'Europe/London'),
    '27609bf6990a3f2f5bddb7908b421ea7': ('England vs Italy', '2027-02-20T16:40Z', 'Europe/London'),
    'af0da643a413a1551f47198cfccae577': ('France vs Scotland', '2027-02-21T15:10Z', 'Europe/Paris'),
    '9e5f64cde99af96fdca0e02a3d24faec': ('Scotland vs Ireland', '2027-03-05T20:10Z', 'Europe/London'),
    '956058422500de80654a14d89ca9a010': ('Wales vs England', '2027-03-06T16:40Z', 'Europe/London'),
    'c944f1ed33079ef19b1965581683dece': ('Ireland vs France', '2027-03-13T20:10Z', 'Europe/Dublin'),
}


def kickoff_fields(event):
    fixture = FIXTURES.get(event.pk)
    if not fixture or event.match_name.strip().casefold() != fixture[0].casefold():
        return {}
    if not event.match_date or event.match_date.year != 2027:
        return {}
    start = datetime.fromisoformat(fixture[1])
    local = start.astimezone(ZoneInfo(fixture[2]))
    return dict(match_date=start, match_time=local.strftime('%H:%M'), event_date_utc=start,
                event_date_formatted=local.strftime('%d/%m/%Y · %H:%M'),
                event_date_utc_formatted=start.isoformat(), timezone_name=fixture[2])
