"use client";

import { useCopy } from "@/lib/copy-client";
import {Check,Link2} from "lucide-react";
import {useEffect,useState} from "react";
import type {Locale} from "@/lib/locale";

export default function CopyLink({lang}:{lang:Locale}){
  const ui = useCopy("blog-slug-copy-link");
  const [state,setState]=useState<"ready"|"copied"|"manual">("ready");
  useEffect(()=>{
    if(state!=="copied")return;
    const timer=setTimeout(()=>setState("ready"),2400);
    return ()=>clearTimeout(timer);
  },[state]);
  const ar=lang==="ar";
  const label=ui(ar?"نسخ الرابط":"Copy link");
  async function copy(){
    try {
      await navigator.clipboard.writeText(location.href);
      setState("copied");
    } catch {
      setState("manual");
    }
  }
  if(state==="manual")return <input dir="ltr" aria-label={label} readOnly value={location.href} autoFocus onFocus={e=>e.currentTarget.select()}/>;
  return <button type="button" onClick={copy} aria-live="polite">
    {state==="copied"?<><Check size={17}/>{ui(ar?"تم النسخ":"Link copied")}</>:<><Link2 size={17}/>{label}</>}
  </button>;
}
