"use client";

import TicketDropdown from "./ticket-dropdown";
import { startCheckout } from "./checkout/cart";
import { useTransition, useEffect, useState, useRef } from "react";
import {matchSeat} from "@/lib/seat-match";
import SeatMap, {usePlan} from "./seat-map";
import Link from "next/link";
import {fixtureName,matchDate,venueLine,type Fixture} from "@/lib/catalog";
import { Ticket, X, Trophy, CalendarDays, MapPin, Minus, Plus, ChevronDown, ChevronLeft, RotateCcw, ChevronRight, Info } from "lucide-react";
import { localize, type Locale } from "@/lib/locale";

type Listing = {
  notes:string[];color:string;together:number;categoryId:string;blockId:string;section:string;id: string; category: string; block: string; row: string; type: string;
  quantity: number; split: number[]; label: string; currency: string; amount: number;
};

export default function TicketOptions({fixture,lang,logos}:{fixture:Fixture;lang:Locale;logos:(string|null)[]}){
  const id=fixture.event_id, venue=fixture.stadium_name, name=fixtureName(fixture,lang);
  const date=matchDate(fixture,lang);
  const [moreFilters,setMoreFilters]=useState(false);
  const [raised,setRaised]=useState(false);
  const [details,setDetails]=useState(false);
  const dragStart=useRef(0);
  const dialog=useRef<HTMLDialogElement>(null);
  const rail=useRef<HTMLDivElement>(null);
  const [draft,setDraft]=useState(2);
  const [paired,setPaired]=useState(false);
  const [together,setTogether]=useState(false);
  const [kind,setKind]=useState("");
  const [cap,setCap]=useState(0);
  const [busy,begin]=useTransition();
  const [failed,fail]=useState(false);
  const [counts,setCounts]=useState<Record<string,number>>({});
  useEffect(()=>{const d=dialog.current!;d.showModal();return ()=>d.close()},[]);
  const t = (ar: string, en: string) => localize(lang, ar, en);
  const [listings, setListings] = useState<Listing[]>([]);
  const [status, setStatus] = useState<"loading" | "ready" | "failed">("loading");
  const [seats,setSeats]=useState(0);
  const plan=usePlan(id);
  const [section,setSection]=useState("");
  const [hover,preview]=useState<string|null>(null);
  const [selected,select]=useState("");
  const [sort,setSort]=useState("low");
  const [category, setCategory] = useState("");
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    async function load(attempt = 0) {
      try {
        const response = await fetch(`/api/event-inventory/${encodeURIComponent(id)}?lang=${lang}`, { signal: controller.signal });
        const payload = await response.json();
        if (controller.signal.aborted) return;
        if (response.ok) {
          setListings(payload.tickets);
          setStatus("ready");
        } else if (payload.refreshing && attempt < 4) {
          timer = setTimeout(() => load(attempt + 1), 3000);
        } else {
          setStatus("failed");
        }
      } catch {
        if (!controller.signal.aborted) setStatus("failed");
      }
    }
    void load();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [id, lang, refresh]);

  const ticketLabel=(value:string)=>{
    if(lang!=="ar")return value;
    const labels:Record<string,string>={
      "e-ticket":"تذكرة إلكترونية","mobile ticket":"تذكرة جوّال","external transfer":"تحويل عبر منصة خارجية",
      "paper ticket":"تذكرة ورقية","mobile transfer":"تحويل إلى الجوّال",
      "all tickets seated together":"جميع المقاعد متجاورة","not seated together":"مقاعد متفرقة"
    };
    return labels[value.trim().toLowerCase()] || value;
  };
  const categories = [...new Set(listings.map(x=>x.category).filter(Boolean))];
  const types=[...new Set(listings.map(x=>x.type).filter(Boolean))];
  const prices=[...new Set(listings.map(x=>x.amount).filter(Boolean))].sort((a,b)=>a-b);
  const sizes=(x:Listing)=>x.split.length?x.split:Array.from({length:Math.min(x.quantity,50)},(_,i)=>i+1);
  const maximum=(x:Listing)=>x.notes.some(n=>/not seated together/i.test(n))?1:
    x.together || (x.notes.some(n=>/all tickets seated together/i.test(n))?x.quantity:0);
  const filtered=listings.filter(x=>(!category||category===x.category)&&(!kind||x.type===kind)&&
    (!cap||x.amount<=cap)&&(!seats||sizes(x).includes(seats))&&(!together||maximum(x)>=Math.max(2,seats)));
  const offers=filtered.map(x=>({...x,...matchSeat(x,plan)}));
  const available=new Set(offers.map(x=>x.key).filter(Boolean));
  const visible=offers.filter(x=>!section||section===x.key).sort((a,b)=>
    a.currency.localeCompare(b.currency) || (sort==="low"?1:-1)*(a.amount-b.amount));
  const currency=(x:Listing,n=1)=>x.amount>0 && /^[A-Z]{3}$/.test(x.currency)?
    new Intl.NumberFormat(lang==="ar"?"ar-AE":"en-GB",{style:"currency",currency:x.currency}).format(x.amount*n):x.label;
  function reset(){setMoreFilters(false);setTogether(false);setKind("");setCap(0);setCounts({});setCategory("");setSeats(0);setSection("");select("");preview(null)}
  function choose(key:string){setSection(section===key?"":key);select("");preview(null)}
  const active=hover ?? (section||visible.find(x=>x.id===selected)?.key);
  const cheap=listings.filter(x=>x.amount>0).sort((a,b)=>a.amount-b.amount)[0];
  const dot=(x:Listing)=>/^rgba?\([\d., ]+\)$|^#[a-f0-9]{6}$/i.test(x.color)?x.color:
    `hsl(${(categories.indexOf(x.category)*137+197)%360} 76% 72%)`;
  function changeCategory(value:string){setCategory(value);setSection("");select("")}
  const quantity=(n:number)=>n?String(n):t("أي عدد","Any");
  function picker(){setDraft(seats);setPaired(together);dialog.current?.showModal()}
  const item=listings.find(x=>counts[x.id]>0);
  const offerCount=(n:number)=>t(`العروض المتاحة (${n})`,`${n} ${n===1?"listing":"listings"}`);
  const ticketCount=seats===0?t("أي عدد","Any quantity"):t(
    seats===1?"تذكرة واحدة":seats===2?"تذكرتان":seats<=10?`${seats} تذاكر`:`${seats} تذكرة`,
    `${seats} ${seats===1?"ticket":"tickets"}`
  );
  const qty=item?counts[item.id]:0;
  return <>
    <dialog ref={dialog} className="quantity-dialog" aria-labelledby="qty-title">
      <header><div><h2 id="qty-title">{t("اختر تذاكرك","Choose your tickets")}</h2>
        <p>{name}</p></div>
        <button type="button" className="dismiss-picker" aria-label={t("إغلاق","Close")} onClick={()=>dialog.current?.close()}><X/></button>
      </header>
      <div className="qty-body">
        <div className="qty-box"><strong>{t("كم تذكرة تريد؟","How many tickets?")}</strong>
          <div dir="ltr"><button aria-label={t("إنقاص","Decrease")} disabled={!draft} onClick={()=>setDraft(draft-1)}><Minus/></button>
            <b>{quantity(draft)}</b><button aria-label={t("زيادة","Increase")} disabled={draft>=50} onClick={()=>setDraft(draft+1)}><Plus/></button></div>
        </div>
        <small>{t("أو اختر مباشرةً","Or choose quickly")}</small>
        <div className="qty-presets" dir="ltr">{[0,1,2,3,4,5].map(i=><button key={i} aria-pressed={draft===i} onClick={()=>setDraft(i)}>{quantity(i)}</button>)}</div>
        <label><input type="checkbox" checked={paired} onChange={e=>setPaired(e.target.checked)}/>{t("مقاعد متجاورة","Seated together")}</label>
        <button className="qty-continue" onClick={()=>{setSeats(draft);setTogether(paired);setSection("");setCounts({});select("");dialog.current?.close()}}>{t("متابعة","Continue")}</button>
      </div>
    </dialog>
    <header className="fixture-strip">
      <Link href={`/${lang}/advance-search`} aria-label={t("المباريات","Matches")}><ChevronLeft/></Link>
      <button className="mobile-fixture" aria-expanded={details} onClick={()=>setDetails(!details)}>
        {logos.some(Boolean) && <span>{logos.map((src,i)=>src && <img key={i} src={src} alt="" width="18" height="18"/>)}</span>}
        <strong>{name}<small>{date.kickoff ? [date.day+" "+date.month,date.kickoff,fixture.stadium_name].join(" · ") : date.full}</small></strong>
        <ChevronDown/>
      </button>
      <div className="fixture-summary">
        <span><Trophy/>{fixture.tournament_name}</span>
        <h1>{name}</h1>
        <p><CalendarDays/>{date.full}<MapPin/>{venueLine(fixture,lang)}</p>
      </div>
      {cheap && <div className="minimum"><small>{t("التذاكر من","Tickets from")}</small><b>{currency(cheap)}</b><small>{t("للتذكرة","per ticket")}</small></div>}
      <Link href={`/${lang}/request-ticket?event=${id}&quantity=${seats||2}`} className="event-help" aria-label={t("مساعدة الحجز","Ticket assistance")}><Info/><span>{t("مساعدة الحجز","Ticket assistance")}</span></Link>
    </header>
    <div className="ticket-market" data-raised={raised}>
      <div className="map-pane">
        <div className="category-bar">
          <button aria-label={t("السابق","Previous")} onClick={()=>rail.current?.scrollBy({left:lang==="ar"?230:-230,behavior:"smooth"})}><ChevronLeft/></button>
          <div ref={rail}>{categories.map(c=><button key={c} aria-pressed={c===category} onClick={()=>changeCategory(c===category?"":c)}>
            <i style={{background:dot(listings.find(x=>x.category===c)!)}}/>{c} ({listings.filter(x=>x.category===c).length})</button>)}</div>
          <button aria-label={t("التالي","Next")} onClick={()=>rail.current?.scrollBy({left:lang==="ar"?-230:230,behavior:"smooth"})}><ChevronRight/></button>
          <button aria-label={t("إعادة ضبط","Reset")} onClick={reset}><RotateCcw/></button>
        </div>
        <SeatMap {...{plan,lang,venue,available,choose,preview}} active={active?[active]:[]}/>
      </div>
      <section className="offers">
        <header>
          <button className="sheet-grip" aria-label={t("تغيير حجم قائمة التذاكر","Resize ticket list")} aria-pressed={raised}
            onPointerDown={e=>{dragStart.current=e.clientY;e.currentTarget.setPointerCapture(e.pointerId)}}
            onPointerUp={e=>{
              const delta=e.clientY-dragStart.current;
              setMoreFilters(false);setRaised(Math.abs(delta)<10?!raised:delta<0);
            }}
            onClick={e=>{if(e.detail===0){setMoreFilters(false);setRaised(!raised)}}}/>
          <h2><span className="desktop-title">{t("اختر تذاكرك","Select your tickets")}</span>
          <span className="mobile-count">{offerCount(visible.length)}</span>
          <label><input type="checkbox" checked={together} onChange={e=>{setTogether(e.target.checked);setSection("");if(e.target.checked && item && maximum(item)<Math.max(2,qty))setCounts({})}}/>{t("مقاعد متجاورة","Sit together")}</label></h2>
          <div className="offer-filters" data-open={moreFilters}>
            <button onClick={picker}>{ticketCount} <ChevronDown/></button>
            <TicketDropdown label={t("السعر","Price")} value={String(cap)}
              options={[{value:"0",label:t("السعر","Price")},...prices.map(n=>({
                value:String(n),label:t("حتى ","Up to ")+currency(listings.find(x=>x.amount===n)!)
              }))]} onChange={next=>{setCap(Number(next));setSection("")}}/>
            <button className="more-filters" aria-expanded={moreFilters} onClick={()=>{
              if(!moreFilters)setRaised(true);
              setMoreFilters(!moreFilters);
            }}>{t("الفلاتر","Filters")}{(kind||category||sort==="high")?" •":""}<ChevronDown/></button>
            <TicketDropdown label={t("نوع التذاكر","Ticket types")} value={kind}
              options={[{value:"",label:t("نوع التذاكر","Ticket types")},...types.map(value=>({value,label:ticketLabel(value)}))]}
              onChange={next=>{setKind(next);setSection("")}}/>
            <TicketDropdown label={t("الأقسام","Sections")} value={category}
              options={[{value:"",label:t("الأقسام","Sections")},...categories.map(value=>({value,label:value}))]}
              onChange={changeCategory}/>
            <button onClick={()=>setSort(sort==="low"?"high":"low")}>{sort==="low"?"↑":"↓"} {t("السعر","Price")}</button>
          </div>
          <small aria-live="polite"><span>{offerCount(visible.length)}</span> <button onClick={reset}>{t("مسح الفلاتر","Reset filters")}</button></small>
        </header>
        <div className="offer-scroll">
          {status==="loading"?<div className="loading-offers" role="status" aria-label={t("جارٍ التحميل","Loading")}>{[1,2,3,4].map(n=><div className="shimmer" key={n}/>)}</div>:
          !visible.length?<div className="empty"><Ticket/>{status==="failed"?t("تعذّر تحميل العروض","Unable to load offers"):listings.length?t("لا توجد عروض مطابقة","No matching offers"):t("لا تتوفّر تذاكر حالياً","No tickets listed yet")}
            <button className="outline-button" onClick={()=>{reset();if(status==="failed"||!listings.length){setStatus("loading");setRefresh(refresh+1)}}}>{listings.length?t("مسح الفلاتر","Reset filters"):t("إعادة المحاولة","Retry")}</button></div>:null}
          {section && <button className="outline-button" onClick={()=>choose(section)}>{visible[0]?.name} ×</button>}
          {visible.map(x=>{
            const options=[0,...sizes(x).filter(n=>n>0&&(!together||n<=maximum(x))).sort((a,b)=>a-b)];
            const count=options.includes(counts[x.id])?counts[x.id]:0;
            const adjust=(dir:number)=>{
              const n=dir===1 && count===0 && seats?seats:options[options.indexOf(count)+dir];
              fail(false);setCounts({[x.id]:n});if(n && window.matchMedia("(max-width:1000px)").matches)setRaised(true);
            };
            const seating=maximum(x)===1?t("مقاعد متفرقة","Seats not together"):
              maximum(x)>=x.quantity && maximum(x)>0?t("جميع المقاعد متجاورة","All tickets seated together"):
              maximum(x)>1?t(`حتى ${maximum(x)} مقاعد متجاورة`,`Up to ${maximum(x)} seats together`):"";
            const fields=[
              [t("القسم","Section"),[x.category,x.block && t("المدرج ","Block ")+x.block].filter(Boolean).join(" – ")||x.section],
              [t("المقاعد","Seating"),seating],
              [t("نوع التذكرة","Ticket type"),ticketLabel(x.type)],
              [t("الكميات المتاحة","Available quantities"),sizes(x).filter(n=>n>0).sort((a,b)=>a-b).join(lang==="ar"?"، ":", ")],
              [t("الصف","Row"),x.row],
              [t("موقع المقاعد","Seat location"),x.section && x.section!==x.block && x.section!==x.category?x.section:""]
            ];
            return <article key={x.id} data-picked={count>0} data-section={x.key} className={"listing"+(hover&&hover===x.key?" highlight":"")}
              onMouseEnter={()=>preview(x.key)} onMouseLeave={()=>preview(null)}>
              <div className="listing-line">
                <div><strong><i style={{background:dot(x)}}/>{x.category||t("تذكرة","Ticket")}{x.block && " · "+t("القسم ","Block ")+x.block.toUpperCase()}</strong>
                  <p>{[x.row && t("الصف ","Row ")+x.row,seating,ticketLabel(x.type)].filter(Boolean).join(" · ")}</p>
                  <button aria-expanded={selected===x.id} onClick={()=>{
                    if(selected!==x.id && window.matchMedia("(max-width:1000px)").matches)setRaised(true);
                    select(selected===x.id?"":x.id);
                  }}>
                    {selected===x.id?t("إخفاء التفاصيل","Close details"):t("عرض التفاصيل","View details")} <ChevronDown/>
                  </button>
                </div>
                <div className="unit-price"><strong><bdi>{currency(x)}</bdi></strong><small>{t("للتذكرة","per ticket")}</small></div>
                <div className="counter" dir="ltr"><button aria-label={t("إنقاص","Remove ticket")} disabled={busy||!count} onClick={()=>adjust(-1)}><Minus/></button><bdi>{count}</bdi>
                  <button aria-label={t("زيادة","Add ticket")} disabled={busy||count===options.at(-1)} onClick={()=>adjust(1)}><Plus/></button></div>
              </div>
              {selected===x.id && <div className="listing-details">
                <dl>{fields.map(([label,value])=>value?<div key={label}><dt>{label}</dt><dd>{value}</dd></div>:null)}</dl>
                {[...new Set(x.notes)].filter(note=>ticketLabel(note).toLowerCase()!==seating.toLowerCase()).map(note=><p key={note} dir="auto">{ticketLabel(note)}</p>)}
              </div>}
            </article>
          })}
        </div>
      </section>
    </div>
    {item && <div className="checkout-bar" role="region" aria-label={t("التذاكر المختارة","Selected tickets")}>
      <div aria-live="polite"><strong>{item.category}</strong>
        <small>{qty} × {currency(item)}</small>
        {failed && <small role="alert">{t("تعذّر التحقق من التذاكر. حاول مجدداً.","Couldn’t verify tickets. Please retry.")}</small>}
      </div>
      <bdi>{currency(item,qty)}</bdi>
      <button className="clear-pick" disabled={busy} aria-label={t("إزالة التذاكر","Clear selection")} onClick={()=>setCounts({})}><X/></button>
      <button disabled={busy} onClick={()=>begin(async()=>{
        fail(false);
        if(await startCheckout(lang,id,item.id,qty)===false)fail(true);
      })}>{busy?t("جارٍ التحقق…","Checking…"):t("إتمام الطلب","Checkout")}<ChevronRight/></button>
    </div>}
  </>;
}
