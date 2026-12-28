import { isLocale, localizedPath } from "@/lib/locale";
import { catalogImage, clubsFor, competitionsFor, fixturesFor } from "@/lib/catalog-server";
import { competitionSlug, fixtureName, fixturePath, matchDate } from "@/lib/catalog";

export async function GET(request: Request) {
  const q = new URL(request.url).searchParams;
  const lang = q.get("lang") || "";
  const kind = q.get("kind");
  const tournamentId = q.get("tournament") || undefined;
  const clubId = q.get("club") || undefined;
  const page = Number(q.get("page") || 1);
  if (!isLocale(lang) || !Number.isSafeInteger(page) || page < 1 ||
      [tournamentId, clubId].some(id => id && !/^[\w-]{1,100}$/.test(id))) {
    return new Response(null, {status:400});
  }
  const send = (items: unknown[], next = false) => Response.json({items, next}, {
    headers: {"Cache-Control": "private, max-age=60"},
  });
  try {
    if (kind === "tournaments") {
      const list = await competitionsFor(lang);
      return send((list?.data || []).map(c => ({
        id:c.tournament_id, label:c.tournament_name, image:catalogImage(c.tournament_image),
        href:localizedPath(lang, "/" + competitionSlug(c)),
      })));
    }
    if (kind === "clubs") {
      const list = await clubsFor(lang, 50, tournamentId, page);
      return send((list?.data || []).map(c => ({
        id:c.performer_id, label:c.name, image:catalogImage(c.image),
        href:localizedPath(lang, "/" + c.slug),
      })), Boolean(list?.links?.next));
    }
    if (kind === "matches") {
      const search = q.get("q")?.trim().slice(0,100);
      const {result} = await fixturesFor(lang, {footballOnly:true, tournamentId, clubId}, {page:String(page), q:search}, search ? 5 : 12);
      return send((result?.data || []).map(f => ({
        id:f.event_id, label:fixtureName(f, lang), date:matchDate(f, lang).full,
        href:fixturePath(f, lang),
      })), Boolean(result?.links?.next));
    }
    return new Response(null, {status:400});
  } catch {
    return new Response(null, {status:502});
  }
}
