import { useServerCopy, getCopy } from "@/lib/copy-server";
import Link from "next/link";
import { ArrowUpRight, CalendarDays, ChevronRight, MapPin, Shield, Trophy } from "lucide-react";
import { competitionSlug, type Competition, type Fixture } from "@/lib/catalog";
import { catalogImage, competitionsFor, type CatalogQuery } from "@/lib/catalog-server";
import { localizedPath, type Locale } from "@/lib/locale";
import { getSchedule, scheduleRows } from "@/lib/schedule";
import { FixtureSchedule, type TournamentChoices } from "./club-fixtures";
import "../home.css";
import "../club.css";
import "../tournament.css";

function collectOptions(fixtures: Fixture[], lang: Locale) {
  const teams = new Map<string, TournamentChoices["items"][number]>();
  const grounds = new Map<string, TournamentChoices["items"][number]>();
  for (const f of fixtures) {
    for (const [id, name, image] of [
      [f.team_id_a, f.team_name_a, f.team_image_a],
      [f.team_id_b, f.team_name_b, f.team_image_b],
    ]) {
      // Group and knockout positions (B1, 1B, 3 A/D/E/F, W37) are not confirmed teams.
      if (!id || !name || !f.team_name_b || /^(?:[a-z]\d+|\d\s*[A-Z/]+|team \d+|tbd)$/i.test(name)) continue;
      if (!teams.has(id)) teams.set(id, { id, name, image: catalogImage(image) });
    }
    if (f.venue_id && f.stadium_name) {
      const ground = grounds.get(f.venue_id);
      if (ground) ground.count = (ground.count ?? 0) + 1;
      else grounds.set(f.venue_id, { id: f.venue_id, name: f.stadium_name, city: f.city_name, count: 1 });
    }
  }
  const choices: TournamentChoices = teams.size > 2
    ? { key: "team", items: [...teams.values()].sort((a,b) => a.name.localeCompare(b.name, lang)) }
    : { key: "venue", items: grounds.size > 1 ? [...grounds.values()].sort((a,b) => (b.count ?? 0) - (a.count ?? 0)) : [] };
  return { choices, teamCount: teams.size, venueCount: grounds.size };
}

export function TournamentBanner({ lang, title, description, competition, matches, teams, grounds }: {
  lang: Locale; title: string; description?: string; competition?: Competition;
  matches?: number; teams?: number; grounds?: number;
}) {
  const ui = useServerCopy("tournament-page");
  const ar = lang === "ar";
  const logo = catalogImage(competition?.tournament_image);
  return <header className="club-banner tournament-banner">
    <img className="cup-photo" src="/tournament-cup.webp" fetchPriority="high" alt=""/>
    <div className="shell">
      <nav aria-label={ui(ar ? "مسار الصفحة" : "Breadcrumb")}>
        <Link href={localizedPath(lang)}>{ui(ar ? "الرئيسية" : "Home")}</Link><ChevronRight/>
        {competition && <>
          <Link href={localizedPath(lang, "/tournament-tickets")}>{ui(ar ? "البطولات" : "Tournaments")}</Link><ChevronRight/>
        </>}
        <bdi aria-current="page">{competition?.tournament_name || title}</bdi>
      </nav>
      <div className="club-identity">
        {competition && <span className="cup-mark">{logo ? <img src={logo} alt=""/> : <Trophy size={44}/>}</span>}
        <div>
          <h1>{title}</h1>
          {description && <p>{description}</p>}
          {!!matches && <div className="club-meta">
            <a href="#matches"><CalendarDays/>{matches} {ui(ar ? "مباراة" : matches === 1 ? "match" : "matches")}</a>
            {teams && teams > 2 ? <a href="#participants"><Shield/>{teams} {ui(ar ? "فريقاً" : "teams")}</a> : null}
            {!!grounds && <span><MapPin/>{grounds} {ui(ar ? (grounds >= 3 && grounds <= 10 ? "ملاعب" : "ملعباً") : grounds === 1 ? "venue" : "venues")}</span>}
          </div>}
        </div>
      </div>
    </div>
  </header>;
}

export function TournamentLinks({ entries, lang }: { entries: Competition[]; lang: Locale }) {
  return <ul className="cup-links">
    {entries.map(item => {
      const logo = catalogImage(item.tournament_image);
      return <li key={item.tournament_id}>
        <Link href={localizedPath(lang, "/" + competitionSlug(item))} prefetch={false}>
          <span>{logo ? <img src={logo} alt="" loading="lazy"/> : <Trophy/>}</span>
          <bdi>{item.tournament_name}</bdi><ChevronRight size={19}/>
        </Link>
      </li>;
    })}
  </ul>;
}

export default async function TournamentPage({ competition, lang, query }: {
  competition: Competition; lang: Locale; query: CatalogQuery;
}) {
  const ui = await getCopy("tournament-page");
  const ar = lang === "ar";
  const [schedule, directory] = await Promise.all([
    getSchedule(lang, { tournamentId: competition.tournament_id }).catch(() => null),
    competitionsFor(lang).catch(() => null),
  ]);
  const fixtures = schedule ?? [];
  const { choices, teamCount, venueCount } = collectOptions(fixtures, lang);
  const others = directory?.data.filter(c => c.tournament_id !== competition.tournament_id);
  const title = ui(ar?"تذاكر {name}":"{name} tickets").replace("{name}",()=>competition.tournament_name);
  return <div className="club-page tournament-page">
    <TournamentBanner lang={lang} title={title} competition={competition} matches={fixtures.length} teams={teamCount} grounds={venueCount}/>
    <div className="shell club-content">
      <FixtureSchedule key={competition.tournament_id + lang + JSON.stringify(query)} games={scheduleRows(fixtures,lang,ui)}
        error={!schedule} lang={lang} query={query} tournament={choices}/>
    </div>
    {!!others?.length && <section className="shell club-others">
      <div className="section-heading">
        <h2>{ui(ar ? "بطولات أخرى" : "Explore more tournaments")}</h2>
        <Link href={localizedPath(lang, "/tournament-tickets")} className="outline-button">
          {ui(ar ? "كل البطولات" : "All tournaments")}<ArrowUpRight size={16}/>
        </Link>
      </div>
      <TournamentLinks entries={others} lang={lang}/>
    </section>}
  </div>;
}
