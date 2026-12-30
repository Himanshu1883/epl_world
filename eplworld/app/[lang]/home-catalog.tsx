import { getCopy } from "@/lib/copy-server";
import EventLink from "./event-link";
import { ArrowUpRight, CalendarDays, ChevronRight, Shield, Ticket } from "lucide-react";
import { fixtureName, fixturePath, matchDate, type Fixture } from "@/lib/catalog";
import { catalogImage } from "@/lib/catalog-server";
import type { Locale } from "@/lib/locale";
import { labelsFor } from "@/lib/pages";

function Team({name,image}:{name:string;image?:string}) {
  const src=catalogImage(image);
  return <span className="lineup-team">{src?<img src={src} alt="" loading="lazy"/>:<Shield/>}<bdi>{name}</bdi></span>;
}

export async function TicketBoard({lang,fixtures,total}:{lang:Locale;fixtures:Fixture[];total:number}) {
  const ui = await getCopy("home-catalog");
  const ar=lang==="ar";
  const labels=await labelsFor(lang,"catalog");
  const action=ui(ar?"تفاصيل التذاكر":"Ticket details",labels["Ticket details"]);
  return <div className="ticket-board">
    <div className="board-label">
      <span><CalendarDays size={16}/>{total} {ui(ar?"مباراة":"matches")}</span>
      <span>{ui(ar?"بتوقيت الإمارات":"UK local time")}</span>
    </div>
    <ul>{fixtures.map(f=>{
      const date=matchDate(f,lang,ui);
      const name=fixtureName(f,lang,ui);
      return <li key={f.event_id}>
        <EventLink eventId={f.event_id} lang={lang} className="board-row" href={fixturePath(f,lang)}>
          <time className="board-date" dateTime={f.event_date_utc || f.match_date || undefined} aria-label={date.full}>
            <strong>{date.day} {date.month}</strong>
            {date.kickoff && <small>{date.kickoff}</small>}
          </time>
          <span className="lineup" aria-label={name}>
            {f.team_name_a && f.team_name_b ? <>
              <Team name={f.team_name_a} image={f.team_image_a}/>
              <em>{ui(ar?"ضد":"vs")}</em>
              <Team name={f.team_name_b} image={f.team_image_b}/>
            </>:<bdi>{name}</bdi>}
          </span>
          <span className="board-location"><bdi>{f.stadium_name}</bdi><small>{f.city_name || f.tournament_name}</small></span>
          <span className="board-cta">
            {f.availability==="available" && f.price_with_symbol && <span>
              <small>{ui(ar?"ابتداءً من":"From",labels["From"])}</small><bdi>{f.price_with_symbol}</bdi>
            </span>}
            <strong><Ticket size={17}/>{action}<ChevronRight size={15}/></strong>
          </span>
        </EventLink>
      </li>;
    })}</ul>
  </div>;
}

export function CountryFlag({country}:{country:string}) {
  const codes: Record<string,string>={"United Kingdom":"gb",Italy:"it",France:"fr",Spain:"es",Germany:"de","United States":"us"};
  return codes[country]?<span aria-hidden="true" className="country-flag" data-flag={codes[country]}/>:<ArrowUpRight size={22}/>;
}
