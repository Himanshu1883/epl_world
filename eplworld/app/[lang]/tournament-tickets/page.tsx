import { getCopy } from "@/lib/copy-server";
import { pagesFor } from "@/lib/pages";
import { Trophy } from "lucide-react";
import { competitionsFor } from "@/lib/catalog-server";
import { localize, type Locale } from "@/lib/locale";
import { TournamentBanner, TournamentLinks } from "../tournament-page";

export async function generateMetadata({ params }: { params: Promise<{ lang: Locale }> }) {
  const ui = await getCopy("tournament-tickets");
  return { title: ui(localize((await params).lang, "تذاكر البطولات", "Tournament tickets")) };
}

export default async function Tournaments({ params }: { params: Promise<{ lang: Locale }> }) {
  const ui = await getCopy("tournament-tickets");
  const { lang } = await params;
  const t = (ar: string, en: string) => ui(localize(lang, ar, en));
  const [result, pages] = await Promise.all([competitionsFor(lang).catch(() => undefined), pagesFor(lang)]);
  const page = pages["tournament-tickets"];
  return <div className="club-page tournament-page">
    <TournamentBanner lang={lang} title={page?.title || t("بطولات كرة القدم", "Football tournaments")} description={page?.description}/>
    <div className="shell cup-directory">
      {page?.sections.map(s => <section key={s.key}><h2>{s.heading}</h2><p>{s.body}</p></section>)}
      {result?.data.length ? <TournamentLinks lang={lang} entries={result.data} /> :
        <div className="empty"><Trophy size={24} />{result === undefined ? t("يتعذّر تحميل البطولات حالياً.", "The tournament directory is temporarily unavailable.") : t("لا توجد بطولات في القائمة حالياً.", "There are no tournaments in the catalogue yet.")}</div>}
    </div>
  </div>;
}
