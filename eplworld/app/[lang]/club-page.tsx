import { getCopy } from "@/lib/copy-server";
import Link from "next/link";
import { ArrowUpRight, CalendarDays, ChevronDown, ChevronRight, MapPin, Shield, Trophy } from "lucide-react";
import { type Club, type Fixture } from "@/lib/catalog";
import { type CatalogQuery, catalogImage, clubsFor } from "@/lib/catalog-server";
import { getSchedule, scheduleRows } from "@/lib/schedule";
import { django } from "@/lib/django";
import { localizedPath, type Locale } from "@/lib/locale";
import ClubCarousel from "./club-carousel";
import { ClubGrid } from "./catalog-components";
import { FixtureSchedule, SeatingPlan } from "./club-fixtures";
import "../home.css";
import "../club.css";

// The stand is monochrome apart from the flags, so the same photo can carry club colours.
function flagFilter(slug: string) {
  const team = slug.replace(/-tickets$/, "");
  const palettes = [
    ["none", "arsenal liverpool manchester-united ac-milan as-roma atletico-madrid athletic-bilbao bayern-munich bayer-leverkusen bournemouth brentford lille monaco nice nottingham-forest rb-leipzig sevilla sunderland union-berlin mainz-05 monza rennais brest"],
    ["hue-rotate(222deg) saturate(1.45)", "chelsea everton brighton-hove-albion ipswich-town crystal-palace barcelona inter-milan paris-saint-germain getafe real-sociedad schalke atalanta como-fc leeds-united strasbourg"],
    ["hue-rotate(190deg) brightness(1.45)", "manchester-city napoli marseille lazio celta-vigo coventry-city"],
    ["grayscale(1)", "fulham newcastle-united real-madrid tottenham-hotspur juventus udinese valencia"],
    ["hue-rotate(45deg) brightness(1.65)", "borussia-dortmund hull-city lens villarreal-cf wolverhampton-wanderers"],
    ["hue-rotate(125deg)", "real-betis sassuolo elche-cf"],
  ];
  return palettes.find(([, teams]) => teams.split(" ").includes(team))?.[0] ?? "hue-rotate(285deg)";
}

function mostFrequent(fixtures: Fixture[], key: "venue_id" | "tournament_id") {
  const counts = new Map<string, number>();
  for (const fixture of fixtures) {
    const id = fixture[key];
    if (id) counts.set(id, (counts.get(id) ?? 0) + 1);
  }
  const id = [...counts].sort((a, b) => b[1] - a[1])[0]?.[0];
  return id ? fixtures.find(f => f[key] === id) : undefined;
}

type GuideSection = { blocks?: { type: string; text?: string }[] };
type Guide = { summary?: string; map?: { svg_url?: string }; sections?: Record<string, GuideSection[]> };

async function venueInfo(id: string, lang: Locale) {
  const response = await django("/api/venues/" + encodeURIComponent(id) + "/?lang=en");
  if (!response.ok) return null;
  const venue: { name: string; image?: string } = await response.json();
  const slug = venue.name.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  const guideResponse = slug && await django("/api/public/venue-guides/" + slug + "/?locale=" + lang).catch(() => null);
  const guide: Guide | undefined = guideResponse && guideResponse.ok ? (await guideResponse.json()).data : undefined;
  return { guide, image: catalogImage(venue.image) || catalogImage(guide?.map?.svg_url) };
}

async function Stadium({ game, lang }: { game: Fixture; lang: Locale }) {
  const ui = await getCopy("club-page");
  const ar = lang === "ar";
  const info = await venueInfo(game.venue_id!, lang).catch(() => null);
  const topics = [
    ["travel", ui(ar ? "الوصول إلى الملعب" : "Getting there")],
    ["seating", ui(ar ? "المدرجات والمقاعد" : "Where to sit")],
    ["facilities", ui(ar ? "مرافق الملعب" : "Stadium facilities")],
  ];
  return <aside className="club-ground" id="stadium">
    <div className="ground-heading">
      <span>{ui(ar ? "ملعب الفريق" : "Home ground")}</span>
      <h2>{game.stadium_name}</h2>
      {game.city_name && <p><MapPin size={15} />{[game.city_name, game.country_name].filter(Boolean).join(ar ? "، " : ", ")}</p>}
    </div>
    {info?.image && <SeatingPlan src={info.image} title={game.stadium_name} lang={lang} />}
    {info?.guide && <div className="ground-info">
      {info.guide.summary && <p>{info.guide.summary}</p>}
      {topics.map(([key, label]) => {
        const paragraphs = info.guide?.sections?.[key]?.flatMap(s => s.blocks ?? [])
          .filter(b => b.type === "paragraph" && b.text).slice(0, 2);
        return paragraphs?.length ? <details key={key}>
          <summary>{label}<ChevronDown size={17}/></summary>
          {paragraphs.map((p, i) => <p key={i}>{p.text}</p>)}
        </details> : null;
      })}
    </div>}
  </aside>;
}

async function MoreClubs({ lang, club, tournament }: { lang: Locale; club: Club; tournament?: string }) {
  const ui = await getCopy("club-page");
  const result = await clubsFor(lang, 18, tournament).catch(() => null);
  const clubs = result?.data.filter(c => c.performer_id !== club.performer_id);
  if (!clubs?.length) return null;
  const heading = ui(lang === "ar" ? "اكتشف أندية أخرى" : "Explore more clubs");
  return <section className="shell home-clubs club-others">
    <div className="section-heading"><h2>{heading}</h2>
      <Link className="outline-button" href={localizedPath(lang, "/top-teams-tickets")}>
        {ui(lang === "ar" ? "كل الأندية" : "All clubs")}<ArrowUpRight size={16}/>
      </Link>
    </div>
    <ClubCarousel lang={lang} heading={heading}><ClubGrid lang={lang} clubs={clubs}/></ClubCarousel>
  </section>;
}

export default async function ClubPage({ club, lang, query }: { club: Club; lang: Locale; query: CatalogQuery }) {
  const ui = await getCopy("club-page");
  const ar = lang === "ar";
  const crest = catalogImage(club.image);
  const schedule = await getSchedule(lang, { clubId: club.performer_id, footballOnly: true }).catch(() => null);
  const fixtures = schedule ?? [];
  const home = (f: Fixture) => f.team_id_a ? f.team_id_a === club.performer_id : f.team_name_a === club.name;
  const ground = mostFrequent(fixtures.filter(home), "venue_id");
  const league = mostFrequent(fixtures, "tournament_id");
  const games = scheduleRows(fixtures,lang,ui, home);
  return <div className="club-page">
    <header className="club-banner">
      <img className="club-stand" src="/club-stand.webp" alt="" fetchPriority="high" style={{ filter: flagFilter(club.slug) }}/>
      <div className="shell">
        <nav aria-label={ui(ar ? "مسار الصفحة" : "Breadcrumb")}>
          <Link href={localizedPath(lang)}>{ui(ar ? "الرئيسية" : "Home")}</Link><ChevronRight/>
          <Link href={localizedPath(lang, "/top-teams-tickets")}>{ui(ar ? "الأندية" : "Clubs")}</Link><ChevronRight/>
          <bdi aria-current="page">{club.name}</bdi>
        </nav>
        <div className="club-identity">
          {crest ? <img src={crest} className="club-emblem" alt=""/> : <Shield className="club-emblem"/>}
          <div>
            <h1>{ui(ar?"تذاكر {name}":"{name} tickets").split("{name}").map((part,i)=><span key={i}>{i>0 && <bdi>{club.name}</bdi>}{part}</span>)}</h1>
            <div className="club-meta">
              {league && <span><Trophy/>{league.tournament_name}</span>}
              {ground && <a href="#stadium"><MapPin/>{ground.stadium_name}</a>}
              {!!games.length && <a href="#matches"><CalendarDays/>{games.length} {ui(ar ? "مباراة" : games.length === 1 ? "match" : "matches")}</a>}
            </div>
          </div>
        </div>
      </div>
    </header>
    <div className="shell club-content">
      <FixtureSchedule key={club.performer_id + lang + JSON.stringify(query)} games={games} lang={lang} query={query} error={!schedule}/>
      {ground && <Stadium game={ground} lang={lang}/>}
    </div>
    <MoreClubs club={club} lang={lang} tournament={league?.tournament_id}/>
  </div>;
}
