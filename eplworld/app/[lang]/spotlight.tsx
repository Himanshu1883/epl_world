"use client";

import { useState } from "react";
import Link from "next/link";
import { ChevronLeft, ChevronRight, MapPin, Ticket, CalendarDays, Shield } from "lucide-react";
import { fixtureName, fixturePath, matchDate, venueLine, type Fixture } from "@/lib/catalog";
import { localize, type Locale } from "@/lib/locale";

export default function Spotlight({matches, lang, copy}: {matches: Fixture[]; lang: Locale;copy:{heading:string;body:string;cta:string}}) {
  const [index, setIndex] = useState(0);
  const current = index % matches.length;
  const match = matches[current];
  const t = (ar:string,en:string) => localize(lang,ar,en);
  const change = (step:number) => setIndex((current + step + matches.length) % matches.length);
  return <section className="spot" aria-label={copy.heading}>
    <div className="poster" aria-live="polite">
      <div className="eyebrow"><span/>{match.tournament_name}</div>
      <h1>{match.team_name_a && match.team_name_b ? <>
        <bdi>{match.team_name_a}</bdi>
        <small>{t("ضد","vs")}</small>
        <bdi>{match.team_name_b}</bdi>
      </> : fixtureName(match,lang)}</h1>
      <p><MapPin size={17}/>{venueLine(match,lang)}</p>
      {matches.length > 1 && <div className="stepper">
        <button onClick={()=>change(-1)} aria-label={t("المباراة السابقة","Previous match")}><ChevronLeft/></button>
        <button onClick={()=>change(1)} aria-label={t("المباراة التالية","Next match")}><ChevronRight/></button>
        {matches.map((item,i)=><i key={item.event_id} className={i===current?"on":""}/>)}
      </div>}
    </div>
    <div className="stub">
      <div className="badges">{[match.team_image_a,match.team_image_b].map((src,i)=>
        <span key={i}>{src ? <img src={src} alt=""/> : <Shield size={48}/>}</span>)}</div>
      <p><CalendarDays size={16}/>{matchDate(match,lang).full}</p>
      <small>{copy.body}</small>
      <Link className="gold-button" href={fixturePath(match,lang)}><Ticket size={19}/>{copy.cta}</Link>
    </div>
  </section>;
}
