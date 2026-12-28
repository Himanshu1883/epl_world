# EPL World backend

Django / Django REST Framework backend with catalog, CMS, checkout, seller listings,
notifications, and the existing API flows. The original source project is unchanged.

## Database

This project loads `.env` from its root. The local MySQL connection uses database
`eplworld` on `127.0.0.1:3306`. Credentials stay in the ignored `.env` file.
The source schema was copied without business records. Django migration history was
preserved, and Django generates content types and permissions during migration.

## Run locally

```sh
source .venv/bin/activate
python manage.py check
python manage.py migrate
python manage.py create_admin --email you@example.com --password YOUR_PASSWORD
python manage.py runserver 127.0.0.1:8018
```

Admin: `/admin/`. Health: `/api/health/`.
Protected API requests require the `x-api-key` value configured in `.env`.
For a fresh Python environment, run `python3 -m venv .venv` then
`.venv/bin/python -m pip install -r requirements.txt`.

## Project layout

- `api/`: catalog, customer accounts, API endpoints, and supplier services.
- `cms/`: pages, content, translations, and shared CMS helpers.
- `dashboard/`: administration interface.
- `checkout/`: carts, bookings, payments, and fulfilment.
- `listings/`: seller listings.
- `notifications/`: email templates and delivery.
- `config/`: Django configuration and routes.
- Each app's `migrations/`: required database schema history.

Test suites, standalone seed commands, unused seed files, old reports, scripts, and
Postman exports have been removed. Required helpers under `cms/content/`, translation
resources, and default assets remain because runtime features use them. Those helpers
still contain inherited content defaults; site-specific content needs configuration.

Payment, supplier booking, live email, S3, and automatic catalog syncing are disabled
locally until EPL World integrations are configured. Emails use the console backend.

## Deployment

`Dockerfile` and `docker-compose.yml` provide an optional separate MySQL environment.
Compose uses its own `eplworld` database on host port 48331; it does not use the
existing host database on port 3306. Legacy systemd, nginx, and cron deployment configurations have been removed.
Configure production hosting separately; never copy the source site's live credentials.

### Backend release and save-triggered storefront publication

Successful admin saves publish the current homepage/layout snapshots and invalidate
frontend cache tags after the database commit, once per admin request. Bulk saves
are batched. Failed publication preserves the last good snapshot and shows an
admin warning; saving again retries. No systemd installation or sudo is required
for this content-save flow. The signed revalidation URL, matching secret, and
shared Redis configuration must still be configured in both applications.

After pulling a backend release, run as the application owner:

```sh
bash deploy/release.sh
```

This installs dependencies, applies migrations, collects static assets, and installs
a checkout-local Git post-merge hook. After its one-time setup, subsequent
`git pull --ff-only origin himanshu` updates run those release steps automatically.
An already-up-to-date pull does not redeploy. Custom hooks are preserved; setup
stops rather than replacing them. A failed release does not roll back the Git
update; fix the error and rerun the script. `TIXTRANSFER_SKIP_RELEASE=1` skips the
hook for an emergency code-only pull. Reload the existing web process separately.

The optional `storefront_worker` remains available for timed catalogue refreshes
and retry processing, but admin saves do not require it. `release.sh` no longer
installs or restarts a system service and does not invoke sudo.

### Database venue guides

Import the committed venue content packs into the existing CMS tables:

```sh
python manage.py seed_venue_guides             # preview, no writes
python manage.py seed_venue_guides --apply     # import English and Arabic guides
```

To seed the English and Arabic city guides and enrich the venue guides together:

```sh
python manage.py seed_city_guides --include-venues --apply
```

Omit `--apply` to preview both seeds. Existing translations gain missing visitor
notes, including the local walk, transport, accommodation and dining advice. A saved edit,
including a deliberately empty field, takes precedence. Hidden sections are skipped.
City sections are keyed by the public city guide and language. Editors can change each section's body and `extra.guide`
in the CMS. The page API supplies scheduled event counts and linked venue photos
at read time.

Use `--venue-id ID` (repeatable) to limit the import. Existing guide sections and
unpublished pages are preserved; reruns do not overwrite administrator edits.
The command does not scrape external sites, contact the supplier, or upload images.
It retains the existing S3 URLs and photo attributions. Guides use `SitePage` and
`PageSection`, so no new migration is required. Each localized guide has its
summary in the section body and structured facts, sections, maps and gallery in
`extra.guide`. Seeded venues are served from the database; unseeded venues retain
the prior file fallback until imported. Publication/cache invalidation runs once
after the import. Reload the backend web process after deploying the reader code.

## Frontend

The Next.js and Tailwind storefront lives in `../eplworld/`. With Django running
on port 8018, install and run the frontend in a second terminal.

```sh
cd ../eplworld
npm ci
npm run dev
```

Open http://127.0.0.1:3330. Optional settings in `eplworld/.env.local` can
override `DJANGO_API_URL` or set a server-side `DJANGO_API_KEY` for a
protected backend. Set `EPLWORLD_SELLER_TERMS_URL` to the published seller
terms to open seller applications.

The storefront defaults to Arabic at `/ar`, with English at `/en`. It reads
competitions, clubs, fixtures and inventory from Django. Configure the contact terms
URL (`EPLWORLD_CONTACT_TERMS_URL`) before enabling contact submissions. Payment
checkout requires a separate launch configuration.

## Supplier API setup

Open `/admin/config/` (Settings → API & sync) with a backend administrator account.
Paste the SeatsBrokers-compatible base URL and API key, then choose **Save & sync**.
Credentials are encrypted in `api_connections`; sync runs and progress are stored in
`catalog_sync_runs`. A blank key field preserves the stored key. Sync updates catalog
records by provider ID without clearing existing data.

Manual sync starts a one-shot worker. For scheduled daily sync, supervise
`python manage.py catalog_sync_worker` continuously. Keep Django's `SECRET_KEY`
stable so stored credentials remain decryptable. The configured local provider is
the SeatsBrokers sandbox.

### Storefront URLs

Arabic and English use the EPL World public routes, including
`/ar/premier-league-tickets`, `/ar/arsenal-tickets`, `/ar/tournament-tickets`,
`/ar/top-teams-tickets`, `/ar/advance-search`, `/ar/faq`, and `/ar/trackorder`.
Descriptive fixture URLs use a flat tournament-and-match slug. A link may include
an event identifier to disambiguate repeated fixtures.

### Bilingual tournament pages

The frontend's `app/tournament-template.tsx` renders `/en/<tournament-slug>` and
`/ar/<tournament-slug>` with hero breadcrumbs, 20-event batches, a Show more button,
team rosters and CMS editorial sections. Arabic pages use RTL layout. The next event
batch is prefetched, but is displayed only after a click. Live events remain catalog-backed.

`cms/content/tixtransfer_tournaments.json` contains the public English/Arabic source
export, source URLs, article hashes and missing-content report. It covers 105 of 106
discovered tournament URLs (the boxing Summer Games URL returns 404). Both locales'
titles, metadata and team rosters are captured where supplied. Only 7 English and 4
Arabic source pages contain long editorial articles; absent text is not fabricated.
On Arabic pages an English-only article is explicitly labeled as English.

Run from the backend project on the target server, using its existing environment:

```bash
python manage.py import_tournament_content                 # read-only preview
python manage.py import_tournament_content --apply         # import matched tournaments
```

No migration is required. The importer uses existing `SitePage`, `PageSection`,
`SectionItem` and `LocaleString` tables. It does not create catalog tournaments,
events or credentials. Unmatched slugs are reported and skipped. An optional
`--mapping /path/to/mapping.json` accepts `{ "source-slug": "existing-tournament-id" }`.
Use repeated `--slug` options to limit the import. Previously imported pages are
preserved; `--overwrite` explicitly replaces imported content. Review dated source
copy before publication; scraping does not update season facts.

Edit imported pages under `/admin/tournament-pages/`: Hero, Upcoming events,
Reference teams (cards), and Reference article. Existing Arabic editors control
translated fields. Custom breadcrumbs use the existing Content & SEO breadcrumb editor.

Refresh the export with `python scripts/scrape_tournament_content.py` (sequential,
rate-limited public HTTP requests). Run isolated importer/sanitizer checks with
`.venv/bin/python tests/test_tournament_import.py`; they use an in-memory SQLite
database, never the configured database.
