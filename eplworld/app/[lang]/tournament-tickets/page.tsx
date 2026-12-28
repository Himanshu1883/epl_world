import {Editorial} from "../editorial";
import { Trophy } from "lucide-react";
import { competitionsFor } from "@/lib/catalog-server";
import { localize, type Locale } from "@/lib/locale";
import { CompetitionGrid } from "../catalog-components";

export async function generateMetadata({ params }: { params: Promise<{ lang: Locale }> }) {
  return { title: localize((await params).lang, "تذاكر البطولات", "Tournament tickets") };
}

export default async function Tournaments({ params }: { params: Promise<{ lang: Locale }> }) {
  const { lang } = await params;
  const t = (ar: string, en: string) => localize(lang, ar, en);
  const result = await competitionsFor(lang).catch(() => undefined);
  return <div className="shell inner-page">
    <Editorial lang={lang} slug="tournament-tickets"/>
    <div className="directory-content">
      {result?.data.length ? <CompetitionGrid lang={lang} competitions={result.data} /> :
        <div className="empty"><Trophy size={24} />{result === undefined ? t("يتعذّر تحميل البطولات حالياً.", "The tournament directory is temporarily unavailable.") : t("لا توجد بطولات في القائمة حالياً.", "There are no tournaments in the catalogue yet.")}</div>}
    </div>
  </div>;
}
