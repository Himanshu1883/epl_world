import { notFound, redirect } from "next/navigation";
import { fixturePath, eventSlug, type Fixture } from "@/lib/catalog";
import { readCatalogItem } from "@/lib/catalog-server";
import type { Locale } from "@/lib/locale";
import MatchDetails from "../../match-details";

export default async function LegacyMatch({ params }: { params: Promise<{ id: string; lang: Locale }> }) {
  const { id, lang } = await params;
  if (!/^[a-zA-Z0-9_-]{1,160}$/.test(id)) notFound();
  const fixture = await readCatalogItem<Fixture>("events", id, lang);
  if (!fixture) notFound();
  if (eventSlug(fixture)) redirect(fixturePath(fixture, lang));
  return <MatchDetails fixture={fixture} lang={lang} />;
}
