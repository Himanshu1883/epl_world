import { useServerCopy, getCopy } from "@/lib/copy-server";
import {labelsFor} from "@/lib/pages";
import Link from "next/link";
import EventLink from "./event-link";
import { ArrowDownRight, ArrowUpRight, CalendarDays, ChevronLeft, ChevronRight, MapPin, Search, Shield, Ticket, Trophy } from "lucide-react";
import { competitionSlug, fixtureName, fixturePath, matchDate, venueLine, type Club, type Competition, type Fixture } from "@/lib/catalog";
import { catalogImage, fixturesFor, type CatalogQuery, type CatalogScope } from "@/lib/catalog-server";
import { localize, localizedPath, type Locale } from "@/lib/locale";

export function ClubGrid({ clubs, lang }: { clubs: Club[]; lang: Locale }) {
  return <ul className="club-grid">{clubs.map((club) => <li key={club.performer_id}><Link href={localizedPath(lang, `/${club.slug}`)} className="club">
    <ImageMark value={club.image} fallback={<Shield size={22} />} />
    <bdi>{club.name}</bdi><ArrowUpRight size={16} className="club-arrow" />
  </Link></li>)}</ul>;
}

export function CompetitionGrid({ competitions, lang }: { competitions: Competition[]; lang: Locale }) {
  return <ul className="club-grid">{competitions.map((competition) => <li key={competition.tournament_id}><Link href={localizedPath(lang, `/${competitionSlug(competition)}`)} className="club">
    <ImageMark value={competition.tournament_image} fallback={<Trophy size={22} />} />
    <bdi>{competition.tournament_name}</bdi><ArrowUpRight size={16} className="club-arrow" />
  </Link></li>)}</ul>;
}

function ImageMark({ value, fallback }: { value?: string; fallback: React.ReactNode }) {
  const src = catalogImage(value);
  return <span className="club-mark">{src ? <img src={src} alt="" loading="lazy" width="34" height="34" /> : fallback}</span>;
}

function FixtureRow({ fixture, lang, labels }: { labels:Record<string,string>; fixture: Fixture; lang: Locale }) {
  const ui = useServerCopy("catalog-components");
  const t = (ar: string, en: string) => ui(localize(lang, ar, en), labels[en]);
  const date = matchDate(fixture,lang,ui);
  const title = fixtureName(fixture,lang,ui);
  const action = t("تفاصيل التذاكر", "Ticket details");
  return <li className="fixture-row">
    <div className="fixture-date" aria-label={date.full}><strong>{date.day}</strong><span>{date.month}</span></div>
    <div className="fixture-crests" aria-hidden="true">
      <ImageMark value={fixture.team_image_a} fallback={<Shield size={19} />} />
      <ImageMark value={fixture.team_image_b} fallback={<Shield size={19} />} />
    </div>
    <div className="fixture-info">
      <span className="fixture-league"><bdi>{fixture.tournament_name}</bdi></span>
      <h3><bdi>{title}</bdi></h3>
      <p><MapPin size={14} /> <bdi>{venueLine(fixture, lang) || t("سيُعلن اسم الملعب لاحقاً", "Venue to be confirmed")}</bdi></p>
    </div>
    <div className="fixture-action">
      {fixture.availability === "available" && fixture.price_with_symbol && <div className="price"><small>{t("ابتداءً من", "From")}</small><strong><bdi>{fixture.price_with_symbol}</bdi></strong></div>}
      <EventLink eventId={fixture.event_id} lang={lang} className="fixture-button" href={fixturePath(fixture, lang)} aria-label={`${action} · ${title}`}>
        <span>{action}</span><ChevronRight size={17} />
      </EventLink>
    </div>
  </li>;
}

export async function FixtureExplorer({
  lang, path, scope, query = {}, filters = false, initial,
}: { lang: Locale; path: string; scope: CatalogScope; query?: CatalogQuery; filters?: boolean; initial?: Awaited<ReturnType<typeof fixturesFor>> | null }) {
  const ui = await getCopy("catalog-components");
  const labels = await labelsFor(lang,"catalog");
  const t = (ar: string, en: string) => ui(localize(lang, ar, en), labels[en]);
  const data = initial !== undefined ? initial : await fixturesFor(lang, scope, query, filters ? 12 : 6).catch(() => null);
  const matches = data?.result?.data || [];
  const current = data?.page || 1;
  const pageLink = (page: number) => {
    const params = new URLSearchParams();
    for (const key of ["q", "city", "country", "date", "sort","venue","exact"] as const) {
      if (typeof query[key] === "string" && query[key]) params.set(key, query[key]);
    }
    if (page > 1) params.set("page", String(page));
    return `${path}${params.size ? `?${params}` : ""}#matches`;
  };
  const city = typeof query.city === "string" ? query.city : "";
  const country = typeof query.country === "string" ? query.country : "";
  const search = typeof query.q === "string" ? query.q : "";
  return <>
    {filters && <form action={`${path}#matches`} className="catalog-filters" role="search">
      {query.venue && <input type="hidden" name="venue" value={query.venue}/>}
      <label>{t("النادي أو المباراة", "Club or fixture")}<input name="q" defaultValue={search} maxLength={100} /></label>
      <label>{t("المدينة", "City")}<input name="city" defaultValue={city} maxLength={100} /></label>
      <label>{t("الدولة", "Country")}<input name="country" defaultValue={country} maxLength={100} /></label>
      <label>{t("التاريخ", "Date")}<input type="date" name="date" defaultValue={query.date} /></label>
      <label>{t("ترتيب المواعيد", "Sort by date")}<select name="sort" defaultValue={query.sort}>
        <option value="soonest">{t("الأقرب أولاً", "Soonest first")}</option>
        <option value="latest">{t("الأبعد أولاً", "Latest first")}</option>
      </select></label>
      <button className="gold-button"><Search size={16} /> {t("بحث", "Search")}</button>
    </form>}
    {filters && (query.venue || query.exact) && <Link className="outline-button" href={path}>{t("كل الملاعب والوجهات","All venues and destinations")}</Link>}
    <div id="matches" className="fixture-toolbar">
      <div><CalendarDays size={17} /> 
        {data?.result ? t("{count} من المباريات","{count} matches").replace("{count}",new Intl.NumberFormat(lang).format(data.result.meta.total)) : t("المباريات", "Matches")}
      </div>
      <span>{t("بتوقيت الإمارات", "UK local time")}</span>
    </div>
    {matches.length ? <ul className="fixture-list">{matches.map((fixture) => <FixtureRow labels={labels} key={fixture.event_id} fixture={fixture} lang={lang} />)}</ul> :
      <div className="empty"><Ticket size={26} /><p>{data ? t("لا توجد مباريات مطابقة حالياً.", "No matching fixtures are available.") :
        t("يتعذّر عرض جدول المباريات حالياً. حاول مرة أخرى بعد قليل.", "Fixtures are unavailable right now. Try again shortly.")}</p>
        {filters && (search || city || country || query.date) && <Link href={path}>{t("مسح الفلاتر", "Clear filters")}</Link>}</div>}
    {filters && (data?.result?.links?.next || current > 1) && <nav className="pagination" aria-label={t("صفحات المباريات", "Match pages")}>
      {current > 1 && <Link className="outline-button" href={pageLink(current - 1)}><ChevronLeft size={16} /> {t("السابق", "Previous")}</Link>}
      {data?.result?.links?.next && <Link className="outline-button" href={pageLink(current + 1)}>{t("التالي", "Next")} <ChevronRight size={16} /></Link>}
    </nav>}
  </>;
}

export function CatalogHeading({ title, description, lang }: { title: string; description: string; lang: Locale }) {
  const ui = useServerCopy("catalog-components");
  return <div className="match-hero catalog-hero">
    <Link href={localizedPath(lang)} className="catalog-home">{ui(localize(lang, "الرئيسية", "Home"))} <ArrowDownRight size={15} /></Link>
    <h1><bdi>{title}</bdi></h1>{description && <p>{description}</p>}
  </div>;
}
