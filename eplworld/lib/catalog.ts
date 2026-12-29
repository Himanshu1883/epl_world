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

export function matchDate(fixture: Fixture, locale: Locale) {
  const value = fixture.event_date_utc || fixture.match_date;
  const date = value ? new Date(value) : null;
  if (!date || Number.isNaN(date.valueOf())) return {
    day: "–", month: localize(locale, "لاحقاً", "TBD"), kickoff: "",
    full: localize(locale, "سيُعلن موعد انطلاق المباراة لاحقاً", "Kick-off to be confirmed"),
  };
  const options = { timeZone: localize(locale, "Asia/Dubai", "Europe/London") };
  const region = localize(locale, "ar-AE", "en-GB");
  return {
    day: new Intl.DateTimeFormat(region, { ...options, day: "2-digit" }).format(date),
    month: new Intl.DateTimeFormat(region, { ...options, month: "short" }).format(date),
    kickoff: new Intl.DateTimeFormat(region, { ...options, hour:"2-digit", minute:"2-digit" }).format(date),
    full: new Intl.DateTimeFormat(region, {
      ...options, weekday: "short", day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit",
    }).format(date),
  };
}

export function fixtureName(fixture: Fixture, locale: Locale) {
  if (locale === "en" || /[\p{Script=Arabic}]/u.test(fixture.match_name)) return fixture.match_name;
  if (!fixture.team_name_a || !fixture.team_name_b) return fixture.match_name;
  return `${fixture.team_name_a} ضد ${fixture.team_name_b}`;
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
  const params = new URLSearchParams({ event: fixture.event_id });
  return localizedPath(locale, `/${slug}?${params}`);
}

export function competitionSlug(competition: Competition) {
  const path = (competition.storefront_href || "").replace(/^\/(?:ar|en)\//, "/");
  return /^\/[a-z0-9-]+-tickets$/i.test(path) ? path.slice(1) : competition.slug;
}
