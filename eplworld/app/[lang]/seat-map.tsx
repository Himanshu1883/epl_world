"use client";
import { useCopy } from "@/lib/copy-client";
import {eventRead} from "./event-link";
import {useEffect,useState,useRef,useLayoutEffect} from "react";
import {createElement} from "react";
import {Minus,Plus,RotateCcw,Maximize2,Minimize2} from "lucide-react";
import type {Locale} from "@/lib/locale";

import {normalize,type Block} from "@/lib/seat-match";
type Shape={parentStand?:string;stand?:string;section:string;tag:string;attrs:Record<string,string>};
export type Plan={image:string;viewBox:string;shapes:Shape[];blocks:Block[]};
// Never insert supplier markup into the document. Rebuild only numeric outlines.
function geometry(svg:string){
  const doc=new DOMParser().parseFromString(svg,"image/svg+xml");
  const viewBox=doc.documentElement.getAttribute("viewBox")||"";
  const shapes:Shape[]=[];
  if(viewBox) for(const node of doc.querySelectorAll("path,rect,polygon,polyline,circle,ellipse")){
    const section=node.closest("[data-section]")?.getAttribute("data-section");
    if(!section)continue;
    const attrs:Record<string,string>={};
    for(const key of ["x","y","width","height","d","points","cx","cy","r","rx","ry"]){
      const v=node.getAttribute(key);
      if(v && /^[a-z0-9.,+\s-]+$/i.test(v))attrs[key]=v;
    }
    const transforms=[];
    for(let el:Element|null=node;el;el=el.parentElement){
      const tr=el.getAttribute("transform");
      if(tr && /^[a-z0-9().,+\s-]+$/i.test(tr))transforms.unshift(tr);
    }
    attrs.transform=transforms.join(" ");
    const parentStand=node.closest("[data-stand]")?.getAttribute("data-stand") || undefined;
    shapes.push({section,tag:node.localName,attrs,parentStand});
  }
  for(const text of doc.querySelectorAll("[data-stand] text")){
    const stand=text.closest("[data-stand]")?.getAttribute("data-stand");
    const tr=text.getAttribute("transform");
    if(!stand || !tr || !/^[a-z0-9().,+\s-]+$/i.test(tr)) continue;
    const width=String(stand.length*7+20);
    shapes.push({stand,section:"stand-"+stand,tag:"rect",attrs:{
      x:String(Number(text.getAttribute("x"))-6),y:String(Number(text.getAttribute("y"))-16),
      width,height:"22",rx:"4",transform:tr
    }});
  }
  return {viewBox,shapes};
}

export function usePlan(id:string){
  const [plan,set]=useState<Plan|null>(null);
  useEffect(()=>{
    const controller=new AbortController();
    eventRead("/api/seat-map/"+encodeURIComponent(id))
      .then(r=>r.json()).then(({image,svg,blocks})=>{
        if(!controller.signal.aborted)set({image,blocks,...geometry(svg)});
      }).catch(()=>{if(!controller.signal.aborted)set({image:"",blocks:[],viewBox:"",shapes:[]})});
    return ()=>controller.abort();
  },[id]);
  return plan;
}

// Some supplier drawings put the stand labels in a different layer from the
// seats. Link only the upper tier along a uniquely labelled edge in those maps.
function standGroups(svg:SVGSVGElement,plan:Plan){
  const groups=new Map<string,string>();
  const edges=new Map<string,Set<string>>();
  const frame=svg.getBoundingClientRect();
  if(!frame.width || !frame.height)return groups;
  const nodes=Array.from(svg.querySelectorAll<SVGGraphicsElement>("[data-section]"));
  function edge(node:SVGGraphicsElement){
    const rect=node.getBoundingClientRect();
    const x=(rect.left+rect.width/2-frame.left)/frame.width;
    const y=(rect.top+rect.height/2-frame.top)/frame.height;
    const distance=Math.min(x,1-x,y,1-y);
    if(distance>.29)return "";
    return distance===x?"left":distance===1-x?"right":distance===y?"top":"bottom";
  }
  for(const node of nodes){
    const key=node.dataset.section!;
    if(!key.startsWith("stand-"))continue;
    const side=edge(node);
    if(!side)continue;
    if(!edges.has(side))edges.set(side,new Set());
    edges.get(side)!.add(key);
  }
  for(const [i,node] of nodes.entries()){
    const key=node.dataset.section!;
    const parent=plan.shapes[i]?.parentStand;
    if(parent){groups.set(key,"stand-"+normalize(parent));continue}
    if(!/^(longside|shortside)-upper-tier_/.test(key))continue;
    const labels=edges.get(edge(node));
    if(labels?.size===1)groups.set(key,Array.from(labels)[0]);
  }
  return groups;
}

export default function SeatMap({plan,lang,venue,active,available,choose,preview}:{
  plan:Plan|null;lang:Locale;venue:string;active:string[];available:Set<string>;
  choose:(s:string)=>void;preview:(s:string|null)=>void;
}){
  const ui = useCopy("seat-map");
  const overlay=useRef<SVGSVGElement>(null);
  const [groups,setGroups]=useState(new Map<string,string>());
  useLayoutEffect(()=>{
    const svg=overlay.current;
    if(!svg || !plan)return;
    const measure=()=>setGroups(standGroups(svg,plan));
    measure();
    const observer=new ResizeObserver(measure);
    observer.observe(svg);
    return ()=>observer.disconnect();
  },[plan]);
  const [loaded,setLoaded]=useState(false);
  const [broken,setBroken]=useState(false);
  const [full,expand]=useState(false);
  const [zoom,scale]=useState(1);
  const [offset,move]=useState({x:0,y:0});
  const drag=useRef<{x:number;y:number;moving:boolean}|null>(null);
  function setZoom(value:number){scale(value);move({x:0,y:0})}
  const ar=lang==="ar";
  const colors=new Map(plan?.blocks?.map(b=>[normalize(b.full_block_name),b.block_color]));
  return <aside className={"seat-plan"+(full?" expanded":"")} onKeyDown={e=>{if(e.key==="Escape")expand(false)}}>
    <header>
      {plan?.image && <div dir="ltr">
        <button aria-label={ui(ar?"تصغير":"Zoom out")} disabled={zoom===1} onClick={()=>setZoom(zoom-.5)}><Minus/></button>
        <button aria-label={ui(ar?"إعادة ضبط":"Reset zoom")} onClick={()=>setZoom(1)}><RotateCcw/></button>
        <button aria-label={ui(ar?"تكبير":"Zoom in")} disabled={zoom===3} onClick={()=>setZoom(zoom+.5)}><Plus/></button>
        <button aria-label={ui(ar?"تبديل حجم المخطط":"Toggle full map")} onClick={()=>{setZoom(1);expand(!full)}}>{full?<Minimize2/>:<Maximize2/>}</button>
      </div>}
    </header>
    <div className="map-scroll" dir="ltr" style={{touchAction:zoom>1?"none":"pan-y",cursor:zoom>1?"grab":"auto"}}
      onPointerDown={e=>{drag.current=zoom>1?{x:e.clientX-offset.x,y:e.clientY-offset.y,moving:false}:null}}
      onPointerMove={e=>{
        const start=drag.current;
        if(!start||!e.buttons)return;
        const x=e.clientX-start.x,y=e.clientY-start.y;
        if(!start.moving && Math.hypot(x-offset.x,y-offset.y)<4)return;
        start.moving=true;
        e.currentTarget.setPointerCapture(e.pointerId);
        const clamp=(v:number,size:number)=>Math.sign(v)*Math.min(Math.abs(v),size*(zoom-1)/2);
        move({x:clamp(x,e.currentTarget.clientWidth),y:clamp(y,e.currentTarget.clientHeight)});
      }}
      onPointerCancel={()=>{drag.current=null}}
      onClickCapture={e=>{if(drag.current?.moving)e.stopPropagation();drag.current=null}}>
      {!plan?<div className="shimmer map-loading"/>:plan.image&&!broken?<div style={{position:"relative",width:"100%",height:"100%",transform:`translate(${offset.x}px,${offset.y}px) scale(${zoom})`}}>
        {!loaded && <div className="shimmer map-loading"/>}
        <img draggable={false} onLoad={()=>setLoaded(true)} onError={()=>setBroken(true)} src={plan.image} alt={venue} style={{width:"100%"}}/>
        {plan.viewBox && <svg ref={overlay} viewBox={plan.viewBox} onMouseLeave={()=>preview(null)}>
          {plan.shapes.map(({section,tag,attrs},i)=>{
            const key=normalize(section);
            const group=groups.get(key);
            const target=available.has(key)?key:group && available.has(group)?group:key;
            const live=available.has(target);
            const lit=!key.startsWith("stand-") && (active.includes(key)||!!group && active.includes(group));
            const color=colors.get(key)||"";
            const tinted=/^rgba?\([\d., ]+\)$|^#[a-f0-9]{6}$/i.test(color);
            return createElement(tag,{...attrs,key:i,
              style:tinted?{fill:color,fillOpacity:active.length && !lit?0.08:1}:undefined,
              className:lit?"lit":live&&!key.startsWith("stand-")?"mapped":"",
              "data-section":key,onMouseEnter:()=>preview(target),onMouseLeave:()=>preview(null),onClick:()=>live && choose(target)},<title>{section.replace(/[-_]/g," ")}</title>);
          })}
        </svg>}
      </div>:<p>{(ui(ar?"مخطط الملعب غير متاح":"Venue map unavailable"))}</p>}
    </div>
  </aside>;
}
