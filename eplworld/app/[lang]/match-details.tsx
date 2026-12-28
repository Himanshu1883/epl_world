import Link from "next/link";
import { ArrowLeft, CalendarDays, MapPin } from "lucide-react";
import { fixtureName, matchDate, venueLine, type Fixture } from "@/lib/catalog";
import { localize, localizedPath, type Locale } from "@/lib/locale";
import TicketOptions from "./ticket-options";
import PublicForm from "./public-form";

export default function MatchDetails({ fixture, lang }: { fixture: Fixture; lang: Locale }) {
  const t = (ar: string, en: string) => localize(lang, ar, en);
  const name = fixtureName(fixture, lang);
  const venue = venueLine(fixture, lang);
  const date = matchDate(fixture, lang).full;
  return <div className="shell inner-page">
    <Link href={localizedPath(lang, "/advance-search")} className="back"><ArrowLeft size={16} /> {t("جميع المباريات", "All matches")}</Link>
    <div className="match-hero">
      <p className="eyebrow"><bdi>{fixture.tournament_name}</bdi></p>
      <h1><bdi>{name}</bdi></h1>
      <div className="match-meta"><span><CalendarDays size={18} />{date}{lang === "ar" && (fixture.event_date_utc || fixture.match_date) && " · بتوقيت الإمارات"}</span>
        <span><MapPin size={18} /><bdi>{venue || t("سيُعلن اسم الملعب لاحقاً", "Venue to be confirmed")}</bdi></span></div>
    </div>
    <h2 className="detail-heading">{t("التذاكر المتاحة", "Available tickets")}</h2>
    <TicketOptions id={fixture.event_id} lang={lang} />
    <details className="request-panel">
      <summary>{t("اطلب مساعدة في العثور على تذاكر", "Request help finding tickets")}</summary>
      <p>{t("أخبرنا بعدد التذاكر التي تحتاجها. إرسال الطلب لا يحجز مقاعد.", "Tell us how many tickets you need. Submitting a request does not reserve seats.")}</p>
      <PublicForm kind="ticket" lang={lang} fixed={{ event_id: fixture.event_id, event_name: name, event_date: date, venue }} />
    </details>
  </div>;
}
