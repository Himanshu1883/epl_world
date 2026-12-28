"""Arabic copy for approved competition hubs without a CMS tournament page."""
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from cms.arabic_competition_guides import arabic_competition_guides


@api_view(['GET'])
@permission_classes([AllowAny])
def competition_copy(request, slug):
    html = arabic_competition_guides().get(slug)
    if not html:
        raise NotFound()
    return Response({'html': html})
