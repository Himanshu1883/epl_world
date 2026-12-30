"use client";

import Link from "next/link";
import {useRouter} from "next/navigation";
import {useRef,type ComponentProps} from "react";

// Only start inventory on actual navigation. Share the pending response with
// the mounted event screen, including React's development effect replay.
const requests=new Map<string,Promise<Response>>();
export function eventRead(url:string){
  let request=requests.get(url);
  if(!request){
    const task=fetch(url,{signal:AbortSignal.timeout(12000)});
    request=task;
    requests.set(url,task);
    const clear=()=>{if(requests.get(url)===task)requests.delete(url)};
    task.then(response=>setTimeout(clear,response.ok?2000:0),clear);
  }
  return request.then(response=>response.clone());
}

type Props=ComponentProps<typeof Link>&{eventId:string;lang:string;href:string};
export default function EventLink({eventId,lang,href,...props}:Props){
  const router=useRouter();
  const timer=useRef<ReturnType<typeof setTimeout>|undefined>(undefined);
  const cancel=()=>clearTimeout(timer.current);
  return <Link {...props} href={href} prefetch={false}
    onPointerEnter={e=>{
      if(e.pointerType==="mouse")timer.current=setTimeout(()=>router.prefetch(href),150);
    }} onPointerLeave={cancel} onFocus={()=>router.prefetch(href)}
    onNavigate={()=>{
      cancel();
      const id=encodeURIComponent(eventId);
      void eventRead("/api/seat-map/"+id).catch(()=>null);
      void eventRead("/api/event-inventory/"+id+"?lang="+lang).catch(()=>null);
    }}/>;
}
