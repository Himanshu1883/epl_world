import { useServerCopy } from "@/lib/copy-server";
import { catalogImage } from "@/lib/catalog-server";
import "../event.css";
import Link from "next/link";
import { Headset, MapPinned, TicketCheck, Languages, Smartphone, Mail, ShieldCheck, ArrowUpRight, Tickets } from "lucide-react";
import type { Fixture } from "@/lib/catalog";
import { localize, type Locale } from "@/lib/locale";
import TicketOptions from "./ticket-options";

export default function MatchDetails({ fixture, lang }: { fixture: Fixture; lang: Locale }) {
  const ui = useServerCopy("match-details");
  const t = (ar: string, en: string) => ui(localize(lang, ar, en));
  const benefits = [
    [Headset,t("دعم المشجّعين","Fan support")],
    [MapPinned,t("مخططات الملاعب","Stadium maps")],
    [TicketCheck,t("تتبّع الطلبات","Order tracking")],
    [Languages,t("بالعربية والإنجليزية","Arabic & English")],
  ] as const;
  const payments=[["visa","Visa"],["mastercard","Mastercard"],["google-pay","Google Pay"],["apple-pay","Apple Pay"]];
  return <div className="shell inner-page event-detail">
    <div className="event-viewport">
      <TicketOptions key={fixture.event_id} fixture={fixture} lang={lang}
        logos={[catalogImage(fixture.team_image_a),catalogImage(fixture.team_image_b)]} />
    </div>
    <section className="booking-band">
      <h2>{t("لماذا تحجز معنا؟","Why book with us?")}</h2>
      <ul>{benefits.map(([Icon,label])=><li key={label}><Icon/>{label}</li>)}</ul>
    </section>
    <section className="booking-info" aria-label={t("معلومات الحجز","Booking information")}>
      <div><h3>{t("استلام التذاكر","Ticket delivery")}</h3>
        <div><span><Smartphone/><Mail/></span><p>{t("راجع طريقة التسليم في العرض. قد تصلك التذكرة بالبريد الإلكتروني أو عبر تطبيق النادي.","Check the listing for delivery details. Tickets may arrive by email or through the club’s app.")}</p></div>
      </div>
      <div><h3>{t("حماية بياناتك","Keeping your details safe")}</h3>
        <div><span><ShieldCheck/></span><p>{t("لا تُرسل بيانات البطاقة أو رموز التحقّق مع طلبك. ","Keep card details and verification codes out of your request. ")}<Link href={`/${lang}/privacy-policy`}>{t("سياسة الخصوصية","Privacy policy")}</Link></p></div>
      </div>
      <div><h3>{t("طرق الدفع","Payment methods")}</h3>
        <div><span dir="ltr">{payments.map(([file,label])=><img key={file} src={`/payments/${file}.svg`} width="54" height="36" alt={label}/>)}</span>
          <p>{t("الدفع الإلكتروني غير متاح حالياً. لا يلزم الدفع لتقديم طلب.","Online checkout is currently unavailable. No payment is needed to request tickets.")}</p></div>
      </div>
    </section>
    <section className="ticket-invite">
      <Tickets/>
      <div><h2>{t("تحتاج إلى تذاكر أخرى؟","Need different tickets?")}</h2>
        <p>{t("أخبرنا بعدد التذاكر ومكان الجلوس الذي تفضّله لهذه المباراة.","Tell us how many tickets you need and where you’d like to sit for this match.")}</p></div>
      <Link className="gold-button" href={`/${lang}/request-ticket?event=${encodeURIComponent(fixture.event_id)}`}>{t("اطلب تذكرة","Request a ticket")}<ArrowUpRight/></Link>
    </section>
  </div>;
}
