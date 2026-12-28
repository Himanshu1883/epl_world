"""Current club card backgrounds, independent of imported CMS artwork."""
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from api.models import Performer, Tournament
from cms.supplier_media import hosted_supplier_image
from cms.pages.entity_storefront_href import resolve_team_storefront_href
from .models import GuideEntry
from .routing import local_path


@api_view(['GET'])
@permission_classes([AllowAny])
def club_backgrounds(request):
    backgrounds = {}
    performers = Performer.objects.exclude(bg_image='').only('performer_id', 'name', 'bg_image', 'storefront_href').in_bulk()
    for guide in GuideEntry.objects.filter(kind='clubs', source_id__in=performers):
        performer = performers[guide.source_id]
        image = performer.bg_image
        backgrounds[guide.path] = image
        href = local_path(resolve_team_storefront_href(team_id=performer.pk, team_name=performer.name))
        if href:
            backgrounds[href] = image
    logos = dict(Tournament.objects.exclude(tournament_image='').values_list('pk', 'tournament_image'))
    crests = {path: hosted_supplier_image(logos[source_id]) for path, source_id in
              GuideEntry.objects.filter(kind='competitions', source_id__in=logos).values_list('path', 'source_id')
              if not logos[source_id].endswith('/')}
    return Response({'data': backgrounds, 'crests': crests}, headers={'Cache-Control': 'no-store'})
