"use client";
import {ticketTerm} from "@/lib/interface-copy";


import { useCopy } from "@/lib/copy-client";
import {eventRead} from "./event-link";
import TicketDropdown from "./ticket-dropdown";
import { startCheckout } from "./checkout/cart";
import { useMemo, useTransition, useEffect, useState, useRef } from "react";
import {matchSeat} from "@/lib/seat-match";
import SeatMap, {usePlan} from "./seat-map";
import Link from "next/link";
import {fixtureName,matchDate,venueLine,type Fixture} from "@/lib/catalog";
import { ArrowDownWideNarrow, ArrowUpNarrowWide, Ticket, X, ArrowRight, Armchair, Trophy, CalendarDays, MapPin, Minus, Plus, ChevronDown, ChevronLeft, RotateCcw, ChevronRight, Info } from "lucide-react";
import { localize, type Locale } from "@/lib/locale";

type Listing = {
  notes:string[];color:string;together:number;categoryId:string;blockId:string;section:string;id: string; category: string; block: string; row: string; type: string;
  quantity: number; split: number[]; label: string; currency: string; amount: number;
};

const sizes=(x:Listing)=>x.split.length?x.split:Array.from({length:Math.min(x.quantity,50)},(_,i)=>i+1);
const maximum=(x:Listing)=>x.notes.some(n=>/not seated together/i.test(n))?1:
    x.together || (x.notes.some(n=>/all tickets seated together/i.test(n))?x.quantity:0);

export default function TicketOptions({fixture,lang,logos}:{fixture:Fixture;lang:Locale;logos:(string|null)[]}){
  const ui = useCopy("ticket-options");
  const id=fixture.event_id, venue=fixture.stadium_name, name=fixtureName(fixture,lang,ui);
  const date=matchDate(fixture,lang,ui);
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
  const t = (ar: string, en: string) => ui(localize(lang, ar, en));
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
        const response = await eventRead(`/api/event-inventory/${encodeURIComponent(id)}?lang=${lang}`);
        const payload = await response.json();
        if (controller.signal.aborted) return;
        if (response.ok) {
          if(!Array.isArray(payload.tickets))throw new Error("Invalid event inventory");
          setListings(payload.tickets.filter((row:Listing)=>row?.id).map((row:Listing)=>({
            ...row,
            blockId:row.blockId??"", categoryId:row.categoryId??"", section:row.section??"",
            block:row.block??"", category:row.category??"", currency:row.currency??"",
            notes:Array.isArray(row.notes)?row.notes.filter(n=>typeof n==="string"):[],
            split:Array.isArray(row.split)?row.split:[],
          })));
          setStatus("ready");
        } else if (payload.refreshing && attempt < 5) {
          timer = setTimeout(() => load(attempt + 1), [750,1250,2000,3500,5000][attempt]);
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

  const ticketLabel=(value:string)=>ticketTerm(value,lang,ui);
  const {groups,types,priceRows}=useMemo(()=>{
    const groups=new Map<string,{first:Listing;count:number}>();
    const types=new Set<string>();
    const byPrice=new Map<number,Listing>();
    for(const row of listings){
      if(row.category){
        const group=groups.get(row.category);
        if(group)group.count++;
        else groups.set(row.category,{first:row,count:1});
      }
      if(row.type)types.add(row.type);
      if(row.amount>0 && !byPrice.has(row.amount))byPrice.set(row.amount,row);
    }
    return {groups,types:[...types],priceRows:[...byPrice.values()].sort((a,b)=>a.amount-b.amount)};
  },[listings]);
  const categories=[...groups.keys()];
  const mapped=useMemo(()=>listings.map(x=>({...x,...matchSeat(x,plan)})),[listings,plan]);
  const offers=useMemo(()=>mapped.filter(x=>(!category||category===x.category)&&(!kind||x.type===kind)&&
    (!cap||x.amount<=cap)&&(!seats||sizes(x).includes(seats))&&(!together||maximum(x)>=Math.max(2,seats))),[mapped,category,kind,cap,seats,together]);
  const available=new Set(offers.map(x=>x.key).filter(Boolean));
  const visible=useMemo(()=>offers.filter(x=>!section||section===x.key).sort((a,b)=>
    a.currency.localeCompare(b.currency) || (sort==="low"?1:-1)*(a.amount-b.amount)),[offers,section,sort]);
  const money=useMemo(()=>new Map([...new Set(listings.map(x=>x.currency))].filter(c=>/^[A-Z]{3}$/.test(c))
    .map(currency=>[currency,new Intl.NumberFormat(lang==="ar"?"ar-AE":"en-GB",{style:"currency",currency})])),[lang,listings]);
  const currency=(x:Listing,n=1)=>x.amount>0 && /^[A-Z]{3}$/.test(x.currency)?
    money.get(x.currency)!.format(x.amount*n):x.label;
  function reset(){setMoreFilters(false);setTogether(false);setKind("");setCap(0);setCounts({});setCategory("");setSeats(0);setSection("");select("");preview(null)}
  function choose(key:string){setSection(section===key?"":key);select("");preview(null)}
  const active=hover ?? (section||visible.find(x=>x.id===selected)?.key);
  const dot=(x:Listing)=>/^rgba?\([\d., ]+\)$|^#[a-f0-9]{6}$/i.test(x.color)?x.color:
    `hsl(${(categories.indexOf(x.category)*137+197)%360} 76% 72%)`;
  function changeCategory(value:string){setCategory(value);setSection("");select("")}
  function applyQuantity(){
    setSeats(draft);
    setTogether(paired && draft!==1);
    setSection("");
    setCounts({});
    select("");
    dialog.current?.close();
  }
  function picker(){setDraft(seats);setPaired(together);dialog.current?.showModal()}
  const item=listings.find(x=>counts[x.id]>0);
  const offerCount=(n:number)=>t("العروض المتاحة ({count})",n===1?"{count} listing":"{count} listings").replace("{count}",String(n));
  const ticketCount=seats===0?t("أي عدد","Any quantity"):t(
    seats===1?"تذكرة واحدة":seats===2?"تذكرتان":seats<=10?"{count} تذاكر":"{count} تذكرة",
    seats===1?"{count} ticket":"{count} tickets"
  ).replace("{count}",String(seats));
  const qty=item?counts[item.id]:0;
  return <>
    <dialog ref={dialog} className="quantity-dialog" aria-labelledby="qty-title" aria-describedby="picker-match">
      <div className="picker-banner">
        <button type="button" className="dismiss-picker" aria-label={t("إغلاق","Close")} onClick={()=>dialog.current?.close()}><X/></button>
        <div className="picker-teams">
          {logos.map((src,i)=>src && <img key={i} src={src} alt="" width="42" height="42"/>)}
          <span>{fixture.tournament_name}</span>
        </div>
        <p id="picker-match">{name}</p>
        <div className="picker-meta"><span>{date.full}</span>{fixture.stadium_name && <span>{fixture.stadium_name}</span>}</div>
      </div>
      <div className="picker-content">
        <h2 id="qty-title">{t("كم تذكرة تريد؟","How many tickets?")}</h2>
        <div className="picker-options" role="group" aria-labelledby="qty-title">
          {[1,2,3,4,5,0].map(n=><button key={n} type="button"
            aria-pressed={n===5?draft>=5:draft===n}
            aria-label={n===5?t("خمس تذاكر أو أكثر","Five or more tickets"):undefined}
            onClick={()=>setDraft(n===5?Math.max(5,draft):n)}>
            {n===0?t("أي عدد","Any"):n===5?<bdi dir="ltr">5+</bdi>:n}
          </button>)}
        </div>
        {draft>=5 && <div className="picker-extra">
          <span>{t("عدد التذاكر","Ticket quantity")}</span>
          <div dir="ltr">
            <button aria-label={t("إنقاص","Decrease")} onClick={()=>setDraft(draft-1)}><Minus/></button>
            <output>{draft}</output>
            <button aria-label={t("زيادة","Increase")} disabled={draft>=50} onClick={()=>setDraft(draft+1)}><Plus/></button>
          </div>
        </div>}
        <label className="picker-seating">
          <Armchair aria-hidden="true"/>
          <span>{t("مقاعد متجاورة","Sit together")}
            <small>{draft===1?t("متاح عند اختيار تذكرتين أو أكثر","Available for two or more tickets"):t("اعرض فقط التذاكر التي تضمن مقاعد متجاورة","Only show listings with adjacent seats")}</small>
          </span>
          <input type="checkbox" role="switch" checked={paired && draft!==1} disabled={draft===1}
            onChange={e=>setPaired(e.target.checked)}/>
        </label>
        <button className="qty-continue" onClick={applyQuantity}>{t("عرض التذاكر","Show tickets")}<ArrowRight/></button>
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
        <span className="match-competition"><Trophy/>{fixture.tournament_name}</span>
        <h1>{name}</h1>
        <p><bdi><CalendarDays/>{date.full}</bdi><bdi><MapPin/>{venueLine(fixture,lang)}</bdi></p>
      </div>
      <Link href={`/${lang}/request-ticket?event=${id}&quantity=${seats||2}`} className="event-help" aria-label={t("مساعدة الحجز","Ticket assistance")}><Info/><span>{t("مساعدة الحجز","Ticket assistance")}</span></Link>
    </header>
    <div className="ticket-market" data-raised={raised}>
      <div className="map-pane">
        <div className="category-bar">
          <button aria-label={t("السابق","Previous")} onClick={()=>rail.current?.scrollBy({left:lang==="ar"?230:-230,behavior:"smooth"})}><ChevronLeft/></button>
          <div ref={rail}>{categories.map(c=><button key={c} aria-pressed={c===category} onClick={()=>changeCategory(c===category?"":c)}>
            <i style={{background:dot(groups.get(c)!.first)}}/>{c} ({groups.get(c)!.count})</button>)}</div>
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
          <h2><span className="desktop-title" aria-live="polite">{status==="loading"?t("التذاكر","Tickets"):offerCount(visible.length)}</span>
          <span className="mobile-count">{offerCount(visible.length)}</span>
          <label><input type="checkbox" checked={together} onChange={e=>{setTogether(e.target.checked);setSection("");if(e.target.checked && item && maximum(item)<Math.max(2,qty))setCounts({})}}/>{t("مقاعد متجاورة","Sit together")}</label></h2>
          <div className="offer-filters" data-open={moreFilters}>
            <button data-active={seats>0} onClick={picker}>{ticketCount} <ChevronDown/></button>
            <TicketDropdown label={t("السعر","Price")} value={String(cap)}
              options={[{value:"0",label:t("السعر","Price")},...priceRows.map(row=>({
                value:String(row.amount),label:t("حتى ","Up to ")+currency(row)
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
            <button className="price-order" onClick={()=>setSort(sort==="low"?"high":"low")}>
              {sort==="low"?<ArrowUpNarrowWide/>:<ArrowDownWideNarrow/>}
              {sort==="low"?t("الأقل سعراً","Lowest first"):t("الأعلى سعراً","Highest first")}
            </button>
          </div>
          <small className="reset-offers"><button onClick={reset}>{t("مسح الفلاتر","Reset filters")}</button></small>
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
              maximum(x)>1?t("حتى {count} مقاعد متجاورة","Up to {count} seats together").replace("{count}",String(maximum(x))):"";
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
