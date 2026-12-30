from .waitlist import waitlist
from .crawl import crawl_manifest
from django.urls import path
from .event_pages import event_page
from .views import snapshot
from .navigation import navigation
from .image_credits import image_credits
from .breadcrumbs import page_breadcrumbs
from .club_images import club_backgrounds
from .tournaments import tournament_content
from .venue_guides import venue_guide
from .destinations import destinations
from .company import company_content, epl_pages, interface_copy
from .competition_copy import competition_copy
from .blog import blog
from .seo import storefront_seo

urlpatterns = [
    path("destinations/<slug:lang>/", destinations),
    path("interface-copy/", interface_copy),
    path("epl-pages/<slug:lang>/", epl_pages),
    path('waitlist/', waitlist),
    path("crawl/", crawl_manifest),
    path('venue-guides/<slug:slug>/', venue_guide, name='storefront-venue-guide'),
    path('blog/', blog, name='storefront-blog'),
    path('blog/<slug:slug>/', blog, name='storefront-blog-post'),
    path('seo/', storefront_seo, name='storefront-seo'),
    path('breadcrumbs/', page_breadcrumbs, name='storefront-breadcrumbs'),
    path('competition-copy/<slug:slug>/', competition_copy),
    path('company/<slug:slug>/', company_content, name='storefront-company'),
    path('image-credits/', image_credits, name='storefront-image-credits'),
    path('navigation/', navigation, name='storefront-navigation'),
    path('club-backgrounds/', club_backgrounds, name='storefront-club-backgrounds'),
    path('clubs/<path:slug>/', tournament_content, {'kind': 'clubs'}, name='storefront-club-content'),
    path('tournaments/<path:slug>/', tournament_content, name='storefront-tournament'),
    path('layout/', snapshot, {'page': 'layout'}, name='storefront-layout'),
    path('pages/home/', snapshot, {'page': 'home'}, name='storefront-home'),
    path('events/<str:slug>/', event_page, name='storefront-event-page'),
]
