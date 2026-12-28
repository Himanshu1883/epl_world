from django.db.models import Q
from django import forms
from django.utils import formats, timezone
from django.utils.text import slugify

import uuid

from api.models import Category, City, Country, Event, Performer, Tournament, User, Venue
from dashboard.cms.image_upload import ImageUploadFormMixin


def _unique_catalog_slug(model, name: str, pk) -> str:
    base = slugify(name)[:110] or 'item'
    slug = base
    number = 2
    while model.objects.filter(slug=slug).exclude(pk=pk).exists():
        suffix = f'-{number}'
        slug = f'{base[: 120 - len(suffix)]}{suffix}'
        number += 1
    return slug


class LoginForm(forms.Form):
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'input'
        self.fields['email'].label = 'Email Address'
        self.fields['email'].widget.attrs.update(autocomplete='email', placeholder='Enter your email')
        self.fields['password'].widget.attrs.update(autocomplete='current-password', placeholder='Enter your password')


class CategoryForm(ImageUploadFormMixin, forms.ModelForm):
    cms_image_upload_fields = ('bg_image',)

    class Meta:
        model = Category
        fields = ('name', 'parent', 'encrypted_id', 'external_id', 'source_numeric_id', 'bg_image')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['parent'].queryset = Category.objects.filter(parent__isnull=True)
        self.fields['parent'].required = False
        if 'bg_image' in self.fields:
            self.fields['bg_image'].label = 'Card background image'
            self.fields['bg_image'].help_text = (
                'Full-width card/hero background. Shown in CMS navigation, category cards, and catalog APIs.'
            )
            self.fields['bg_image'].required = False
        for field in self.fields.values():
            field.widget.attrs['class'] = 'input'


class TournamentForm(ImageUploadFormMixin, forms.ModelForm):
    accent_color_picker = forms.CharField(required=False, label='Choose accent color', widget=forms.TextInput(attrs={'type': 'color'}))

    cms_image_upload_fields = ('tournament_image', 'bg_image')

    class Meta:
        model = Tournament
        fields = (
            'tournament_name',
            'category',
            'tournament_image',
            'bg_image',
            'storefront_href',
            'accent_color',
            'total_match',
            'category_name',
            'parent_category_name',
            'checkout_attendees',
        )
        labels = {'checkout_attendees': 'Ask for attendee details at checkout'}
        help_texts = {'checkout_attendees': ''}
        widgets = {
            'tournament_image': forms.URLInput(attrs={'placeholder': 'https://…'}),
            'bg_image': forms.URLInput(attrs={'placeholder': 'https://…'}),
            # Drawn as a switch (tournament-catalog-editor.css .tc-toggle).
            'checkout_attendees': forms.CheckboxInput(attrs={'class': 'tc-switch', 'role': 'switch'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['accent_color'].required = False
        self.fields['accent_color_picker'].initial = self.instance.accent_color or '#08111f'
        self.fields['accent_color'].widget.attrs.update(placeholder='#37003C', pattern='#[0-9a-fA-F]{6}', maxlength=7, spellcheck='false')
        self.fields['category'].queryset = Category.objects.filter(parent__isnull=False)
        for name in self.cms_image_upload_fields:
            if name in self.fields:
                self.fields[name].help_text = (
                    'Paste a URL or use Upload below. Uploads are stored in S3 and saved as a media library record.'
                )
        if 'bg_image' in self.fields:
            self.fields['bg_image'].label = 'Card background image'
            # This is the shared tournament background used throughout the storefront.
            self.fields['bg_image'].help_text = (
                'Shared background for this tournament across homepage cards, directories, navigation and its page. Paste a URL or upload below.'
            )
        if 'storefront_href' in self.fields:
            from cms.pages.entity_storefront_href import normalize_storefront_href

            self.fields['storefront_href'].label = 'Storefront URL path'
            self.fields['storefront_href'].help_text = (
                'Canonical link used on competition cards and navigation. The storefront adds /en; '
                'enter /premier-league-tickets here.'
            )
            self.fields['storefront_href'].widget.attrs.setdefault('placeholder', '/premier-league-tickets')
            self.initial['storefront_href'] = normalize_storefront_href(self.instance.storefront_href)
        for field in self.fields.values():
            if 'class' not in field.widget.attrs:
                field.widget.attrs['class'] = 'input'

    def clean_accent_color(self):
        return (self.cleaned_data['accent_color'] or self.instance.accent_color or '#172B4D').upper()

    def clean_storefront_href(self):
        from cms.pages.entity_storefront_href import normalize_storefront_href

        return normalize_storefront_href(self.cleaned_data.get('storefront_href', ''))


def _new_custom_event_id() -> str:
    return f'custom-{uuid.uuid4().hex[:12]}'


def apply_event_denormalized_fields(event: Event) -> None:
    """Copy FK labels onto event row for API/list display."""
    if event.tournament_id and event.tournament:
        event.tournament_name = event.tournament.tournament_name or event.tournament_name
        event.tournament_id_external = event.tournament.tournament_id
        if not event.parent_category_name:
            event.parent_category_name = event.tournament.parent_category_name or ''
        if not event.category_name:
            event.category_name = event.tournament.category_name or ''
    if event.category_id and event.category:
        event.category_name = event.category.name or event.category_name
        if event.category.parent_id and event.category.parent:
            event.parent_category_name = event.category.parent.name or event.parent_category_name
    if event.venue_id and event.venue:
        event.stadium_name = event.venue.name or event.stadium_name
        event.stadium_id = event.venue.venue_id
        event.city_name = event.venue.city_name or event.city_name
        event.country_name = event.venue.country_name or event.country_name

class EventParticipants(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for side, label in [('a', 'Artist, performer or home team'), ('b', 'Second performer or away team')]:
            key = 'performer_' + side
            field = self.fields[key]
            # Older edit forms omit these controls entirely. Keep their links intact.
            if self.instance.pk and self.is_bound and self.add_prefix(key) not in self.data:
                field.disabled = True
            field.label = label
            field.queryset = Performer.objects.only('performer_id', 'name', 'image').order_by('name')
            field.empty_label = 'Select from catalogue (optional)'

    def clean(self):
        data = super().clean()
        if data.get('performer_a') and data['performer_a'] == data.get('performer_b'):
            self.add_error('performer_b', 'Select a different performer.')
        return data

    def link_participants(self, event):
        for side in ('a', 'b'):
            field = 'performer_' + side
            if field not in self.changed_data:
                continue
            person = getattr(event, field)
            setattr(event, 'team_id_' + side, person.pk if person else '')
            for attr in ('name', 'image'):
                key = 'team_' + attr + '_' + side
                if key not in self.changed_data or not getattr(event, key):
                    setattr(event, key, getattr(person, attr) if person else '')


class EventForm(EventParticipants):
    class Meta:
        model = Event
        fields = (
            'performer_a', 'performer_b', 'is_olympic_session', 'session_label',
            'match_name',
            'match_date',
            'match_time',
            'event_type',
            'tournament',
            'venue',
            'category',
            'team_name_a',
            'team_name_b',
            'tournament_name',
            'stadium_name',
            'city_name',
            'country_name',
            'parent_category_name',
            'category_name',
            'price_start_from',
            'price_with_symbol',
            'currency',
        )
        widgets = {
            'match_date': forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['price_start_from'].required = False
        self.fields['match_date'].help_text = 'Enter the start in ' + timezone.get_current_timezone_name()
        self.fields['category'].help_text = 'Use Music or Concerts for concert listings.'
        self.fields['tournament'].queryset = Tournament.objects.only('tournament_name').order_by('tournament_name')
        self.fields['tournament'].required = False
        self.fields['venue'].queryset = Venue.objects.only('name', 'city_name', 'country_name').order_by('name')
        self.fields['venue'].required = False
        self.fields['category'].queryset = Category.objects.all().order_by('name')
        self.fields['category'].required = False
        self.fields['match_name'].required = True
        for field in self.fields.values():
            if 'class' not in field.widget.attrs:
                field.widget.attrs['class'] = 'input'

    def clean_price_start_from(self):
        return self.cleaned_data.get('price_start_from') or 0

    def save(self, commit=True):
        event = super().save(commit=False)
        if event._state.adding and not event.pk:
            event.event_id = _new_custom_event_id()
        event.catalog_locked = True
        self.link_participants(event)
        apply_event_denormalized_fields(event)
        if not event.category_name and str(event.performer_a_id).startswith('custom-artist-'):
            event.category_name = 'Concerts'
        if event.match_date and not event.match_time:
            event.match_time = timezone.localtime(event.match_date).strftime('%H:%M')
        if commit:
            event.save()
        return event


class NullBooleanRadio(forms.RadioSelect):
    """Yes / no / unset as three radio options ('true' / 'false' / 'unknown', as NullBooleanSelect)."""

    def format_value(self, value):
        return [{True: 'true', False: 'false', 'true': 'true', 'false': 'false',
                 'True': 'true', 'False': 'false'}.get(value, 'unknown')]


class EventCatalogEditForm(ImageUploadFormMixin, EventParticipants):
    """Catalog fields shown on cards/search/API — edits are protected from sync."""

    cms_image_upload_fields = ('team_image_a', 'team_image_b', 'stadium_image', 'bg_image')

    class Meta:
        model = Event
        fields = (
            'match_name',
            'match_date',
            'match_time',
            'event_date_formatted',
            'performer_a', 'performer_b',
            'team_name_a',
            'team_name_b',
            'team_image_a',
            'team_image_b',
            'stadium_name',
            'stadium_image',
            'bg_image',
            'city_name',
            'country_name',
            'tournament_name',
            'parent_category_name',
            'category_name',
            'price_start_from',
            'price_with_symbol',
            'currency',
            'catalog_locked',
            'checkout_attendees', 'organizer_name', 'organizer_url', 'ticket_sale_start',
        )
        widgets = {
            'ticket_sale_start': forms.DateTimeInput(attrs={'type': 'datetime-local', 'step': 1}, format='%Y-%m-%dT%H:%M:%S'),
            'match_date': forms.DateTimeInput(attrs={'type': 'datetime-local'}, format='%Y-%m-%dT%H:%M'),
            'team_image_a': forms.URLInput(attrs={'placeholder': 'https://…'}),
            'team_image_b': forms.URLInput(attrs={'placeholder': 'https://…'}),
            'stadium_image': forms.URLInput(attrs={'placeholder': 'https://…'}),
            'bg_image': forms.URLInput(attrs={'placeholder': 'https://…'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'checkout_attendees' in self.fields:
            tournament = self.instance.tournament if self.instance.pk and self.instance.tournament_id else None
            inherited = 'on' if tournament and tournament.checkout_attendees else 'off'
            self.fields['checkout_attendees'] = forms.NullBooleanField(
                required=False,
                label='Attendee details at checkout',
                widget=NullBooleanRadio(choices=(
                    ('unknown', f'As the tournament ({inherited})'),
                    ('true', 'Always ask'),
                    ('false', 'Never ask'),
                )),
                help_text='When asked, buyers fill in the details SeatsBrokers lists (e.g. date of birth) before paying.',
            )
        for name in self.cms_image_upload_fields:
            if name in self.fields:
                self.fields[name].help_text = (
                    'Paste a URL or use Upload below. Uploads are stored in S3 and saved as a media library record.'
                )
        self.fields['event_date_formatted'].label = 'Date label (site display)'
        self.fields['event_date_formatted'].help_text = (
            'Shown on event cards and search. Leave blank when changing match date to auto-fill.'
        )
        if 'bg_image' in self.fields:
            self.fields['bg_image'].label = 'Card background image'
            self.fields['bg_image'].help_text = (
                'Background on event cards site-wide. Foreground image stays stadium/team image_url on CMS cards.'
            )
        if self.instance.pk and self.instance.pk.startswith('custom-'):
            self.fields['catalog_locked'].disabled = True
            self.initial['catalog_locked'] = True
        self.fields['catalog_locked'].label = 'Lock from sync'
        self.fields['catalog_locked'].help_text = (
            'When enabled, SeatsBrokers sync will not overwrite this event. '
            'Turned on automatically when you save catalog changes.'
        )
        for field in self.fields.values():
            if 'class' not in field.widget.attrs:
                field.widget.attrs['class'] = 'input'

    def save(self, commit=True):
        event = super().save(commit=False)
        self.link_participants(event)
        if event.pk.startswith("custom-"):
            event.catalog_locked = True
        # Catalog fields the sync would overwrite (the attendee switch isn't synced: no lock needed).
        editable = [name for name in self.Meta.fields if name not in (
            'catalog_locked', 'checkout_attendees', 'organizer_name', 'organizer_url', 'ticket_sale_start')]
        if any(name in self.changed_data for name in editable):
            event.catalog_locked = True
        for upload_key in (
            'team_image_a_upload',
            'team_image_b_upload',
            'stadium_image_upload',
            'bg_image_upload',
        ):
            if self.files.get(upload_key):
                event.catalog_locked = True
                break
        apply_event_denormalized_fields(event)
        if 'match_date' in self.changed_data and 'event_date_formatted' not in self.changed_data:
            if event.match_date:
                dt = event.match_date
                if timezone.is_aware(dt):
                    dt = timezone.localtime(dt)
                event.event_date_formatted = formats.date_format(dt, 'SHORT_DATETIME_FORMAT')
        if commit:
            event.save()
        return event


class _CatalogImageForm(ImageUploadFormMixin, forms.ModelForm):
    """URL field plus file upload. The file is stored in S3 and a media row is created."""

    cms_image_upload_fields = ('image',)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'input')
        if 'image' in self.fields:
            self.fields['image'].help_text = (
                'Paste a URL, or upload a file. Uploads are saved to S3 and a media record is created.'
            )
            self.fields['image'].required = False

    def save(self, commit=True):
        obj = super().save(commit=False)
        if self.files.get('image_upload') or 'image' in self.changed_data:
            obj.image_locked = True
        if commit:
            obj.save()
        return obj


class VenueForm(_CatalogImageForm):
    cms_image_upload_fields = ('image', 'bg_image', 'banner_image')

    class Meta:
        model = Venue
        fields = ('name', 'image', 'bg_image', 'banner_image', 'address', 'city_name', 'country_name', 'country_code', 'postal_code', 'timezone', 'latitude', 'longitude', 'capacity', 'image_locked')
        widgets = {'address': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Street, building, postcode…'})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'bg_image' in self.fields:
            self.fields['bg_image'].label = 'Card background image'
            self.fields['bg_image'].help_text = (
                'Wide background on venue cards. Upload a file or paste a URL. '
                'The image field stays the venue photo/logo.'
            )
            self.fields['bg_image'].required = False
            self.fields['bg_image'].widget.attrs.setdefault('placeholder', 'https://…')
        self.fields['banner_image'].help_text = (
            'Wide photo at the top of the English and Arabic venue pages. '
            'Clear this field to use the card background or a gallery photo.'
        )
        self.fields['banner_image_upload'].help_text = 'Use a wide stadium photo, ideally 1920 × 600 pixels. Keep the subject centred.'
        self.fields['image_locked'].label = 'Lock image (ignore sync)'
        self.fields['image_locked'].help_text = (
            'When enabled, SeatsBrokers sync will not overwrite the image. Set automatically when you upload.'
        )


class CityForm(_CatalogImageForm):
    class Meta:
        model = City
        fields = ('name', 'slug', 'subtitle', 'body', 'image', 'is_published', 'sort_order', 'image_locked')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['slug'].required = False
        self.fields['image_locked'].label = 'Lock image'

    def save(self, commit=True):
        city = super().save(commit=False)
        if not (city.slug or '').strip():
            city.slug = _unique_catalog_slug(City, city.name, city.pk)
        if commit:
            city.save()
        return city


class CountryForm(_CatalogImageForm):
    class Meta:
        model = Country
        fields = ('name', 'slug', 'body', 'image', 'is_published', 'sort_order', 'image_locked')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['slug'].required = False
        self.fields['image_locked'].label = 'Lock image'

    def save(self, commit=True):
        country = super().save(commit=False)
        if not (country.slug or '').strip():
            country.slug = _unique_catalog_slug(Country, country.name, country.pk)
        if commit:
            country.save()
        return country


class PerformerForm(_CatalogImageForm):
    show_in_sitemap = forms.BooleanField(required=False, label='Show in sitemap',
        help_text='Publishes the linked performer page and enables search indexing and sitemap inclusion. Save to apply.')
    cms_image_upload_fields = ('image', 'bg_image')

    class Meta:
        model = Performer
        fields = ('name', 'image', 'bg_image', 'storefront_href', 'schema_type', 'categories', 'name_locked', 'image_locked')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from cms.models import SitePage
        from cms.seo import page_config
        self.sitemap_pages = list(SitePage.objects.filter(
            Q(extra__catalog_id=str(self.instance.pk)) | Q(extra__entity_id=str(self.instance.pk)),
            extra__entity_kind__in=['artist', 'team'])) if self.instance.pk else []
        self.fields['show_in_sitemap'].initial = any(page.is_published and page_config(page)['include_in_sitemap']
            and page_config(page)['index'] for page in self.sitemap_pages)
        if 'bg_image' in self.fields:
            self.fields['bg_image'].label = 'Card background image'
            self.fields['bg_image'].help_text = (
                'Wide background on team/club cards in CMS. Logo stays in the image field.'
            )
        if 'storefront_href' in self.fields:
            self.fields['storefront_href'].label = 'Storefront URL path'
            self.fields['storefront_href'].help_text = (
                'Canonical link for this team everywhere in CMS APIs, e.g. /arsenal'
            )
            self.fields['storefront_href'].widget.attrs.setdefault('placeholder', '/team-slug')
        self.fields['name_locked'].label = 'Lock name (ignore sync)'
        self.fields['image_locked'].label = 'Lock image (ignore sync)'
        self.fields['name_locked'].help_text = (
            'When enabled, SeatsBrokers sync will not overwrite the display name.'
        )
        self.fields['image_locked'].help_text = (
            'When enabled, SeatsBrokers sync will not overwrite the image URL.'
        )

    def save(self, commit=True):
        performer = super().save(commit=False)
        if 'name' in self.changed_data:
            performer.name_locked = True
        if commit:
            # A sitemap/category-only edit must not trigger catalogue metadata regeneration.
            if performer._state.adding or any(field not in ('show_in_sitemap', 'categories') for field in self.changed_data):
                performer.save()
            self._save_m2m()
            if 'show_in_sitemap' in self.changed_data:
                from cms.pages.factory import ensure_artist_entity_page, ensure_team_entity_page
                from cms.pages.catalogs.music import _performer_slug
                enabled = self.cleaned_data['show_in_sitemap']
                pages = self.sitemap_pages
                if enabled and not pages:
                    factory = ensure_team_entity_page if performer.schema_type == 'sports_team' else ensure_artist_entity_page
                    pages = [factory(performer.pk, performer.name, slug=_performer_slug(performer), image_url=performer.image or '')]
                for page in pages:
                    extra = dict(page.extra or {})
                    seo = dict(extra.get('seo') or {})
                    seo['include_in_sitemap'] = enabled
                    if enabled:
                        seo['index'] = True
                        page.is_published = True
                    extra['seo'] = seo
                    page.extra = extra
                    page.save(update_fields=['extra', 'is_published', 'updated_at'])
        return performer


class ManualPerformerForm(PerformerForm):
    kind = forms.ChoiceField(label='Catalogue type', choices=[
        ('artist', 'Artist or band'), ('team', 'Sports team'), ('performer', 'Other performer'),
    ], help_text='Artists and other performers appear in the artist directory. Teams appear in the club directory.')
    field_order = ['kind', 'name', 'schema_type', 'categories']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for key in ('name_locked', 'image_locked', 'storefront_href'):
            self.fields.pop(key)
        self.fields['name'].required = True
        self.fields['bg_image'].help_text = 'Wide photo for storefront cards. The main image is used for the profile.'
        self.fields['schema_type'].help_text = 'Optional. Choose Person for a solo artist or Music group for a band.'
        if self.instance.pk:
            self.initial['kind'] = self.instance.pk.split('-')[1]
            self.fields['kind'].disabled = True

    def clean_name(self):
        from storefront.guides import route_slug
        from storefront.models import GuideEntry
        name = self.cleaned_data['name']
        slug = route_slug(name)
        if not slug:
            raise forms.ValidationError('Include a name that can be used in an English URL.')
        if (Performer.objects.filter(name__iexact=name).exclude(pk=self.instance.pk).exists()
                or GuideEntry.objects.filter(path__in=['artists/' + slug, 'clubs/' + slug])
                .exclude(source_id=self.instance.pk).exists()):
            raise forms.ValidationError('This name or URL is already used. Choose a distinct name.')
        return name

    def save(self, commit=True):
        from storefront.guides import save_manual_guide
        kind = self.cleaned_data['kind']
        if not self.instance.pk:
            self.instance.pk = f'custom-{kind}-{uuid.uuid4().hex}'
        self.instance.name_locked = self.instance.image_locked = True
        if kind == 'team':
            self.instance.schema_type = 'sports_team'
        elif not self.instance.schema_type:
            self.instance.schema_type = 'person' if kind == 'artist' else 'other'
        performer = super().save(commit=commit)
        if commit:
            save_manual_guide(performer)
        return performer


class StorefrontUserForm(forms.ModelForm):
    """Frontend customers (signup / login API)."""

    password = forms.CharField(required=False, widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ('email', 'name', 'is_active', 'password')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['password'].required = False
        if self.instance.pk:
            self.fields['password'].initial = ''
        for field in self.fields.values():
            field.widget.attrs['class'] = 'input'

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.ROLE_USER
        raw = self.cleaned_data.get('password')
        if raw:
            user.set_password(raw)
        if commit:
            user.save()
        return user


class BackendUserForm(forms.ModelForm):
    """Dashboard staff with role-scoped access."""

    password = forms.CharField(required=False, widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ('email', 'name', 'role', 'is_active', 'password')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['role'].choices = [
            (User.ROLE_ADMIN, 'Admin'),
            (User.ROLE_MARKETING, 'Marketing'),
            (User.ROLE_SUPPORT, 'Customer Support'),
        ]
        self.fields['password'].required = not self.instance.pk
        if self.instance.pk:
            self.fields['password'].required = False
            self.fields['password'].initial = ''
        for field in self.fields.values():
            field.widget.attrs['class'] = 'input'

    def clean_role(self):
        role = self.cleaned_data.get('role')
        if role not in User.BACKEND_ROLES:
            raise forms.ValidationError('Choose Admin, Marketing or Customer Support.')
        return role

    def clean_password(self):
        raw = self.cleaned_data.get('password') or ''
        if not self.instance.pk and not raw.strip():
            raise forms.ValidationError('Password is required for new backend users.')
        return raw

    def save(self, commit=True):
        user = super().save(commit=False)
        raw = self.cleaned_data.get('password')
        if raw:
            user.set_password(raw)
        if commit:
            user.save()
        return user

    def clean(self):
        cleaned = super().clean()
        role = cleaned.get('role')
        is_active = cleaned.get('is_active')
        editor = getattr(self, 'editor', None)
        instance = self.instance
        if editor and instance.pk and editor.pk == instance.pk:
            if role != User.ROLE_ADMIN:
                raise forms.ValidationError('You cannot change your own admin role.')
            if is_active is False:
                raise forms.ValidationError('You cannot deactivate your own account.')
        if instance.pk and role != User.ROLE_ADMIN and instance.role == User.ROLE_ADMIN:
            other_admins = User.objects.filter(role=User.ROLE_ADMIN, is_active=True).exclude(pk=instance.pk)
            if not other_admins.exists():
                raise forms.ValidationError('At least one active admin account is required.')
        return cleaned


# Backwards-compatible alias for imports
AdminUserForm = StorefrontUserForm
