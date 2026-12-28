from django.shortcuts import render
from django.views.decorators.cache import never_cache

from api.models import ContactEnquiry, TicketRequest
from dashboard.auth import admin_only_required
from dashboard.query import apply_search, paginate, querystring
from dashboard.views import _base_context


def _submissions(request, rows, fields, template, title, active):
    term = request.GET.get('q', '').strip()
    rows = rows.filter(pk=term) if term.isdigit() else apply_search(rows, request, fields)
    page = paginate(request, rows.order_by('-created_at', '-pk'), per_page=25)
    return render(request, template, _base_context(request, title=title, active=active, workspace=True,
        page_obj=page, querystring=querystring(request), search=request.GET.get('q', '')))


@never_cache
@admin_only_required
def contact_enquiries(request):
    return _submissions(request, ContactEnquiry.objects.all(),
                        ['first_name', 'last_name', 'email', 'phone', 'country', 'message'],
                        'dashboard/contact_enquiries.html', 'Contact enquiries', 'contact-enquiries')


@never_cache
@admin_only_required
def ticket_requests(request):
    return _submissions(request, TicketRequest.objects.all(),
                        ['full_name', 'email', 'phone', 'event_name', 'venue', 'message'],
                        'dashboard/ticket_requests.html', 'Ticket requests', 'ticket-requests')
