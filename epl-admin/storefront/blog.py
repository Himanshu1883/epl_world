"""Published blog content for the storefront, using the CMS archive and translations."""
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from cms.blog_posts import paginated_blog_posts_payload, serialize_blog_post, serialize_blog_post_detail
from django.db.models.functions import Coalesce, TruncDate
from cms.models import BlogPost
from .public_slugs import public_slugs
from .blog_display import prepare_article


@api_view(['GET'])
@permission_classes([AllowAny])
def blog(request, slug=None):
    published = BlogPost.objects.filter(is_published=True)
    names = public_slugs(list(published.order_by('pk').values_list('slug', flat=True)))
    if slug is None and request.query_params.get('latest') == '4':
        # The homepage follows publication dates independently of archive pins.
        latest = published.order_by(
            Coalesce('published_at', TruncDate('created_at')).desc(), '-created_at', 'pk'
        )[:4]
        data = {'posts': [serialize_blog_post(post, request) for post in latest]}
    elif slug is None:
        data = paginated_blog_posts_payload(request, storefront=True)
    else:
        original = {public: key for key, public in names.items()}.get(slug, slug)
        post = published.filter(slug=original).first()
        if post is None:
            raise NotFound()
        data = serialize_blog_post_detail(post, request)
        prepare_article(data)
    for card in [data, data.get('featured'), *data.get('posts', []), *data.get('related', [])]:
        if card and card.get('slug') in names:
            original = card['slug']
            card['slug'] = names[original]
            if card.get('href') == '/blog/' + original:
                card['href'] = '/blog/' + card['slug']
    return Response({'data': data})
