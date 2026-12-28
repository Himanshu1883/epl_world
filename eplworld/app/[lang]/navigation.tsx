"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { ChevronDown, ChevronRight, ChevronLeft, X } from "lucide-react";
import { localize, localizedPath, type Locale } from "@/lib/locale";

type Kind = "matches" | "clubs" | "tournaments";
type Item = {id:string; label:string; href:string; image?:string; date?:string};
type Panel = {kind:Kind; parent?:Item; tournament?:string};

function Column({lang, panel, selected, choose, back, close}: {
  lang:Locale; panel:Panel; selected?:string; choose:(item:Item)=>void; back:()=>void; close:()=>void;
}) {
  const {kind, parent, tournament} = panel;
  const t = (ar:string,en:string) => localize(lang,ar,en);
  const [items,setItems] = useState<Item[]>([]);
  const [page,setPage] = useState(1);
  const [status,setStatus] = useState<"loading"|"error"|"more"|"done">("loading");
  const [retry,setRetry] = useState(0);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const paths = {matches:"/advance-search",clubs:"/top-teams-tickets",tournaments:"/tournament-tickets"};
  const heading = {matches:t("المباريات القادمة","Upcoming matches"),clubs:t("الأندية","Clubs"),tournaments:t("البطولات","Tournaments")};
  useEffect(()=>{
    const controller = new AbortController();
    const q = new URLSearchParams({lang,kind,page:String(page)});
    if (tournament) q.set("tournament",tournament);
    if (parent && kind==="matches") q.set("club",parent.id);
    fetch("/api/navigation?"+q, {signal:controller.signal}).then(async res=>{
      if (!res.ok) throw Error();
      const data = await res.json();
      if (controller.signal.aborted) return;
      setItems(old=>page===1 ? data.items : [...old,...data.items]);
      setStatus(data.next?"more":"done");
    }).catch(()=>{ if (!controller.signal.aborted) setStatus("error"); });
    return ()=>controller.abort();
  },[lang,kind,tournament,parent,page,retry]);
  useEffect(()=>()=>clearTimeout(timer.current),[]);
  return <section className="menu-column">
    <div className="menu-caption">
      {parent && <button className="menu-back" onClick={back} aria-label={t("رجوع","Back")}><ChevronLeft size={18}/></button>}
      <strong>{heading[kind]}</strong>
      <button className="menu-close" onClick={close} aria-label={t("إغلاق","Close")}><X size={17}/></button>
    </div>
    <div className="menu-scroll" tabIndex={-1}>
      {items.map(item=> kind==="matches" ?
        <Link key={item.id} href={item.href} prefetch={false} onClick={close}>
          <bdi>{item.label}</bdi><small>{item.date}</small>
        </Link> :
        <button key={item.id} aria-expanded={selected===item.id}
          onPointerEnter={e=>{
            if(e.pointerType==="mouse") timer.current=setTimeout(()=>choose(item),140);
          }}
          onPointerLeave={()=>clearTimeout(timer.current)}
          onClick={e=>{
            clearTimeout(timer.current);
            const next = e.currentTarget.closest("section");
            choose(item);
            if(e.detail===0) requestAnimationFrame(()=>{
              next?.nextElementSibling?.querySelector<HTMLElement>(".menu-scroll")?.focus();
            });
          }}>
          {item.image && <img loading="lazy" src={item.image} alt="" />}
          <bdi>{item.label}</bdi><ChevronRight size={15}/>
        </button>)}
      {status==="loading" && <p role="status">{t("جارٍ التحميل…","Loading…")}</p>}
      {status==="done" && !items.length && <p>{t("لا توجد نتائج حالياً","No results available")}</p>}
      {status==="error" && <button onClick={()=>{setStatus("loading");setRetry(retry+1)}}>{t("إعادة المحاولة","Retry")}</button>}
      {status==="more" && <button onClick={()=>{setStatus("loading");setPage(page+1)}}>{t("عرض المزيد","Load more")}</button>}
    </div>
    <Link className="menu-all" href={parent?.href || localizedPath(lang,paths[kind])} onClick={close}>
      {parent?.label || t("عرض الكل","View all")} <ChevronRight size={16}/>
    </Link>
  </section>;
}

export default function Navigation({lang}:{lang:Locale}) {
  const t = (ar:string,en:string) => localize(lang,ar,en);
  const labels = {matches:t("المباريات","Matches"),clubs:t("الأندية","Clubs"),tournaments:t("البطولات","Tournaments")};
  const [panels,setPanels] = useState<Panel[]>([]);
  const nav = useRef<HTMLElement>(null);
  const delay = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const active = panels[0]?.kind;
  function close(){clearTimeout(delay.current);setPanels([])}
  useEffect(()=>{
    function outside(e:PointerEvent){if(!nav.current?.contains(e.target as Node)) close()}
    document.addEventListener("pointerdown",outside);
    return ()=>{clearTimeout(delay.current);document.removeEventListener("pointerdown",outside)};
  },[]);
  return <nav ref={nav} className="catalog-nav" aria-label={t("القائمة الرئيسية","Main navigation")}
    onPointerEnter={()=>clearTimeout(delay.current)}
    onPointerLeave={e=>{if(e.pointerType==="mouse") delay.current=setTimeout(close,220)}}
    onBlur={e=>{if(e.relatedTarget && !e.currentTarget.contains(e.relatedTarget)) close()}}
    onKeyDown={e=>{if(e.key==="Escape"){nav.current?.querySelector<HTMLButtonElement>(".menu-trigger[aria-expanded=true]")?.focus();close()}}}>
    {(Object.keys(labels) as Kind[]).map(kind=>
      <div className="menu-root" key={kind}>
        <button className="menu-trigger" aria-expanded={active===kind}
          onPointerEnter={e=>{if(e.pointerType==="mouse" && active!==kind)setPanels([{kind}])}}
          onClick={e=>{if(active===kind && (e.detail===0 || !matchMedia("(hover:hover)").matches)) close();else setPanels([{kind}])}}>
          {labels[kind]}<ChevronDown size={14}/>
        </button>
        {active===kind && <div className="menu-panel">
          {panels.map((panel,i)=><Column key={panel.kind+":"+panel.tournament+":"+panel.parent?.id}
            lang={lang} panel={panel} selected={panels[i+1]?.parent?.id} close={close}
            back={()=>setPanels(panels.slice(0,i))}
            choose={item=>{
              if(panels[i+1]?.parent?.id===item.id)return;
              const next:Panel = panel.kind==="tournaments" ? {kind:"clubs",parent:item,tournament:item.id} :
                {kind:"matches",parent:item,tournament:panel.tournament};
              setPanels([...panels.slice(0,i+1),next]);
            }}/>)}
        </div>}
      </div>)}
    <Link href={localizedPath(lang,"/trackorder")} onPointerEnter={close} onClick={close}>{t("تتبّع الطلب","Track order")}</Link>
    <Link href={localizedPath(lang,"/faq")} onPointerEnter={close} onClick={close}>{t("المساعدة","Help")}</Link>
  </nav>;
}
