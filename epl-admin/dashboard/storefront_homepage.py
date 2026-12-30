import json
import uuid
from urllib.parse import unquote, urlencode, urlsplit
from django import forms
from django.contrib import messages
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from dashboard.auth import admin_only_required
from dashboard.views import _base_context
from dashboard.cms.forms import _style
from dashboard.cms.image_upload import ImageUploadFormMixin
from dashboard.storefront_settings import safe_url
from cms.ordering import move_ordered, next_sort_order
from cms.models import SectionItem, PageSection, SitePage
from api.views.events import EventViewSet
from api.services.search import event_search_q
from cms.event_lifecycle import effective_start, upcoming_events
from storefront.models import GuideEntry, PageSnapshot
from storefront.homepage import ensure_section, guide_card, materialize, section_specs
from storefront.builders import build
from storefront.routing import homepage_aliases, route_index
from storefront.jobs import SNAPSHOT_LIMIT, defer_rebuilds, snapshot_bytes


def homepage_url(value):
    """A bare storefront slug is relative to the visitor's language."""
    if not value:
        return ''
    try:
        parsed = urlsplit(value)
    except ValueError as exc:
        raise forms.ValidationError('Enter a valid URL or slug.') from exc
    if (any(c.isspace() for c in value) or value.startswith('//') or
            any(part in ('.', '..') for part in unquote(parsed.path).split('/'))):
        raise forms.ValidationError('Use a URL or a hyphenated slug without spaces or relative path segments.')
    if not parsed.scheme and not value.startswith('/'):
        if value.startswith(('#', '?')):
            value = '/en' + value
        elif value.startswith(('en/', 'ar/')):
            value = '/' + value
        else:
            value = '/en/' + value
    elif not parsed.scheme and parsed.path.split('/')[1] not in ('en', 'ar', ''):
        value = '/en' + value
    if len(value) > 512:
        raise forms.ValidationError('The full URL must fit in 512 characters.')
    return safe_url(value)


class SectionSettings(forms.Form):
    heading = forms.CharField(max_length=255)
    url_slug = forms.SlugField(max_length=96, required=False, allow_unicode=True, label='Section URL slug',
                               widget=forms.TextInput(attrs={'placeholder': 'top-clubs', 'dir': 'ltr'}),
                               help_text='Example links after saving — /en/top-clubs and /ar/top-clubs.')
    body = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 2}))
    sort_order = forms.IntegerField(min_value=0, max_value=999, required=False, help_text='Lower numbers appear first on the homepage.')
    cta_label = forms.CharField(max_length=128, required=False, label='Section link label')
    cta_href = forms.CharField(max_length=512, required=False, label='Section link URL or slug',
                               widget=forms.TextInput(attrs={'placeholder': 'premier-league-tickets', 'dir': 'ltr'}),
                               help_text='Optional button destination. Leave blank to use the section slug or the default link.')
    visible = forms.BooleanField(required=False)
    mode = forms.ChoiceField(choices=[('automatic', 'Automatic catalog selection'), ('manual', 'My selected cards')])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _style(self)

    def clean_cta_href(self):
        return homepage_url(self.cleaned_data['cta_href'])

    def clean_url_slug(self):
        slug = self.cleaned_data['url_slug'].lower()
        if slug in {'main-content', 'storefront-navigation', 'marketplace-why-title', 'marketplace-plan-title',
                    'currency-options', 'language-options', 'navbar-search', 'mobile-menu-heading'}:
            raise forms.ValidationError('This slug is reserved. Choose a different section URL slug.')
        return slug


class CardForm(ImageUploadFormMixin, forms.Form):
    cms_image_upload_fields = ('image',)
    href = forms.CharField(max_length=512, required=False, label='Link destination')

    def clean_href(self):
        return homepage_url(self.cleaned_data['href'])

    reference = forms.CharField(required=False)
    title = forms.CharField(max_length=255, required=False)
    subtitle = forms.CharField(max_length=255, required=False)
    body = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 2}))
    image = forms.CharField(max_length=1024, required=False)

    def clean_image(self):
        return safe_url(self.cleaned_data['image'])


PICKS_TABS = {'football': 'Football', 'music': 'Concerts', 'sport': 'Other sports', 'other': 'Unlisted'}


def picks_group(event, artists):
    # Match the storefront's artist-first grouping over the same resolved fields.
    from api.event_category import resolve_event_category

    if event is None:
        return 'other'
    category = resolve_event_category(event)
    name = category['category_name'].casefold()
    parent = category['parent_category_name'].casefold()
    performer = event.performer_a_id or (event.team_id_a or '').strip()
    if performer in artists or any(term in parent + name for term in ('concert', 'music')):
        return 'music'
    if 'football' in name or 'soccer' in name:
        return 'football'
    return 'sport' if 'sport' in parent else 'other'


def editor_sections(publication, specs, artists=None):
    """Use the published order, including existing manual cards with no current offer."""
    data = None
    if (publication and publication.digest and not publication.error
            and publication.built_revision == publication.requested_revision):
        data = json.loads(bytes(publication.body))['data']
    if not data or data.get('sections', {}).keys() != specs.keys():
        data = build('en/home')
    if artists is not None:
        artists.update(str(row['performer_id']) for row in data.get('performers', [])
                       if row.get('storefront_kind') == 'artists' or row.get('schema_type') in ('person', 'music_group'))
    events = {str(row['event_id']): row.get('slug') for row in data.get('events', [])}
    for section in data['sections'].values():
        if section['kind'] == 'events':
            for card in section['items']:
                ref = card['ref']
                card['default_href'] = '/en/' + (events.get(ref) or 'events/' + ref).lstrip('/').removeprefix('en/')
    return data['sections']


def event_choices(group):
    from storefront.taxonomy import football_events_q, music_events_q, other_sports_q

    rows = upcoming_events(EventViewSet.queryset.all())
    if group:
        rows = rows.filter({'football': football_events_q, 'music': music_events_q, 'sport': other_sports_q}[group]())
    return rows


def event_prices(refs=None):
    """Read only confirmed event prices for the picker, in bulk, without supplier calls."""
    from django.db.models import F, Q
    from api.models import Event
    from api.services.public_event_fields import inventory_with_fallback
    from cms.event_lifecycle import public_state
    from cms.inventory_snapshots import money
    from listings.models import Listing

    local = Listing.objects.filter(status=Listing.STATUS_ACTIVE, price__gt=0, quantity__gt=F('quantity_sold'))
    candidates = upcoming_events(Event.objects.all()).exclude(match_name__icontains='DO NOT BUY')
    if refs is not None:
        local = local.filter(event_id__in=refs)
        candidates = candidates.filter(pk__in=refs)
    # Materialize IDs to avoid comparing supplier and seller columns with different collations.
    local_ids = list(local.order_by().values_list('event_id', flat=True).distinct())
    candidates = candidates.filter(
        (Q(supplier_tickets_available=True, price_start_from__gt=0) & ~Q(supplier_total_tickets=0))
        | Q(pk__in=local_ids)
    ).order_by().only('event_id', 'currency', 'price_start_from', 'price_with_symbol',
                      'supplier_tickets_available', 'match_date', 'seo_lifecycle')
    events = {event.pk: event for event in candidates}
    inventory = inventory_with_fallback(events)
    prices = {}
    for pk, event in events.items():
        stock = inventory.get(f'event:inventory:v1:{pk}') or {}
        amount = money(stock.get('minimum_price'))
        if amount and stock.get('available') and public_state(event)['can_purchase']:
            currency = stock.get('currency') or event.currency
            prices[pk] = (stock.get('price') or '').strip() or f'{currency} {amount:.2f}'.strip()
    return prices


def catalogue(request, key, spec, cards, picks_tab=None, artists=()):
    from django.db.models import Case, When, Value
    from cms.event_defaults import event_display_image, stored_default_urls
    from dashboard.query import paginate, querystring

    _, kind, group, limit = spec
    query = request.GET.get('q', '').strip()[:120]
    price = request.GET.get('price', '') if kind == 'events' else ''
    selected = {card['ref'] for card in cards}
    replacing = next((card for card in cards if card['ref'] == request.GET.get('replace')), None)
    if kind == 'events':
        prices = event_prices()
        rows = event_choices(group)
        if query:
            rows = rows.filter(event_search_q(query))
        if price == 'priced':
            rows = rows.filter(pk__in=prices)
        elif price == 'missing':
            rows = rows.exclude(pk__in=prices)
        priced_first = Case(When(pk__in=prices, then=Value(0)), default=Value(1))
        rows = rows.order_by(priced_first, 'lifecycle_start', 'pk')
        if picks_tab:
            rows = [event for event in rows if picks_group(event, artists) == picks_tab] if picks_tab != 'other' else []
        page = paginate(request, rows, 12)
        page.object_list = [{'ref': event.pk, 'event': event} for event in page]
        saved = EventViewSet.queryset.in_bulk(selected)
        defaults = stored_default_urls()
        for card in [*cards, *page.object_list]:
            ref = card['ref']
            event = card.pop('event', None) or saved.get(ref)
            card['price'] = prices.get(ref, '')
            card['title'] = card.get('title') or (event.match_name if event else '') or 'Unavailable event'
            if event:
                card['date'] = effective_start(event)
                card['detail'] = event.stadium_name or event.tournament_name
                card['image'] = card.get('image') or event_display_image(event, defaults)
    else:
        guides = list(GuideEntry.objects.filter(kind=group).order_by('name', 'pk'))
        choices = [guide_card(row) for row in guides if query.casefold() in row.name.casefold()]
        if key == 'categories' and query.casefold() in 'concerts':
            choices.append({'ref': 'directory:artists', 'name': 'Concerts', 'detail': 'Music'})
        page = paginate(request, choices, 12)

    tabs = []
    visible_cards = cards
    if picks_tab:
        grouped = {tab: [] for tab in PICKS_TABS}
        for card in cards:
            grouped[picks_group(saved.get(card['ref']), artists)].append(card)
        visible_cards = grouped[picks_tab]
        if replacing not in visible_cards:
            replacing = None
        tabs = [{'key': tab, 'label': label, 'count': len(grouped[tab])}
                for tab, label in PICKS_TABS.items() if tab != 'other' or grouped[tab] or picks_tab == tab]
    for card in page.object_list:
        card['selected'] = card['ref'] in selected
        card['disabled'] = card['selected'] or (kind == 'events' and not card['price'])
    return {'page_obj': page, 'query': query, 'querystring': querystring(request),
            'price_filter': price, 'replacing': replacing, 'free_slots': limit - len(cards),
            'pick_tabs': tabs, 'selection_cards': visible_cards,
            'unpriced_count': sum(not card.get('price') for card in cards) if kind == 'events' else 0}


def add_cards(request, section, key, spec, action, ref, picks_tab=None, artists=()):
    _, kind, group, limit = spec
    refs = list(dict.fromkeys(request.POST.getlist('references'))) if action == 'bulk_add' else [ref]
    if action == 'replace':
        refs = [request.POST.get('replacement', '')]
    if kind in ('guides', 'events') and (not refs or not all(refs)):
        raise ValueError('Select at least one catalogue record.')
    if action != 'add' and kind not in ('guides', 'events'):
        raise ValueError('Choose a catalogue section.')

    current = {item.extra.get('ref'): item for item in section.items.all()}
    if action == 'replace' and ref not in current:
        raise ValueError('This card has changed. Reload the section.')
    if len(current) + len(refs) - int(action == 'replace') > limit:
        raise ValueError('There are too few open slots. Replace a card or remove one first.')
    if kind in ('guides', 'events') and current.keys() & set(refs):
        raise ValueError('That card is already in this section.')
    if kind == 'events':
        if set(refs) != event_prices(refs).keys():
            raise ValueError('Choose upcoming events with tickets and a current price in this section.')
        sources = event_choices(group).in_bulk(refs)
        if picks_tab and (picks_tab == 'other' or any(picks_group(sources.get(value), artists) != picks_tab for value in refs)):
            raise ValueError('Choose an event from the active Event picks category.')
    elif kind == 'guides':
        sources = GuideEntry.objects.filter(kind=group).in_bulk(refs)
    if len(refs) > 1 and (any(request.POST.get(k) for k in ('title', 'subtitle', 'image', 'href')) or request.FILES):
        raise ValueError('Select just one card to customise its title, image or URL.')
    form = CardForm(request.POST, request.FILES, upload_request=request)
    if not form.is_valid():
        raise ValueError(' '.join(str(error) for errors in form.errors.values() for error in errors))
    values = form.cleaned_data
    if kind == 'links' and not values['href']:
        raise ValueError('Enter a destination for this link.')
    if action == 'replace':
        order = current[ref].sort_order
        current[ref].delete()
    else:
        order = next_sort_order(section.items.all())
    for identity in refs:
        title = subtitle = image = ''
        if kind in ('guides', 'events'):
            source = sources.get(identity)
            if key == 'categories' and identity == 'directory:artists':
                title, subtitle = 'Concerts', 'Music'
            elif source is None:
                raise ValueError('Choose a valid catalogue card for this section.')
            elif kind == 'guides':
                title, subtitle, image = source.name, source.detail, source.image
            else:
                title = source.match_name
        else:
            identity = 'text:' + uuid.uuid4().hex
            if not values['title']:
                raise ValueError('Enter a title for this card.')
        SectionItem.objects.create(section=section, title=values['title'] or title,
            subtitle=values['subtitle'] or subtitle, body=values['body'], image_url=values['image'] or image,
            href=values['href'], sort_order=order, extra={'ref': identity, 'image_override': bool(values['image']),
                                                         'href_override': bool(values['href'])})
        order += 10


@admin_only_required
def homepage_sections(request):
    if request.method == 'POST' and request.POST.get('action') == 'create_section':
        title = request.POST.get('title','').strip()
        if not title or len(title) > 255:
            messages.error(request,'Enter a section title of up to 255 characters.')
        elif len(section_specs()) >= 28:
            messages.error(request,'You have reached the section limit. Hide or reuse an existing section.')
        else:
            with transaction.atomic(), defer_rebuilds():
                page = ensure_section('hero').page
                type(page).objects.select_for_update().get(pk=page.pk)
                key = 'custom-' + uuid.uuid4().hex[:12]
                PageSection.objects.create(page=page,key='epl-'+key,heading=title,sort_order=160,extra={'mode':'manual'})
            messages.success(request,'Section created. Add your cards below.')
            return redirect(reverse('dashboard:storefront-homepage')+'?section='+key)
        return redirect('dashboard:storefront-homepage')
    SECTIONS = section_specs()
    key = request.POST.get('section') or request.GET.get('section', 'competitions')
    if key not in SECTIONS: raise Http404()
    if SECTIONS[key][1] == 'links':
        return redirect(reverse('dashboard:storefront-menus') + ('#header' if key == 'header' else '#footer'))
    settings_form = None
    requested_tab = (request.POST if request.method == 'POST' else request.GET).get('picks_tab')
    picks_tab = (requested_tab if requested_tab in PICKS_TABS else 'football') if key == 'picks' else None
    section_query = urlencode({'section': key, **({'picks_tab': picks_tab} if picks_tab else {})})
    artists = set()
    if request.method == 'POST':
        try:
            with transaction.atomic(), defer_rebuilds():
                section = ensure_section(key)
                action = request.POST.get('action')
                if action == 'settings' or request.POST.get('href'):
                    # Section and card slugs share a single URL namespace.
                    SitePage.objects.select_for_update().only('pk').get(pk=section.page_id)
                # Lock this editor's parent row so concurrent reorder/add operations serialize.
                section = type(section).objects.select_for_update().get(pk=section.pk)
                if (section.extra.get('mode') != 'manual' or requested_tab in PICKS_TABS and picks_tab) and action != 'delete_section':
                    publication = PageSnapshot.objects.filter(pk='en/home').first()
                    current = editor_sections(publication, SECTIONS, artists if picks_tab else None)[key]
                if action == 'delete_section':
                    if not key.startswith('custom-'): raise ValueError('Built-in sections can be hidden, not deleted.')
                    section.delete()
                    messages.success(request,'Custom section removed.')
                    return redirect('dashboard:storefront-homepage')
                if action == 'settings':
                    settings_form = SectionSettings(request.POST)
                    if settings_form.is_valid():
                        slug = settings_form.cleaned_data['url_slug']
                        if slug and PageSection.objects.filter(page_id=section.page_id, extra__url_slug=slug).exclude(pk=section.pk).exists():
                            settings_form.add_error('url_slug', 'Another homepage section already uses this slug.')
                    if settings_form.errors:
                        raise ValueError('Check the highlighted section settings.')
                    values = settings_form.cleaned_data
                    if values['mode'] == 'manual' and section.extra.get('mode') != 'manual':
                        materialize(section, key, current['items'])
                    section.heading = values['heading']; section.body = values['body']; section.is_visible = values['visible']
                    section.sort_order = values['sort_order'] if values['sort_order'] is not None else section.sort_order
                    section.cta_label = values['cta_label']; section.cta_href = values['cta_href']
                    section.extra = {**section.extra, 'mode': values['mode']}
                    if 'url_slug' in request.POST:
                        section.extra['url_slug'] = values['url_slug']
                    section.save()
                else:
                    if section.extra.get('mode') != 'manual':
                        materialize(section, key, current['items'])
                    ref = request.POST.get('reference', '')
                    active_tab = picks_tab if requested_tab in PICKS_TABS else None
                    siblings = section.items.all()
                    if active_tab:
                        identities = list(siblings.values_list('extra__ref', flat=True))
                        events = EventViewSet.queryset.in_bulk(identities)
                        tab_refs = [identity for identity in identities if picks_group(events.get(identity), artists) == active_tab]
                        siblings = siblings.filter(extra__ref__in=tab_refs)
                    if action == 'bulk_remove':
                        refs = list(dict.fromkeys(request.POST.getlist('references')))
                        if not refs: raise ValueError('Select at least one card to remove.')
                        items = siblings.filter(extra__ref__in=refs)
                        if items.count() != len(refs): raise ValueError('Some selected cards no longer exist. Reload and try again.')
                        items.delete()
                    elif action in ('add', 'bulk_add', 'replace'):
                        if action == 'replace' and not siblings.filter(extra__ref=ref).exists():
                            raise ValueError('This card is outside the active category.')
                        add_cards(request, section, key, SECTIONS[key], action, ref, active_tab, artists)
                    else:
                        item = siblings.filter(extra__ref=ref).first()
                        if not item: raise ValueError('Card no longer exists. Reload this section.')
                        if action == 'remove': item.delete()
                        elif action in ('up', 'down'): move_ordered(item, action, siblings=siblings)
                        elif action == 'update':
                            form = CardForm(request.POST, request.FILES, upload_request=request)
                            if not form.is_valid(): raise ValueError('; '.join(str(error) for errors in form.errors.values() for error in errors))
                            values = form.cleaned_data
                            if not values['title']: raise ValueError('Enter a card title.')
                            if SECTIONS[key][1] == 'links' and not values['href']: raise ValueError('Enter a destination for this link.')
                            if 'href' in request.POST:
                                item.href = values['href']
                                item.extra = {**item.extra, 'href_override': bool(item.href)}
                            item.extra={**item.extra,'image_override':bool(values['image']) and (values['image'] != item.image_url or item.extra.get('image_override',False))}
                            item.title=values['title'];item.subtitle=values['subtitle'];item.body=values['body'];item.image_url=values['image'];item.save()
                        else: raise ValueError('Choose a valid action.')
                home = build('en/home')
                if action == 'settings' or request.POST.get('href'):
                    homepage_aliases(home['sections'], route_index(), validate=True)
                if len(snapshot_bytes(home)) > SNAPSHOT_LIMIT:
                    raise ValueError('There is too much content for one homepage. Remove a few cards or shorten the text.')
            messages.success(request, 'Homepage saved. The storefront is refreshed automatically.')
            return redirect(reverse('dashboard:storefront-homepage') + '?' + section_query)
        except (ValueError, forms.ValidationError) as exc:
            messages.error(request, str(exc))
    publication = PageSnapshot.objects.filter(pk='en/home').first()
    sections = editor_sections(publication, SECTIONS, artists if picks_tab else None)
    current = sections[key]
    is_catalog = current['kind'] in ('events', 'guides')
    picker = catalogue(request, key, SECTIONS[key], current['items'], picks_tab, artists) if is_catalog else {'selection_cards': current['items']}
    icons = {'hero': 'home', 'competitions': 'trophy', 'recent': 'clock', 'clubs': 'users',
             'artists': 'music', 'concerts': 'music', 'cities': 'pin', 'venues': 'building',
             'header': 'topbar', 'categories': 'grid', 'picks': 'calendar', 'trending': 'chart'}
    links = []
    for name, section in sections.items():
        if section['kind'] == 'links':
            continue
        area = 'Homepage'
        count = len(section['items'])
        links.append({'key': name, 'title': section['heading'] or SECTIONS[name][0],
                      'visible': section['visible'], 'count': count,
                      'area': area, 'order': -1 if name == 'hero' else section['sort_order'],
                      'icon': icons.get(name, {'events': 'ticket', 'links': 'footer'}.get(section['kind'], 'page')),
                      'kind': section['kind']})
    links.sort(key=lambda link: (link['area'], link['order']))
    if settings_form is None:
        settings_form = SectionSettings(initial=current)
    hidden_fields = set()
    if key != 'why' and not key.startswith('custom-'): hidden_fields.add('body')
    if current['kind'] == 'links' or key == 'hero': hidden_fields.add('sort_order')
    if current['kind'] == 'personal': hidden_fields.add('mode')
    from django.conf import settings
    preview_url = urlsplit(settings.STOREFRONT_REVALIDATE_URL)._replace(path='/en',query='',fragment='').geturl() if settings.STOREFRONT_REVALIDATE_URL else ''
    return render(request, 'dashboard/storefront_homepage.html', _base_context(request,
        active='storefront-homepage', preview_url=preview_url, is_custom=key.startswith('custom-'), publication=publication, section_key=key, current=current, settings_form=settings_form, settings_fields=[field for field in settings_form if field.name not in hidden_fields], settings_hidden=[field for field in settings_form if field.name in hidden_fields], show_image=key != 'competitions' and (current['kind'] in ('guides','events') or key == 'hero' or key.startswith('custom-')),
        section_links=links, section_query=section_query, picks_tab=picks_tab, limit=SECTIONS[key][3], is_catalog=is_catalog, **picker))
