"use client";

import { useCopy } from "@/lib/copy-client";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Check, ChevronDown, MapPin, Search, Shield, Ticket, X } from "lucide-react";
import { localizedPath, type Locale } from "@/lib/locale";
import MatchDate from "./match-date";

type Field = "q" | "city" | "date";
type Choice = {label:string; value?:string; detail?:string; image?:string|null; date?:string};
type Props = {lang:Locale; today:string; clubs:Choice[]; cities:Choice[]};

function Suggestions({name,lang,choices,open,setActive}:{
  name:"q"|"city"; lang:Locale; choices:Choice[]; open:boolean; setActive:(field:Field|null)=>void;
}) {
  const ui = useCopy("match-finder");
  const ar = lang==="ar";
  const city = name==="city";
  const id = "finder-"+name;
  const input = useRef<HTMLInputElement>(null);
  const [text,setText] = useState("");
  const [index,setIndex] = useState(-1);
  const [results,setResults] = useState<{query:string; items:Choice[]} | null>(null);
  const query = text.trim().toLowerCase();
  const search = open && !city && query.length>=2;
  const label = city ? (ui(ar?"المدينة":"City")) : (ui(ar?"النادي أو المباراة":"Team or match"));
  const placeholder = city ? (ui(ar?"كل المدن":"Any city")) : (ui(ar?"ابحث عن نادٍ أو مباراة":"Search teams or matches"));
  const Icon = city ? MapPin : Search;
  const local = choices.filter(c=>[c.label,c.value].some(v=>v?.toLowerCase().includes(query)));
  const matches = search && results?.query===query ? results.items : [];
  const options = city ? local : [...local.slice(0,6),...matches];
  const active = options[index];

  useEffect(()=>{
    if (!search) return;
    const controller = new AbortController();
    const timer = setTimeout(async()=>{
      try {
        const params = new URLSearchParams({lang,kind:"matches",q:query});
        const res = await fetch("/api/navigation?"+params,{signal:controller.signal});
        if (!res.ok) throw Error();
        const data = await res.json();
        if (!controller.signal.aborted) setResults({query,items:data.items});
      } catch {
        if (!controller.signal.aborted) setResults({query,items:[]});
      }
    },250);
    return ()=>{clearTimeout(timer);controller.abort()};
  },[lang,query,search]);

  function choose(choice:Choice) {
    setText(choice.label);
    setIndex(-1);
    setActive(null);
  }
  function show() {
    if (!open) {setIndex(-1);setActive(name)}
  }
  return <div className={"finder-field finder-"+name} data-open={open}>
    <label className="finder-control">
      <Icon size={21}/>
      <span className="finder-copy">
        <strong>{label}</strong>
        <input ref={input} aria-label={label} role="combobox" aria-expanded={open}
          aria-controls={open?id:undefined} aria-autocomplete="list"
          aria-activedescendant={open && active?id+"-"+index:undefined}
          placeholder={placeholder} maxLength={100} autoComplete="off" enterKeyHint="search"
          value={text} onClick={show} onFocus={show}
          onChange={e=>{setText(e.target.value);setIndex(-1);setActive(name)}}
          onKeyDown={e=>{
            if (e.key==="Enter" && open && active) {e.preventDefault();choose(active)}
            if (e.key!=="ArrowDown" && e.key!=="ArrowUp") return;
            e.preventDefault();
            show();
            if (!options.length) return;
            const next = e.key==="ArrowDown" ? (index+1)%options.length : index<=0?options.length-1:index-1;
            setIndex(next);
            requestAnimationFrame(()=>document.getElementById(id+"-"+next)?.scrollIntoView({block:"nearest"}));
          }}/>
      </span>
      {!text && city && <ChevronDown size={16} className="finder-chevron"/>}
    </label>
    <input type="hidden" name={name} value={city ? choices.find(c=>c.label===text)?.value || text : text}/>
    {text && <button className="finder-clear" type="button" aria-label={(ui(ar?"مسح ":"Clear "))+label}
      onClick={()=>{setText("");setIndex(-1);input.current?.focus();setActive(name)}}><X size={15}/></button>}
    {open && <div className="finder-panel" tabIndex={-1}>
      <div className="finder-panel-title">{query ? (ui(ar?"اقتراحات":"Suggestions")) :
        city ? (ui(ar?"المدن الرائجة":"Popular cities")) : (ui(ar?"أبرز الأندية":"Popular clubs"))}</div>
      <div role="listbox" aria-label={label} id={id}>
        {options.map((item,i)=>
          <div key={i} id={id+"-"+i} role="option" aria-selected={index===i}
            onMouseDown={e=>e.preventDefault()} onClick={()=>choose(item)}>
            {city ? <MapPin size={18}/> : item.image ? <img src={item.image} alt=""/> :
              item.date ? <Ticket size={18}/> : <Shield size={18}/>}
            <span><bdi>{item.label}</bdi>{(item.detail||item.date) && <small>{item.detail||item.date}</small>}</span>
            {item.label===text && <Check size={16}/>}
          </div>)}
      </div>
      {!options.length && <p role="status">{search && results?.query!==query ? (ui(ar?"جارٍ البحث…":"Searching…")) :
        (ui(ar?"اضغط إدخال للبحث عن":"Press Enter to search for"))} <bdi>{text}</bdi></p>}
    </div>}
  </div>;
}

export default function MatchFinder({lang,today,clubs,cities}:Props) {
  const ui = useCopy("match-finder");
  const form = useRef<HTMLFormElement>(null);
  const [active,setActive] = useState<Field|null>(null);
  const ar = lang==="ar";
  useLayoutEffect(()=>{
    if (!active || !form.current) return;
    const control = form.current.querySelector<HTMLElement>(".finder-field[data-open=true] .finder-control");
    const panel = form.current.querySelector<HTMLElement>(".finder-panel");
    if (!control || !panel) return;
    const position = ()=>{
      // Both elements share an offset parent, including the two-row mobile layout.
      const rect = control.getBoundingClientRect();
      const viewport = window.visualViewport;
      const top = viewport?.offsetTop || 0;
      const gap = control.offsetParent===form.current ? 6 : 18;
      const above = rect.top-top-gap-10;
      const below = top+(viewport?.height || innerHeight)-rect.bottom-gap-10;
      const up = below<(active==="date"?380:320) && above>below;
      panel.style.maxHeight = Math.max(130,Math.min(up?above:below,active==="date"?400:340))+"px";
      panel.style.top = (control.offsetTop+(up?-gap:control.offsetHeight+gap))+"px";
      panel.style.transform = up ? "translateY(-100%)" : "";
    };
    position();
    window.addEventListener("resize",position);
    window.addEventListener("scroll",position,{passive:true});
    window.visualViewport?.addEventListener("resize",position);
    window.visualViewport?.addEventListener("scroll",position);
    return ()=>{
      window.removeEventListener("resize",position);
      window.removeEventListener("scroll",position);
      window.visualViewport?.removeEventListener("resize",position);
      window.visualViewport?.removeEventListener("scroll",position);
    };
  },[active]);

  useEffect(()=>{
    if (!active) return;
    function outside(e:PointerEvent) {
      if (!form.current?.contains(e.target as Node)) setActive(null);
    }
    document.addEventListener("pointerdown",outside);
    return ()=>document.removeEventListener("pointerdown",outside);
  },[active]);
  return <form className="shell match-finder" ref={form} role="search" aria-label={ui(ar?"البحث عن مباريات":"Match finder")} data-field={active || ""}
    action={localizedPath(lang,"/advance-search#matches")} autoComplete="off"
    onKeyDown={e=>{if(e.key==="Escape") setActive(null)}}
    onBlur={e=>{if(e.relatedTarget && !e.currentTarget.contains(e.relatedTarget))setActive(null)}}>
    <Suggestions name="q" lang={lang} choices={clubs} open={active==="q"} setActive={setActive}/>
    <Suggestions name="city" lang={lang} choices={cities} open={active==="city"} setActive={setActive}/>
    <MatchDate ar={ar} today={today} open={active==="date"} onOpen={open=>setActive(open?"date":null)}/>
    <button type="submit" className="finder-submit" onFocus={()=>setActive(null)}><Search size={19}/>{ui(ar?"ابحث عن تذاكر":"Find tickets")}</button>
  </form>;
}
