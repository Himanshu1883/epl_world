import { getCopy, useServerCopy } from "@/lib/copy-server";
import { cache, Suspense } from "react";
import { notFound, redirect } from "next/navigation";
import { publicRead } from "@/lib/django";
import { recentHeader, readCatalogItem, type CatalogQuery } from "@/lib/catalog-server";
import { fixtureName, eventSlug, type Club, type Competition, type Fixture } from "@/lib/catalog";
import { localize, localizedPath, type Locale } from "@/lib/locale";
import { CatalogHeading } from "../catalog-components";
import TournamentPage from "../tournament-page";
import EventLoading from "../event-loading";
import MatchDetails from "../match-details";
import ClubPage from "../club-page";

type Query = CatalogQuery & { event?: string };
type PageProps = { params: Promise<{ lang: Locale; slug: string }>; searchParams: Promise<Query> };

const loadEvent = cache((id:string,lang:Locale)=>readCatalogItem<Fixture>("events",id,lang));

async function EventPage({id,lang}:{id:string;lang:Locale}){
  const fixture=await loadEvent(id,lang).catch(()=>undefined);
  if(fixture===null)notFound();
  if(!fixture)return <Unavailable lang={lang}/>;
  return <MatchDetails fixture={fixture} lang={lang}/>;
}

function Unavailable({lang}:{lang:Locale}){
  const ui = useServerCopy("slug");
  return <div className="shell inner-page"><CatalogHeading lang={lang}
    title={ui(localize(lang,"يتعذّر تحميل الصفحة","Page temporarily unavailable"))}
    description={ui(localize(lang,"حاول مرة أخرى بعد قليل.","Try again in a moment."))} /></div>;
}

const lookup = cache(async (slug: string, lang: Locale, event?: string) => {
  const header=!event && recentHeader(lang,slug);
  if(header)return {kind:"event" as const,fixture:header};
  if (event && /^[a-zA-Z0-9_-]{1,160}$/.test(event)) {
    const fixture = await readCatalogItem<Fixture>("events", event, lang);
    if (fixture && eventSlug(fixture) === slug) return { kind: "event" as const, fixture };
  }

  const response = await publicRead(`/api/public/resolve/?${new URLSearchParams({ path: slug, lang })}`,30);
  if (response.ok) {
    const route = await response.json();
    if (route.kind === "event" && typeof route.target === "string") {
      return {kind:"event-id" as const,id:route.target as string};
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
  const ui = await getCopy("slug");
  const { lang, slug } = await params;
  const { event } = await searchParams;
  if (!/^[a-z0-9-]+-tickets$/i.test(slug)) return {};
  const entry = await lookup(slug.toLowerCase(), lang, event).catch(() => null);
  if (!entry) return {};
  if(entry.kind==="event-id"){
    const fixture=await loadEvent(entry.id,lang).catch(()=>null);
    if(!fixture)return {};
    const name=fixtureName(fixture,lang,ui);
    return {title:ui(localize(lang,"تذاكر {name}","{name} tickets")).replace("{name}",()=>name)};
  }
  const title = entry.kind === "event" ? fixtureName(entry.fixture,lang,ui)
    : entry.kind === "competition" ? entry.competition.tournament_name : entry.club.name;
  return { title: ui(localize(lang,"تذاكر {name}","{name} tickets")).replace("{name}",()=>title) };
}

export default async function CatalogPage({ params, searchParams }: PageProps) {
  const { lang, slug } = await params;
  const query = await searchParams;
  if (!/^[a-z0-9-]+-tickets$/i.test(slug)) notFound();
  if (slug !== slug.toLowerCase()) {
    const suffix = typeof query.event === "string" ? `?${new URLSearchParams({ event: query.event })}` : "";
    redirect(localizedPath(lang, `/${slug.toLowerCase()}${suffix}`));
  }
  const entry = await lookup(slug, lang, query.event).catch(() => undefined);
  if (entry === null) notFound();
  if (!entry) return <Unavailable lang={lang}/>;
  if (entry.kind === "event-id") return <Suspense key={entry.id} fallback={<EventLoading/>}>
    <EventPage id={entry.id} lang={lang}/>
  </Suspense>;
  if (entry.kind === "event") return <MatchDetails fixture={entry.fixture} lang={lang} />;
  if (entry.kind === "club") return <ClubPage club={entry.club} lang={lang} query={query} />;

  return <TournamentPage competition={entry.competition} lang={lang} query={query} />;
}
