"use client";

import { useCopy } from "@/lib/copy-client";
import { useEffect, useRef, useState } from "react";
import { Search, X } from "lucide-react";
import { localizedPath, type Locale } from "@/lib/locale";

export default function HeaderSearch({lang}:{lang:Locale}) {
  const ui = useCopy("header-search");
  const [open,setOpen] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const ar = lang==="ar";

  useEffect(()=>{
    if (!open) return;
    input.current?.focus({preventScroll:true});
    function outside(e:PointerEvent) {
      if (!form.current?.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("pointerdown",outside);
    return ()=>document.removeEventListener("pointerdown",outside);
  },[open]);

  function close() {
    setOpen(false);
    trigger.current?.focus({preventScroll:true});
  }

  return <form className="header-search" data-open={open} ref={form} role="search" aria-label={ui(ar?"بحث في الموقع":"Site search")}
    action={localizedPath(lang,"/advance-search#matches")} autoComplete="off"
    onBlur={e=>{if(e.relatedTarget && !e.currentTarget.contains(e.relatedTarget)) setOpen(false)}}
    onKeyDown={e=>{if(e.key==="Escape") close()}}>
    <button type="button" ref={trigger} aria-expanded={open} aria-label={ui(ar?"بحث":"Search")}
      onClick={()=>open ? form.current?.requestSubmit() : setOpen(true)}>
      <Search size={19}/>
    </button>
    <input type="text" name="q" ref={input} disabled={!open} aria-hidden={!open} maxLength={100} enterKeyHint="search"
      aria-label={ui(ar?"بحث عن تذاكر":"Search tickets")} placeholder={ui(ar?"ابحث عن تذاكر":"Search tickets")}/>
    {open && <button type="button" onClick={close} aria-label={ui(ar?"إغلاق البحث":"Close search")}><X size={16}/></button>}
  </form>;
}
