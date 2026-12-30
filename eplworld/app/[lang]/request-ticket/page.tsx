import { getCopy } from "@/lib/copy-server";
import Link from "next/link";
import { notFound } from "next/navigation";
import { fixtureName, fixturePath, matchDate, venueLine, type Fixture } from "@/lib/catalog";
import { readCatalogItem } from "@/lib/catalog-server";
import { localize, type Locale } from "@/lib/locale";
import { labelsFor } from "@/lib/pages";
import PublicForm from "../public-form";

type Props={params:Promise<{lang:Locale}>;searchParams:Promise<{event?:string;quantity?:string;notes?:string}>};
export async function generateMetadata({params}:Props){
  const ui = await getCopy("request-ticket");
  return {title:ui(localize((await params).lang,"طلب تذكرة","Request a ticket")),robots:{index:false}};
}
export default async function RequestTicket({params,searchParams}:Props){
  const ui = await getCopy("request-ticket");
  const {lang}=await params;
  const q=await searchParams;
  const t=(ar:string,en:string)=>ui(localize(lang,ar,en));
  if(q.event && (typeof q.event!=="string" || !/^[\w-]{1,64}$/.test(q.event)))notFound();
  const f=q.event?await readCatalogItem<Fixture>("events",q.event,lang):null;
  if(q.event&&!f)notFound();
  const fixed=f?{event_id:f.event_id,event_name:fixtureName(f,lang,ui),event_date:matchDate(f,lang,ui).full,venue:venueLine(f,lang)}:undefined;
  return <div className="shell inner-page request-ticket-page">
    <Link className="back" href={f?fixturePath(f,lang):`/${lang}/advance-search`}>{f?t("العودة إلى المباراة","Back to match"):t("المباريات","Matches")}</Link>
    <div className="match-hero">
      <h1>{t("طلب تذكرة","Request a ticket")}</h1>
      {fixed && <><h2>{fixed.event_name}</h2><p>{fixed.event_date} · {fixed.venue}</p></>}
    </div>
    <p>{t("أدخل بياناتك وتفضيلاتك. إرسال الطلب لا يحجز مقعداً ولا يتطلّب الدفع.","Share your contact details and seating preferences. A request doesn’t reserve seats or require payment.")}</p>
    <PublicForm kind="ticket" lang={lang} labels={await labelsFor(lang,"support")} fixed={fixed}
      quantity={Math.max(1,Math.min(50,Math.trunc(Number(q.quantity))||2))}
      notes={typeof q.notes==="string"?q.notes.slice(0,500):""}/>
  </div>;
}
