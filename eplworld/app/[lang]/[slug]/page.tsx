import { cache } from "react";
import { notFound, redirect } from "next/navigation";
import { django } from "@/lib/django";
import { readCatalogItem, type CatalogQuery } from "@/lib/catalog-server";
import { fixtureName, eventSlug, type Club, type Competition, type Fixture } from "@/lib/catalog";
import { localize, localizedPath, type Locale } from "@/lib/locale";
import { CatalogHeading, FixtureExplorer } from "../catalog-components";
import MatchDetails from "../match-details";

type Query = CatalogQuery & { event?: string };
type PageProps = { params: Promise<{ lang: Locale; slug: string }>; searchParams: Promise<Query> };

const lookup = cache(async (slug: string, lang: Locale, event?: string) => {
  if (event && /^[a-zA-Z0-9_-]{1,160}$/.test(event)) {
    const fixture = await readCatalogItem<Fixture>("events", event, lang);
    if (fixture && eventSlug(fixture) === slug) return { kind: "event" as const, fixture };
  }

  const response = await django(`/api/public/resolve/?${new URLSearchParams({ path: slug, lang })}`);
  if (response.ok) {
    const route = await response.json();
    if (route.kind === "event" && typeof route.target === "string") {
      const fixture = await readCatalogItem<Fixture>("events", route.target, lang);
      if (fixture) return { kind: "event" as const, fixture };
    }
  }

  const [competition, club] = await Promise.all([
    readCatalogItem<Competition>("tournaments", slug, lang),
    readCatalogItem<Club>("performers", slug, lang, "&lookup=slug&kind=football-clubs"),
  ]);
  if (competition) return { kind: "competition" as const, competition };
  if (club) return { kind: "club" as const, club };
  return null;
});

export async function generateMetadata({ params, searchParams }: PageProps) {
  const { lang, slug } = await params;
  const { event } = await searchParams;
  if (!/^[a-z0-9-]+-tickets$/i.test(slug)) return {};
  const entry = await lookup(slug.toLowerCase(), lang, event).catch(() => null);
  if (!entry) return {};
  const title = entry.kind === "event" ? fixtureName(entry.fixture, lang)
    : entry.kind === "competition" ? entry.competition.tournament_name : entry.club.name;
  return { title: localize(lang, `تذاكر ${title}`, `${title} tickets`) };
}

export default async function CatalogPage({ params, searchParams }: PageProps) {
  const { lang, slug } = await params;
  const query = await searchParams;
  const t = (ar: string, en: string) => localize(lang, ar, en);
  if (!/^[a-z0-9-]+-tickets$/i.test(slug)) notFound();
  if (slug !== slug.toLowerCase()) {
    const suffix = typeof query.event === "string" ? `?${new URLSearchParams({ event: query.event })}` : "";
    redirect(localizedPath(lang, `/${slug.toLowerCase()}${suffix}`));
  }
  const entry = await lookup(slug, lang, query.event).catch(() => undefined);
  if (entry === null) notFound();
  if (!entry) return <div className="shell inner-page"><CatalogHeading lang={lang}
    title={t("يتعذّر تحميل الصفحة", "Page temporarily unavailable")}
    description={t("حاول مرة أخرى بعد قليل.", "Try again in a moment.")} /></div>;
  if (entry.kind === "event") return <MatchDetails fixture={entry.fixture} lang={lang} />;

  const title = entry.kind === "competition" ? entry.competition.tournament_name : entry.club.name;
  const scope = entry.kind === "competition" ? { tournamentId: entry.competition.tournament_id }
    : { clubId: entry.club.performer_id, footballOnly: true };
  return <div className="shell inner-page">
    <CatalogHeading lang={lang} title={t(`تذاكر ${title}`, `${title} tickets`)}
      description={t("تصفّح المباريات القادمة بحسب الموعد والملعب.", "Browse upcoming fixtures by kick-off and venue.")} />
    <FixtureExplorer lang={lang} path={localizedPath(lang, `/${slug}`)} scope={scope} query={query} filters />
  </div>;
}
