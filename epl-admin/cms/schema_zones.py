"""Resolve supplier wall clocks when the feed omits a usable IANA zone."""
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# Never apply a nationwide offset in countries with multiple time zones.
_REGIONS = {
    'Australia/Perth': ('perth', 'burswood', 'wa', 'western australia'),
    'Australia/Adelaide': ('adelaide', 'sa', 'south australia'),
    'Australia/Melbourne': ('melbourne', 'docklands', 'vic', 'victoria'),
    'Australia/Sydney': ('sydney', 'broadmeadow', 'newcastle', 'moore park', 'nsw', 'new south wales'),
    'Australia/Brisbane': ('brisbane', 'townsville', 'gold coast', 'qld', 'queensland'),
    'Australia/Hobart': ('hobart', 'tasmania', 'tas'),
    'Australia/Darwin': ('darwin', 'nt', 'northern territory'),
    'Australia/Canberra': ('canberra', 'act'),
}
_AU = {key: zone for zone, keys in _REGIONS.items() for key in keys}
_US = {
    'America/Los_Angeles': ('los angeles', 'san jose', 'san josé', 'pomona', 'san diego', 'inglewood', 'pasadena'),
    'America/Chicago': ('chicago', 'oklahoma city', 'st. louis', 'nashville'),
    'America/New_York': ('foxborough', 'columbus', 'new york', 'miami'),
}
_US_CITY = {city: zone for zone, cities in _US.items() for city in cities}
_US_VENUE = {
    'columbus stadium': 'America/New_York', 'st. louis stadium': 'America/Chicago',
    'san josé stadium': 'America/Los_Angeles', 'san diego stadium': 'America/Los_Angeles',
    'trestles state beach': 'America/Los_Angeles',
}
_MAINLAND_SPAIN = {'vigo', 'vitoria-gasteiz', 'valencia', 'getafe', 'navarra', 'bilbao', 'barcelona',
                   'madrid', 'vila-real', 'san sebastian de los reyes', 'sevilla', 'elche', 'seville'}
_COUNTRIES = {
    'Europe/London': ('gb', 'uk', 'united kingdom', 'england', 'scotland', 'wales', 'northern ireland'),
    'Europe/Paris': ('fr', 'france'), 'Europe/Berlin': ('de', 'germany'),
    'Europe/Rome': ('it', 'italy'), 'Europe/Amsterdam': ('nl', 'netherlands'),
    'Europe/Dublin': ('ie', 'ireland'), 'Europe/Brussels': ('be', 'belgium'),
    'Asia/Dubai': ('ae', 'uae', 'united arab emirates'),
}
_COUNTRY = {key: zone for zone, keys in _COUNTRIES.items() for key in keys}
_CITIES = {'abu dhabi': 'Asia/Dubai', 'dubai': 'Asia/Dubai', 'manchester': 'Europe/London',
           'london': 'Europe/London', 'paris': 'Europe/Paris', 'nanterre': 'Europe/Paris',
           'perth': 'Australia/Perth', 'burswood': 'Australia/Perth'}


def venue_zone(event, zone):
    venue = getattr(event, 'venue', None)
    for candidate in (getattr(venue, 'timezone', None), zone, getattr(event, 'timezone_name', None),
                      getattr(event, 'timezone', None)):
        if candidate and str(candidate) not in ('UTC', 'Etc/UTC', 'GMT', 'Etc/GMT'):
            try:
                return ZoneInfo(str(candidate))
            except (ZoneInfoNotFoundError, ValueError):
                continue
    # Imported venue rows can retain the previous city's country. Prefer the
    # occurrence's own location when present; explicit IANA zones always win.
    country = (event.country_name or getattr(venue, 'country_code', '') or getattr(venue, 'country_name', '') or '').strip().casefold()
    city = (event.city_name or getattr(venue, 'city_name', '') or '').strip().casefold()
    stadium = (getattr(event, 'stadium_name', '') or getattr(venue, 'name', '') or '').strip().casefold()
    name = _COUNTRY.get(country) if country else _CITIES.get(city)
    if country in ('us', 'usa', 'united states', 'united states of america'):
        name = _US_VENUE.get(stadium) or _US_CITY.get(city)
    elif country in ('es', 'spain'):
        if city in _MAINLAND_SPAIN:
            name = 'Europe/Madrid'
        elif city in ('las palmas', 'las palmas de gran canaria', 'santa cruz de tenerife'):
            name = 'Atlantic/Canary'
    elif country in ('au', 'aus', 'australia'):
        name = {'sydney football stadium': 'Australia/Sydney', 'perth stadium': 'Australia/Perth',
                'marvel stadium': 'Australia/Melbourne'}.get(stadium)
        name = name or _AU.get(city) or _AU.get((getattr(venue, 'address_region', '') or '').strip().casefold())
    return ZoneInfo(name) if name else zone
