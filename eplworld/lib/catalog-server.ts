import "server-only";
import { django, publicRead } from "./django";
import { eventSlug, type Club, type Competition, type Fixture } from "./catalog";
import type { Locale } from "./locale";

// Flat links are disambiguated by Django. Reuse the public match header we
// just rendered, never its display price or availability for checkout.
type HeaderEntry={expires:number;fixture:Fixture};
const worker=globalThis as typeof globalThis & {eplHeaders?:Map<string,HeaderEntry>};
const headers=worker.eplHeaders??=new Map<string,HeaderEntry>();
export function recentEventById(lang:Locale,id:string){
  const now=Date.now();
  for(const [key,entry] of headers){
    if(entry.expires>now && entry.fixture.event_id===id && key.startsWith(lang+"/"))return entry.fixture;
  }
  return null;
}
export function recentHeader(lang:Locale,slug:string){
  const hit=headers.get(lang+"/"+slug);
  return hit && hit.expires>Date.now()?hit.fixture:null;
}

type Page<T> = { data: T[]; meta: { total: number }; links?: { next?: string } };

export async function catalogPage<T>(path: string, query: URLSearchParams): Promise<Page<T> | null> {
  const url=`${path}?${query}`;
  const response=query.has("search") ? await django(url) : await publicRead(url,path==="/api/events/"?10:60);
  if (response.status === 404) return null;
  if (!response.ok) throw new Error("Catalog request failed");
  return response.json();
}

export async function clubsFor(lang: Locale, limit: number, tournamentId?: string, page = 1) {
  const query = new URLSearchParams({ lang, kind: "football-clubs", per_page: String(limit), page: String(page) });
  if (tournamentId) query.set("tournament_id", tournamentId);
  return catalogPage<Club>("/api/performers/", query);
}

export async function competitionsFor(lang: Locale) {
  const query = new URLSearchParams({ lang, category_name: "Football", per_page: "100" });
  return catalogPage<Competition>("/api/tournaments/", query);
}

export async function readCatalogItem<T>(resource: "performers" | "tournaments" | "events", id: string, lang: Locale, query = "") {
  if(resource==="events") query+="&flat=1";
  const response = await publicRead(`/api/${resource}/${encodeURIComponent(id)}/?lang=${lang}${query}`,15);
  if (response.status === 404) return null;
  if (!response.ok) throw new Error("Catalog request failed");
  const payload = await response.json();
  return (payload.data || payload) as T;
}

export function catalogImage(value?: string) {
  if (!value) return null;
  try {
    const base = process.env.DJANGO_PUBLIC_URL || process.env.DJANGO_API_URL || "http://127.0.0.1:8018";
    if (!/^https?:\/\//i.test(value) && !value.startsWith("/")) return null;
    const url = new URL(value, base);
    return ["http:", "https:"].includes(url.protocol) ? url.href : null;
  } catch {
    return null;
  }
}

export type CatalogQuery = { venue?:string; exact?:string; q?: string; page?: string; city?: string; country?: string; date?: string; sort?: string };
export type CatalogScope = { tournamentId?: string; clubId?: string; footballOnly?: boolean };

export async function fixturesFor(lang: Locale, scope: CatalogScope, query: CatalogQuery = {}, perPage = 12) {
  const page = Math.max(1, Number.parseInt(query.page || "1", 10) || 1);
  // Share the public schedule cache across requests in a ten-second window.
  // Price, availability and lifecycle are hydrated separately by Django.
  const date = new Date(Math.floor(Date.now() / 10_000) * 10_000);
  const day = typeof query.date === "string" && /^\d{4}-\d{2}-\d{2}$/.test(query.date) ? query.date : "";
  const requestedStart = day ? new Date(`${day}T00:00:00${lang === "ar" ? "+04:00" : "Z"}`) : null;
  const filters = new URLSearchParams({
    lang, match_date_after: (requestedStart && requestedStart > date ? requestedStart : date).toISOString(),
    ordering: query.sort === "latest" ? "-match_date" : "match_date", per_page: String(perPage), page: String(page),
  });
  if (day && requestedStart && !Number.isNaN(requestedStart.valueOf())) {
    filters.set("match_date_before", new Date(requestedStart.valueOf() + 86400000 - 1).toISOString());
  }
  if (scope.tournamentId) filters.set("tournament_id", scope.tournamentId);
  if (typeof query.venue==="string" && /^[\w-]{1,64}$/.test(query.venue)) filters.set("stadium_id",query.venue);
  if (scope.clubId) filters.set("team_id", scope.clubId);
  if (scope.footballOnly) filters.set("sport", "football");
  for (const [field, value] of [["search", query.q], [query.exact==="1"?"destination_city":"city_name", query.city], [query.exact==="1"?"destination_country":"country_name", query.country]] as const) {
    if (typeof value === "string" && value.trim()) filters.set(field, value.trim().slice(0, 100));
  }
  filters.set("flat","1");
  const result=await catalogPage<Fixture>("/api/events/", filters);
  for(const fixture of result?.data||[]){
    const slug=eventSlug(fixture);
    if(!slug || fixture.href!=="/"+slug)continue;
    if(headers.size>=512)headers.delete(headers.keys().next().value!);
    headers.set(lang+"/"+slug,{expires:Date.now()+15000,fixture});
  }
  return {page,result};
}
