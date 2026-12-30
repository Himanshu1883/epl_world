import { getCopy } from "@/lib/copy-server";
import {Editorial} from "../editorial";
import Link from "next/link";
import { Shield } from "lucide-react";
import { clubsFor } from "@/lib/catalog-server";
import { localize, localizedPath, type Locale } from "@/lib/locale";
import { ClubGrid } from "../catalog-components";

export async function generateMetadata({ params }: { params: Promise<{ lang: Locale }> }) {
  const ui = await getCopy("top-teams-tickets");
  return { title: ui(localize((await params).lang, "تذاكر الأندية", "Top team tickets")) };
}

export default async function Teams({ params, searchParams }: {
  params: Promise<{ lang: Locale }>; searchParams: Promise<{ page?: string }>;
}) {
  const ui = await getCopy("top-teams-tickets");
  const { lang } = await params;
  const { page } = await searchParams;
  const current = Math.max(1, Number.parseInt(page || "1", 10) || 1);
  const t = (ar: string, en: string) => ui(localize(lang, ar, en));
  const path = localizedPath(lang, "/top-teams-tickets");
  const result = await clubsFor(lang, 32, undefined, current).catch(() => undefined);
  return <div className="shell inner-page">
    <Editorial lang={lang} slug="top-teams-tickets"/>
    <div className="directory-content">
      {result?.data.length ? <ClubGrid lang={lang} clubs={result.data} /> :
        <div className="empty"><Shield size={24} />{result === undefined ? t("يتعذّر تحميل قائمة الأندية حالياً.", "The team directory is temporarily unavailable.") : t("لا توجد أندية في هذه الصفحة.", "No teams on this page.")}</div>}
      {(result?.links?.next || current > 1) && <nav className="pagination" aria-label={t("صفحات الأندية", "Team pages")}>
        {current > 1 && <Link className="outline-button" href={`${path}?page=${current - 1}`}>{t("السابق", "Previous")}</Link>}
        {result?.links?.next && <Link className="outline-button" href={`${path}?page=${current + 1}`}>{t("التالي", "Next")}</Link>}
      </nav>}
    </div>
  </div>;
}
