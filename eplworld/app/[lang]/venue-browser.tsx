"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { ArrowRight, CalendarDays, Camera, Map, MapPin, Ticket, X } from "lucide-react";
import type { Locale } from "@/lib/locale";

export type VenuePhoto = {url:string; credit?:string; license?:string; source?:string};
type Venue = {
  name:string; location:string; plan:string|null; photo?:VenuePhoto;
  total:string; date:string; href:string;
};

function VenueCard({venue,cta,lang}:{venue:Venue;cta:string;lang:Locale}) {
  const plan=useRef<HTMLDialogElement>(null);
  const [failed,setFailed]=useState(false);
  const ar=lang==="ar";
  const mapLabel=ar?"خريطة المقاعد":"Seat map";
  return <li className="venue-card">
    <Link className="venue-link" href={venue.href} prefetch={false}>
      <div className="venue-scene">
        {venue.photo && !failed && <img loading="lazy" src={venue.photo.url} alt="" onError={()=>setFailed(true)}/>}
        <span className="venue-total"><Ticket size={16}/>{venue.total}</span>
        <div className="venue-caption">
          <h3><bdi>{venue.name}</bdi></h3>
          <p><MapPin size={16}/><bdi>{venue.location}</bdi></p>
        </div>
      </div>
      <div className="venue-details">
        <span><CalendarDays size={16}/>{ar?"أقرب مباراة":"Next match"} · {venue.date}</span>
        <strong>{cta}<ArrowRight size={17}/></strong>
      </div>
    </Link>
    {venue.plan && <>
      <button className="venue-map-trigger" aria-haspopup="dialog" aria-label={mapLabel+" · "+venue.name}
        onClick={()=>plan.current?.showModal()}><Map size={16}/>{mapLabel}</button>
      <dialog ref={plan} className="venue-dialog" aria-label={mapLabel+" · "+venue.name}>
        <div className="venue-dialog-head">
          <h3>{venue.name}</h3>
          <button aria-label={ar?"إغلاق":"Close"} onClick={()=>plan.current?.close()}><X size={20}/></button>
        </div>
        <img loading="lazy" alt={mapLabel+" · "+venue.name} src={venue.plan}/>
        <Link className="gold-button" href={venue.href} prefetch={false} onClick={()=>plan.current?.close()}>
          {cta}<ArrowRight size={17}/>
        </Link>
      </dialog>
    </>}
  </li>;
}

export default function VenueBrowser({venues,heading,body,cta,lang}:{
  venues:Venue[];heading:string;body:string;cta:string;lang:Locale;
}) {
  const ar=lang==="ar";
  const credits=useRef<HTMLDialogElement>(null);
  const label=ar?"حقوق الصور":"Photo credits";
  return <section className="shell venue-browser" id="venues">
    <div className="section-heading"><div><h2>{heading}</h2><p>{body}</p></div>
      {venues.some(v=>v.photo?.credit) && <button className="venue-credit-link" aria-label={label} aria-haspopup="dialog"
        onClick={()=>credits.current?.showModal()}><Camera size={17}/><span>{label}</span></button>}
    </div>
    <ul className="venue-gallery">{venues.map(venue=>
      <VenueCard key={venue.href} venue={venue} cta={cta} lang={lang}/>
    )}</ul>
    <dialog ref={credits} className="venue-dialog" aria-label={label}>
      <div className="venue-dialog-head">
        <h3>{label}</h3>
        <button aria-label={ar?"إغلاق":"Close"} onClick={()=>credits.current?.close()}><X size={20}/></button>
      </div>
      {venues.map(({name,photo,href})=>photo?.credit && <p key={href}>
        <a href={photo.source} target="_blank" rel="noreferrer">{name}</a> · <bdi>{photo.credit}</bdi>
        {photo.license && <> · {photo.license==="CC BY-SA 4.0" ?
          <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noreferrer">{photo.license}</a> :
          photo.license}</>}
      </p>)}
    </dialog>
  </section>;
}
