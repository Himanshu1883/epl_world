import {Editorial} from "../editorial";
import { localize, localizedPath, type Locale } from "@/lib/locale";
import type { CatalogQuery } from "@/lib/catalog-server";
import { FixtureExplorer } from "../catalog-components";

export async function generateMetadata({ params }: { params: Promise<{ lang: Locale }> }) {
  return { title: localize((await params).lang, "البحث عن المباريات", "Search fixtures") };
}

export default async function AdvanceSearch({ params, searchParams }: {
  params: Promise<{ lang: Locale }>; searchParams: Promise<CatalogQuery>;
}) {
  const { lang } = await params;
  const query = await searchParams;
  return <div className="shell inner-page">
    <Editorial lang={lang} slug="advance-search"/>
    <FixtureExplorer lang={lang} path={localizedPath(lang, "/advance-search")} scope={{ footballOnly: true }} query={query} filters />
  </div>;
}
