"""Public attribution for licensed images published through the CMS."""
import json
from django.http import JsonResponse
from django.views.decorators.http import require_safe
from cms.models import CmsMediaAsset


@require_safe
def image_credits(request):
    rows = []
    for asset in CmsMediaAsset.objects.filter(library_path__startswith='catalog-artwork/').exclude(rights=''):
        try:
            credit = json.loads(asset.rights)
        except (ValueError, TypeError):
            continue
        rows.append({**credit, 'image': asset.public_url, 'changes': asset.caption})
    return JsonResponse({'data': rows})
