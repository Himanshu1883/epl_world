# Agent instructions — Tixtransfer backend

This is a Django 5 / DRF backend. Humans read [README.md](README.md). Follow this file so you reuse code instead of copying it.

## Non-negotiables

1. **Read existing helpers before writing new ones.** If a function already exists, call it.
2. **Do not duplicate models, serializers, filters, or templates.** Extend `api/`, `cms/`, or `dashboard/` in place.
3. **Do not re-sync or re-seed as a “fix”** unless the user asked. Catalog sync is slow and CMS seed overwrites keyed records.
4. **Do not commit `.env` or secrets.** Never print API tokens.
5. **Do not add `mysqlclient`.** Use PyMySQL (`config/__init__.py` installs it as MySQLdb).
6. **Do not use Django admin** (`/django-admin/`) for product features. Use `/admin/` (`dashboard`).
7. **Do not fire parallel SeatsBrokers `/api/events` requests.** The sandbox drops concurrent GETs (0-byte hang). Sequential pages only.
8. Keep UI copy small: Poppins, no bold headings, tight padding. Match `dashboard/templates/dashboard/base.html`.

## Where new work goes

| Need | Put it here |
|------|-------------|
| Catalog tables / SeatsBrokers | `api/models.py`, `api/services/` |
| Public catalog HTTP | `api/views/`, `api/serializers/`, `api/filters/`, `api/urls.py` |
| Topbar / homepage CMS | `cms/models.py`, `cms/services.py`, `cms/views.py` |
| Admin screens | `dashboard/views.py` or `dashboard/cms_views.py`, `dashboard/templates/` |
| Shared list filters | `dashboard/query.py`, `dashboard/filters.py` |
| Ordered CMS rows | `cms/ordering.py` (`move_ordered`, `next_sort_order`) |
| Unique slugs | `cms/slugs.py` (`unique_slug`) |
| Settings / env | `config/settings.py`, `.env.example` |

## Reuse map (do not rewrite)

- **List + search + paginate:** `dashboard.query` (`apply_search`, `apply_exact`, `paginate`, `list_context`) and `dashboard.filters`.
- **Admin auth:** `@admin_required`, `_base_context` in `dashboard/views.py`.
- **Breadcrumbs:** add a branch in `dashboard/breadcrumbs.py`; do not hardcode crumbs in templates.
- **CMS public JSON:** `cms.services.serialize_page` / `serialize_menu`. Views only wrap `{ "data": payload }`.
- **Catalog upsert:** `update_or_create` on PKs (`event_id`, `tournament_id`, …). No `bulk_create(..., unique_fields=)` — MySQL/PyMySQL rejects it.
- **Forms:** `dashboard/cms_forms.py` / `dashboard/forms.py` — `_style()` + `JSONExtraMixin` for JSON `extra`.
- **Templates:** extend `dashboard/base.html`; filters via `includes/filters.html`; pager via `includes/pager.html`.

## API contracts

Catalog lists: `{ data, meta, links }` (`api/pagination.py`).  
CMS: `{ data: page }` with `menus[].items[].children` or `sections[].items`.  
Errors: `api/exceptions.py` envelope. Do not invent a second error shape.

## Sync

`python manage.py sync_seatsbrokers [--events-only] [--start-page N]`

Sandbox events: ~10 per page, `per_page` ignored, ~30s/page. Upsert only. Log each page. Write to DB as pages arrive.

## Content helpers

Standalone seed commands and test suites have been removed. `cms/content/` contains shared
helpers still used by runtime pages and catalog processing; do not delete these blindly.
Preserve migrations and never point this project at the original database.

## Style

- Python 3.12+ typing as used in `cms/` (`from __future__ import annotations`).
- FBV + `@admin_required` to match `dashboard/views.py` (do not introduce a second CBVs stack for admin).
- Small diffs. No drive-by refactors. No new markdown unless asked (except when documenting APIs the user requested).
