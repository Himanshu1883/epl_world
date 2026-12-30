import Link from "next/link";
import { cookies } from "next/headers";
import { Ticket, CalendarDays, MapPin, ArrowLeft, ArrowRight, Info, RefreshCw } from "lucide-react";
import { django } from "@/lib/django";
import { fixtureName, fixturePath, matchDate, venueLine, type Fixture } from "@/lib/catalog";
import { catalogImage, readCatalogItem } from "@/lib/catalog-server";
import { localize, type Locale } from "@/lib/locale";
import PublicForm from "../public-form";
import "./checkout.css";

type Props={params:Promise<{lang:Locale}>};
export async function generateMetadata({params}:Props){
  return {title:localize((await params).lang,"إتمام الطلب","Checkout"),robots:{index:false}};
}

async function loadCart(){
  const cookie=(await cookies()).get("epl-cart")?.value;
  if(!cookie || !/^[a-f0-9-]{36}\..+/i.test(cookie))return null;
  const response=await django("/api/cart/"+cookie.slice(0,36)+"/",{headers:{"X-Cart-Token":cookie.slice(37)}});
  if(response.status===404)return null;
  if(!response.ok)throw Error("Cart unavailable");
  return (await response.json()).data;
}

export default async function Checkout({params}:Props){
  const {lang}=await params;
  const t=(ar:string,en:string)=>localize(lang,ar,en);
  const cart=await loadCart().catch(()=>undefined);
  if(cart?.status!=="pending"){
    const retry=cart===undefined;
    return <div className="checkout-page checkout-empty">
      {retry?<RefreshCw/>:<Ticket/>}
      <h1>{retry?t("تعذّر تحميل التذاكر","Couldn’t load your tickets"):cart?t("انتهت صلاحية الاختيار","Selection no longer available"):t("لم تختر أي تذاكر بعد","No tickets selected")}</h1>
      <p>{retry?t("حاول تحميل تفاصيل طلبك مرة أخرى.","Try loading your selection again."):t("اختر مباراة ثم حدّد التذاكر التي تناسبك.","Choose a match and select your seats to get started.")}</p>
      <Link className="gold-button" href={retry?`/${lang}/checkout`:`/${lang}/advance-search`}>{retry?t("إعادة المحاولة","Try again"):t("تصفّح المباريات","Browse matches")}<ArrowRight/></Link>
    </div>;
  }
  const {ticket,quantity,price_details:prices}=cart;
  const f:Fixture=await readCatalogItem<Fixture>("events",cart.event.event_id,lang).catch(()=>null) || cart.event;
  const name=fixtureName(f,lang), date=matchDate(f,lang).full, venue=venueLine(f,lang);
  const cost=prices.without_booking_protect;
  const format=new Intl.NumberFormat(lang==="ar"?"ar-AE":"en-GB",{style:"currency",currency:cart.currency});
  const seat=[ticket.category,ticket.block,ticket.row && t("الصف ","Row ")+ticket.row,ticket.ticket_type].filter(Boolean).join(" · ");
  const fixed={event_id:f.event_id,event_name:name,event_date:date,venue,message:[seat,ticket.ticket_id,cart.cart_id].join(" · ")};
  const logos=[catalogImage(f.team_image_a),catalogImage(f.team_image_b)].filter((src):src is string=>!!src);
  const translations:Record<string,string>={
    "e-ticket":"تذكرة إلكترونية","mobile ticket":"تذكرة جوّال","external transfer":"تحويل عبر منصة خارجية",
    "paper ticket":"تذكرة ورقية","mobile transfer":"تحويل إلى الجوّال",
    "all tickets seated together":"جميع المقاعد متجاورة","not seated together":"مقاعد متفرقة"
  };
  const label=(text:string)=>lang==="ar"?translations[text.trim().toLowerCase()]||text:text;
  const location=[ticket.block && t("القسم ","Block ")+ticket.block,ticket.row && t("الصف ","Row ")+ticket.row].filter(Boolean).join(" · ");
  const fees=[
    [t("الضرائب والرسوم","Taxes and fees"),Number(cost.tax_fees)],
    [t("رسوم التوصيل","Delivery"),Number(cost.delivery_fee)]
  ] as const;
  return <div className="checkout-page">
    <div className="checkout-heading">
      <h1>{t("إتمام الطلب","Checkout")}</h1>
      <Link href={fixturePath(f,lang)}><ArrowLeft/>{t("تعديل التذاكر","Change tickets")}</Link>
    </div>
    <div className="checkout-grid">
      <aside aria-label={t("ملخّص الطلب","Order summary")}>
        <header>
          <div className="checkout-teams">
            {logos.length?logos.map((src,i)=><img key={i} src={src} alt="" width="40" height="40"/>):<Ticket/>}
            <span>{f.tournament_name}</span>
          </div>
          <h2>{name}</h2>
          <p><CalendarDays/>{date}</p><p><MapPin/>{venue}</p>
        </header>
        <div className="checkout-seat">
          <h3><Ticket/><bdi>{ticket.category||t("تذاكر المباراة","Match tickets")}</bdi></h3>
          {location && <p>{location}</p>}
          <p>{[ticket.ticket_type,ticket.seat_arrangement].filter(Boolean).map(label).join(" · ")}</p>
          {ticket.restrictions?.map((note:string)=><p key={note} dir="auto">{label(note)}</p>)}
          {!!ticket.benefits?.length && <details><summary>{t("مزايا التذاكر","Ticket benefits")}</summary>
            {ticket.benefits.map((note:string)=><p key={note} dir="auto">{label(note)}</p>)}</details>}
        </div>
        <dl className="checkout-cost">
          <div><dt>{t("التذاكر","Tickets")} <bdi dir="ltr">{quantity} × {format.format(prices.unit_price)}</bdi></dt><dd>{format.format(cost.ticket_price)}</dd></div>
          {fees.map(([title,value])=>value!==0 && <div key={title}><dt>{title}</dt><dd>{format.format(value)}</dd></div>)}
          <div className="checkout-total"><dt>{t("الإجمالي التقديري","Estimated total")}</dt><dd>{format.format(cost.payment_price)}</dd></div>
        </dl>
      </aside>
      <section className="checkout-contact">
        <h2>{t("بيانات التواصل","Contact details")}</h2>
        <p>{t("سنتواصل معك لتأكيد توفّر التذاكر والسعر النهائي.","We’ll contact you to confirm availability and the final price.")}</p>
        <PublicForm key={cart.cart_id} kind="ticket" lang={lang} fixed={fixed} quantity={quantity}/>
        <div className="checkout-notice"><Info/>{t("إرسال الطلب لا يحجز المقاعد ولا يتطلّب أي دفعة.","No payment is taken and no seats are reserved when you send a request.")}</div>
      </section>
    </div>
  </div>;
}
