"""Storefront menu editor. The homepage owns the layout alongside its existing settings."""
import hashlib
import json

from django import forms
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import render

from cms.models import SitePage
from dashboard.auth import admin_only_required
from dashboard.storefront_settings import safe_url
from dashboard.views import _base_context
from storefront.homepage import PAGE_SLUG, SECTIONS, automatic_cards, ensure_section
from storefront.jobs import defer_rebuilds
from storefront.menu_layout import COPY, FOOTERS, GROUPS, expand_layout, translator
from storefront.models import PageSnapshot
from storefront.navigation import navigation_data
from storefront.site_content import site_content


def editor_catalog():
    data = navigation_data()
    translate = translator()
    rows = {}
    for key in ('competitions', 'sports', 'artists', 'clubs', 'cities', 'venues'):
        cards = data['competition_cards' if key == 'competitions' else key]
        if key in ('competitions', 'clubs'):
            # The storefront keeps the initial layout's featured rows first.
            featured = {row['path']: i for i, row in enumerate(automatic_cards(key, [], SECTIONS))}
            cards = sorted(cards, key=lambda c: featured.get(c['path'], len(featured)))
        if key == 'sports':
            priority = ('sports/football', 'sports/la-2028', 'sports/rugby')
            cards = sorted(cards, key=lambda c: priority.index(c['path']) if c['path'] in priority else len(priority))
        rows[key] = [{'ref': c['path'], 'title': c['name'], 'ar': translate(c['name']),
                      'href': c.get('href') or '/en/' + c['path'],
                      'image': (c.get('bg_image') if key == 'venues' else c.get('image')) if key in ('artists', 'venues', 'cities') else ''}
                     for c in cards]
    events = {event['event_id']: {'ref': event['event_id'], 'title': event['match_name'],
              'ar': translate(event['match_name']), 'date': str(event.get('match_date', ''))[:10],
              'venue': event.get('stadium_name') or event.get('city_name', ''),
              'venueAr': translate(event.get('stadium_name') or event.get('city_name', '')),
              'href': '/en/' + (event.get('slug') or 'events/' + event['event_id'])} for event in data['events']}
    for key, ids in [('concerts', data['concert_ids']), ('other', data['other_ids'])]:
        rows[key] = [events[pk] for pk in ids if pk in events]
    # Send each date once. Branches use IDs so similarly named clubs and matches stay distinct.
    rows['events'] = events
    rows['relations'] = {key: data[key] for key in ('sport_competitions','competitions','competition_events','club_events')}
    rows['football'] = data['sport_competitions'].get('sports/football') or [
        c['path'] for c in data['competition_cards'] if c['detail'].casefold() in ('football', 'soccer')]
    return rows


def _text(value, limit=255, *, optional=False):
    if not isinstance(value, str) or len(value) > limit or (not optional and not value.strip()):
        raise ValueError('Check both language fields and the length of each label.')
    return value.strip()


def _rows(value, limit=60):
    if not isinstance(value, list) or len(value) > limit or not all(isinstance(row, dict) for row in value):
        raise ValueError(f'Use up to {limit} rows in a section.')
    return value


def _label(row, limit=255, optional=False):
    if not isinstance(row, dict):
        raise ValueError('Check the section label.')
    return {'title': _text(row.get('title', ''), limit, optional=optional),
            'ar': _text(row.get('ar', ''), limit, optional=optional),
            'visible': row.get('visible', True) is True}


def _destination(value):
    return safe_url(_text(value, 1024))


def _links(rows, kinds=(), *, dynamic=False):
    result = []
    refs = set()
    for item in _rows(rows, 1500 if dynamic else 60):
        if dynamic and item.get('ref'):
            ref = _text(item['ref'], 300)
            if ref in refs:
                raise ValueError('A catalogue item can appear only once per list.')
            refs.add(ref)
            row = {'ref': ref}
            if item.get('visible') is False:
                row['visible'] = False
            if item.get('title') or item.get('ar'):
                row.update(_label(item))
            if item.get('href'):
                row['href'] = _destination(item['href'])
        else:
            row = {**_label(item), 'href': _destination(item.get('href'))}
            if kinds:
                kind = item.get('kind')
                if kind not in kinds:
                    raise ValueError('Choose a valid menu type.')
                row['kind'] = kind
                if kind == 'custom':
                    row['items'] = _links(item.get('items'))
        result.append(row)
    return result


def clean_layout(data):
    if not isinstance(data, dict) or not isinstance(data.get('groups'), dict) or not isinstance(data.get('copy'), dict):
        raise ValueError('The layout is incomplete. Reload the editor.')
    result = {'header': _links(data.get('header'), ('football', 'artists', 'sports', 'other', 'link', 'custom')),
              'actions': _links(data.get('actions'), ('sell', 'track', 'help', 'link')),
              'groups': {}, 'footer': [], 'copy': {}, 'branches': {}}
    branches = data.get('branches', {})
    if not isinstance(branches, dict):
        raise ValueError('Invalid submenu.')
    for path, items in branches.items():
        if not path.startswith(('football|competitions/', 'sports|sports/')):
            raise ValueError('Unknown menu parent.')
        result['branches'][_text(path, 720)] = _links(items, dynamic=True)
    for key in GROUPS:
        group = data['groups'].get(key)
        result['groups'][key] = {**_label(group), 'items': _links(group.get('items'), dynamic=key != 'discover')}
        if 'position' in group:
            position = group['position']
            if type(position) is not int or not 0 <= position < len(GROUPS):
                raise ValueError('Invalid menu group position.')
            result['groups'][key]['position'] = position
    for item in _rows(data.get('footer'), 18):
        source = item.get('source', '')
        if source and source not in FOOTERS:
            raise ValueError('Unknown footer source.')
        result['footer'].append({**_label(item), 'kind': 'strip' if item.get('kind') == 'strip' else 'column',
                                 'source': source, 'items': [] if source else _links(item.get('items'))})
    for key in COPY:
        row = data['copy'].get(key)
        result['copy'][key] = _label(row, 500, optional=key != 'cta_label')
    result['copy']['cta_label']['href'] = _destination(data['copy']['cta_label'].get('href'))
    return result


def _version(page):
    return hashlib.sha256(str(page.updated_at if page else None).encode()).hexdigest()


def save_layout(request):
    layout = clean_layout(json.loads(request.POST.get('layout', '')))
    with transaction.atomic(), defer_rebuilds():
        page = SitePage.objects.select_for_update().filter(slug=PAGE_SLUG).first()
        if request.POST.get('version') != _version(page):
            raise ValueError('Someone updated the layout while you were editing. Reload before saving.')
        if not page:
            page = ensure_section('hero').page
        settings = {**page.extra.get('storefront', {}), **{key: item['title'] for key, item in layout['copy'].items()
                    if key != 'copyright'}, 'cta_url': layout['copy']['cta_label']['href']}
        page.extra = {**page.extra, 'menu_layout': layout, 'storefront': settings}
        # Check the same wire budget as the publisher, without rebuilding the catalogue.
        snapshot = PageSnapshot.objects.filter(key='en/layout').first()
        payload = json.loads(bytes(snapshot.body))['data'] if snapshot and snapshot.body else {}
        payload['menu_layout'] = layout
        payload['site'] = {**payload.get('site', {}), **settings}
        if len(json.dumps({'data': payload}, ensure_ascii=False, separators=(',', ':')).encode()) > 100_000:
            raise ValueError('This layout exceeds the publication limit. Shorten labels or remove some custom links.')
        page.save(update_fields=['extra', 'updated_at'])
        return _version(page)


@admin_only_required
def storefront_menus(request):
    if request.method == 'POST':
        try:
            version = save_layout(request)
        except (ValueError, forms.ValidationError) as exc:
            return JsonResponse(
                {'error': exc.messages[0] if isinstance(exc, forms.ValidationError) else str(exc)}, status=400)
        return JsonResponse({'saved': True, 'version': version})
    page = SitePage.objects.filter(slug=PAGE_SLUG).first()
    site = site_content()
    saved = page.extra.get('menu_layout') if page else None
    layout = expand_layout(site, saved, edit=True)
    return render(request, 'dashboard/storefront_menus.html', _base_context(
        request, active='storefront-menus', layout=layout, catalog=editor_catalog(), version=_version(page),
        logo=site.get('logo'), brand=site['brand_name']))
