import { localize, localizedPath, type Locale } from "./locale";

export type Fixture = {
  event_id: string;
  match_name: string;
  team_name_a: string;
  team_name_b: string;
  team_id_a?: string;
  team_id_b?: string;
  tournament_id?: string;
  venue_id?: string;
  country_name?: string;
  team_image_a?: string;
  team_image_b?: string;
  tournament_name: string;
  match_date: string | null;
  event_date_utc?: string | null;
  stadium_name: string;
  city_name: string;
  price_with_symbol?: string;
  availability?: string;
  href?: string;
};

export type Club = { performer_id: string; name: string; image: string; slug: string };
export type Competition = {
  tournament_id: string;
  tournament_name: string;
  tournament_image: string;
  slug: string;
  storefront_href?: string;
};

function dateFormats(locale: Locale) {
  const timeZone=locale==="ar"?"Asia/Dubai":"Europe/London";
  const make=(fields:Intl.DateTimeFormatOptions)=>new Intl.DateTimeFormat(locale==="ar"?"ar-AE":"en-GB",{timeZone,...fields});
  return {
    day:make({day:"2-digit"}),month:make({month:"short"}),
    kickoff:make({hour:"2-digit",minute:"2-digit"}),
    full:make({weekday:"short",day:"numeric",month:"short",year:"numeric",hour:"2-digit",minute:"2-digit"})
  };
}
const formats={ar:dateFormats("ar"),en:dateFormats("en")};

export function matchDate(fixture: Fixture, locale: Locale, ui:(text:string)=>string=text=>text) {
  const value = fixture.event_date_utc || fixture.match_date;
  const date = value ? new Date(value) : null;
  if (!date || Number.isNaN(date.valueOf())) return {
    day: "–", month: ui(localize(locale, "لاحقاً", "TBD")), kickoff: "",
    full: ui(localize(locale, "سيُعلن موعد انطلاق المباراة لاحقاً", "Kick-off to be confirmed")),
  };
  const {day,month,kickoff,full}=formats[locale];
  return {day:day.format(date),month:month.format(date),kickoff:kickoff.format(date),full:full.format(date)};
}

export function fixtureName(fixture: Fixture, locale: Locale, ui:(text:string)=>string=text=>text) {
  if (locale === "en" || /[\p{Script=Arabic}]/u.test(fixture.match_name)) return fixture.match_name;
  if (!fixture.team_name_a || !fixture.team_name_b) return fixture.match_name;
  return `${fixture.team_name_a} ${ui("ضد")} ${fixture.team_name_b}`;
}

export function venueLine(fixture: Fixture, locale: Locale) {
  return [fixture.stadium_name, fixture.city_name].filter(Boolean).join(localize(locale, "، ", ", "));
}

export function eventSlug(fixture: Fixture) {
  const flat = fixture.href?.split("/").filter(Boolean)[0];
  return flat && /^[a-z0-9-]+-tickets$/i.test(flat) ? flat : null;
}

export function fixturePath(fixture: Fixture, locale: Locale) {
  const slug = eventSlug(fixture);
  if (!slug) return localizedPath(locale, `/matches/${encodeURIComponent(fixture.event_id)}`);
  return localizedPath(locale, `/${slug}`);
}

export function competitionSlug(competition: Competition) {
  const path = (competition.storefront_href || "").replace(/^\/(?:ar|en)\//, "/");
  return /^\/[a-z0-9-]+-tickets$/i.test(path) ? path.slice(1) : competition.slug;
}
