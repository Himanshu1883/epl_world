import "server-only";
import { type Fixture, fixtureName, fixturePath, matchDate, venueLine } from "./catalog";
import { type CatalogScope, catalogImage, fixturesFor } from "./catalog-server";
import type { Locale } from "./locale";

// The team and month filters need to see the entire upcoming schedule.
export async function getSchedule(lang: Locale, scope: CatalogScope) {
  const { result } = await fixturesFor(lang, scope, {}, 100);
  if (!result) return null;
  const fixtures = [...result.data];
  // Preserve page order and bound concurrent database work for large competitions.
  if(fixtures.length){
    const last=Math.ceil(result.meta.total/fixtures.length);
    for(let page=2;page<=last;page+=2){
      const batch=await Promise.all([page,page+1].filter(n=>n<=last)
        .map(n=>fixturesFor(lang,scope,{page:String(n)},100)));
      for(const next of batch){
        if(!next.result?.data.length)return fixtures;
        fixtures.push(...next.result.data);
      }
    }
  }
  return fixtures;
}

export function scheduleRows(fixtures: Fixture[], lang: Locale, ui:(text:string)=>string, home?: (fixture: Fixture) => boolean) {
  const ar = lang === "ar";
  const timeZone = ar ? "Asia/Dubai" : "Europe/London";
  const dayKey = new Intl.DateTimeFormat("sv-SE", { timeZone });
  const monthLabel = new Intl.DateTimeFormat(ar ? "ar-AE" : "en-GB", { timeZone, month: "long", year: "numeric" });
  const weekday = new Intl.DateTimeFormat(ar ? "ar-AE" : "en-GB", { timeZone, weekday: "long" });
  return fixtures.map(f => {
    const iso = f.event_date_utc || f.match_date || "";
    const date = new Date(iso);
    const valid = Number.isFinite(date.valueOf());
    return {
      id: f.event_id, name: fixtureName(f, lang,ui), path: fixturePath(f, lang),
      side: home ? (home(f) ? "home" : "away") : undefined,
      teams: home ? undefined : [f.team_id_a, f.team_id_b],
      caption: !home && valid ? weekday.format(date) : f.tournament_name,
      league: f.tournament_name, crests: [catalogImage(f.team_image_a), catalogImage(f.team_image_b)],
      city: f.city_name, country: f.country_name, venue: f.venue_id, location: venueLine(f, lang),
      iso, date: matchDate(f, lang,ui), day: valid ? dayKey.format(date) : "",
      month: valid ? monthLabel.format(date) : "",
      price: f.availability === "available" ? f.price_with_symbol : undefined,
    };
  });
}

export type ScheduleRow = ReturnType<typeof scheduleRows>[number];
