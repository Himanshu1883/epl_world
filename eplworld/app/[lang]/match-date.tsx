"use client";

import { useCopy } from "@/lib/copy-client";
import { CalendarDays, ChevronDown, ChevronLeft, ChevronRight } from "lucide-react";
import { useRef, useState } from "react";

function iso(date:Date) {
  return date.toISOString().slice(0,10);
}

export default function MatchDate({ar,today,open,onOpen}:{
  ar:boolean;today:string;open:boolean;onOpen:(open:boolean)=>void;
}) {
  const ui = useCopy("match-date");
  const [value,setValue] = useState("");
  const [cursor,setCursor] = useState(today);
  const trigger = useRef<HTMLButtonElement>(null);
  const locale = ar?"ar-AE":"en-GB";
  const title = ui(ar?"التاريخ":"Match date");
  const any = ui(ar?"أي تاريخ":"Any date");
  const month = new Date(cursor.slice(0,7)+"-01");
  const day = (n:number)=>new Date(Date.UTC(month.getUTCFullYear(),month.getUTCMonth(),n));
  const length = new Date(Date.UTC(month.getUTCFullYear(),month.getUTCMonth()+1,0)).getUTCDate();
  const offset = (month.getUTCDay()+6)%7;
  const format = (d:Date,options:Intl.DateTimeFormatOptions)=>d.toLocaleDateString(locale,{...options,timeZone:"UTC"});

  function select(date:string) {
    setValue(date);
    onOpen(false);
    trigger.current?.focus({preventScroll:true});
  }
  function move(date:Date,focus=false) {
    const key = iso(date)<today ? today : iso(date);
    setCursor(key);
    if (focus) requestAnimationFrame(()=>document.getElementById("day-"+key)?.focus());
  }

  return <div className="finder-field finder-date" data-open={open} onKeyDown={e=>{
    if (e.key==="Escape") trigger.current?.focus({preventScroll:true});
  }}>
    <input type="hidden" name="date" value={value}/>
    <button type="button" className="finder-control" aria-expanded={open} ref={trigger}
      aria-controls={open?"finder-calendar":undefined} aria-haspopup="dialog"
      onFocus={()=>{if (!open) onOpen(false)}}
      onClick={()=>{setCursor(value||today);onOpen(!open)}}>
      <CalendarDays size={21}/>
      <span className="finder-copy"><strong>{title}</strong>
        <span>{value?format(new Date(value),{day:"numeric",month:"short",year:"numeric"}):any}</span>
      </span>
      <ChevronDown size={16} className="finder-chevron"/>
    </button>
    {open && <div className="finder-panel calendar" id="finder-calendar" role="dialog" aria-label={title}>
      <div className="calendar-head">
        <button type="button" aria-label={ui(ar?"الشهر السابق":"Previous month")}
          disabled={cursor.slice(0,7)===today.slice(0,7)} onClick={()=>move(day(0))}><ChevronLeft size={17}/></button>
        <strong aria-live="polite">{format(month,{month:"long",year:"numeric"})}</strong>
        <button type="button" aria-label={ui(ar?"الشهر التالي":"Next month")} onClick={()=>move(day(length+1))}><ChevronRight size={17}/></button>
      </div>
      <div className="calendar-grid">
        {Array.from({length:7},(_,i)=><small key={i}>{format(day(1-offset+i),{weekday:ar?"narrow":"short"})}</small>)}
        {Array.from({length:offset},(_,i)=><span key={"gap-"+i}/>)}
        {Array.from({length},(_,i)=>{
          const date=day(i+1);
          const key=iso(date);
          return <button type="button" key={key} id={"day-"+key} disabled={key<today}
            aria-label={format(date,{dateStyle:"full"})} aria-pressed={key===value}
            aria-current={key===today?"date":undefined} tabIndex={key===cursor?0:-1}
            onClick={()=>select(key)} onKeyDown={e=>{
              const steps:Record<string,number>={ArrowUp:-7,ArrowDown:7,ArrowLeft:ar?1:-1,ArrowRight:ar?-1:1};
              if (steps[e.key]) {e.preventDefault();move(day(i+1+steps[e.key]),true)}
            }}>{i+1}</button>;
        })}
      </div>
      <div className="calendar-actions">
        <button type="button" onClick={()=>select("")}>{any}</button>
        <button type="button" onClick={()=>select(today)}>{ui(ar?"اليوم":"Today")}</button>
      </div>
    </div>}
  </div>;
}
