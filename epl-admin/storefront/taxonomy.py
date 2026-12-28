"""Group performers by reviewed identity and catalog relationships."""
from django.db.models import Q
from api.models import Event, Performer


def music_events_q():
    return (Q(category__name__iregex='music|concert') | Q(category__parent__name__iregex='music|concert') |
        Q(tournament__category__name__iregex='music|concert') | Q(tournament__category__parent__name__iregex='music|concert') |
        Q(subcategory_name__iregex='music|concert') | Q(category_name__iregex='music|concert') | Q(parent_category_name__iregex='music|concert'))


def football_events_q():
    return (Q(category__name__iexact='Football') | Q(tournament__category__name__iexact='Football') |
        Q(category_name__iexact='Football') | Q(subcategory_name__iexact='Football'))


def other_sports_q():
    sports = (Q(category__parent__name__iexact='Sports') | Q(category__name__iexact='Sports') |
        Q(parent_category_name__iexact='Sports') | Q(tournament__category__parent__name__iexact='Sports'))
    return sports & ~football_events_q() & ~music_events_q()


COMEDY_CATEGORIES = frozenset({'comedy', 'stand-up comedy', 'stand up comedy'})


def comedy_performer_ids():
    """Keep performer guides stable when a sync only tags the shows."""
    categories = Q()
    for name in COMEDY_CATEGORIES:
        categories |= (Q(category_name__iexact=name) | Q(parent_category_name__iexact=name)
                       | Q(subcategory_name__iexact=name) | Q(category__name__iexact=name)
                       | Q(category__parent__name__iexact=name))
    rows = Event.objects.filter(categories).values_list(
        'performer_a_id', 'performer_b_id', 'team_id_a', 'team_id_b')
    return {str(value) for row in rows for value in row if value}


def performer_groups():
    groups = {'clubs': [], 'artists': []}
    comedy_ids = comedy_performer_ids()
    music_ids, football_ids = set(), set()
    for predicate, identities in ((music_events_q(), music_ids), (football_events_q(), football_ids)):
        for row in Event.objects.filter(predicate).values_list('performer_a_id', 'performer_b_id', 'team_id_a', 'team_id_b'):
            identities.update(str(value) for value in row if value)
    for performer in Performer.objects.prefetch_related('categories__parent').order_by('name', 'pk'):
        if performer.name.strip().casefold() in {'coldplay', 'john mayer', 'mariah carey', 'ricky martin'}:
            groups['artists'].append(performer)
            continue
        if performer.pk.startswith(('custom-artist-', 'custom-performer-', 'custom-team-')):
            groups['clubs' if performer.pk.startswith('custom-team-') else 'artists'].append(performer)
            continue
        names = {category.name.casefold() for category in performer.categories.all()}
        names.update(category.parent.name.casefold() for category in performer.categories.all() if category.parent_id)
        musical = bool(names & {'music', 'concerts', 'concert'}) or performer.pk in music_ids
        football = 'football' in names or performer.pk in football_ids
        comedy = (bool(names & COMEDY_CATEGORIES) or performer.pk in comedy_ids) and performer.schema_type != 'sports_team'
        if musical or comedy or performer.schema_type == 'music_group' or (performer.schema_type == 'person' and not names and performer.pk not in football_ids):
            groups['artists'].append(performer)
        elif football or (performer.schema_type == 'sports_team' and not names):
            groups['clubs'].append(performer)
    return groups
