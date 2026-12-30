import { getCopy,useServerCopy } from "@/lib/copy-server";
import { FanGuides } from "./home-extras";
import MatchFinder from "./match-finder";
import "../home.css";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowUpRight, Ticket, Globe2 } from "lucide-react";
import { competitionSlug } from "@/lib/catalog";
import { clubsFor, competitionsFor, fixturesFor, catalogImage } from "@/lib/catalog-server";
import { localizedPath, type Locale } from "@/lib/locale";
import { pagesFor, type PageCopy } from "@/lib/pages";
import { publicRead } from "@/lib/django";
import { ClubGrid, CompetitionGrid, FixtureExplorer } from "./catalog-components";
import ClubCarousel from "./club-carousel";
import { CountryFlag, TicketBoard } from "./home-catalog";
import VenueBrowser from "./venue-browser";
import Spotlight from "./spotlight";

type Destination = {name:string;city:string;country:string;filters:Record<string,string>;count:number;image?:string;next:string};
const venueArt: Record<string, string> = {
  "31839b036f63806cba3f47b93af8ccb5": "/venue-olimpico.webp",
  "959a557f5f6beb411fd954f3f34b21c3": "/venue-san-siro.webp",
  "6aab1270668d8cac7cef2566a1c5f569": "/venue-sinigaglia.webp",
};
type Places = Record<string,Destination[]>;
type Props = {params:Promise<{lang:Locale}>};

export async function generateMetadata({params}:Props){
  const home=(await pagesFor((await params).lang)).homepage;
  return {title:home?.title,description:home?.description};
}

// Row-major tiles in the 3 by 4 landmark image, keyed by the catalog's untranslated city.
const landmarks = [
  "London", "Madrid", "Manchester", "Liverpool", "Milan", "Roma",
  "Paris", "Sevilla", "Barcelona", "Berlin", "Newcastle upon Tyne", "Valencia",
];

function CityScene({city}:{city:string}) {
  const i=landmarks.indexOf(city);
  if(i<0) return null;
  const backgroundPosition=(i%3)*50+"% "+Math.floor(i/3)*100/3+"%";
  return <span aria-hidden="true" className="city-scene"><span style={{backgroundPosition}}/></span>;
}

function Destinations({lang,section,places}:{lang:Locale;section:PageCopy["sections"][number];places:Destination[]}) {
  const ui=useServerCopy("homepage");
  const kind=section.key;
  const ar=lang==="ar";
  const displayDate=new Intl.DateTimeFormat(ar?"ar-AE":"en-GB",{day:"numeric",month:"short",timeZone:ar?"Asia/Dubai":"Europe/London"});
  const entries=places.slice(0,section.limit).map(place=>{
    const params=new URLSearchParams({...place.filters,exact:"1"});
    const total=ui(ar ? (place.count===1?"مباراة واحدة":place.count===2?"مباراتان":place.count%100>=3 && place.count%100<=10?"{count} مباريات":"{count} مباراة") :
      place.count===1?"{count} match":"{count} matches").replace("{count}",String(place.count));
    return {...place,total,href:localizedPath(lang,"/advance-search?"+params+"#matches")};
  });
  if (!entries.length) return null;
  if (kind==="venues") return <VenueBrowser lang={lang} heading={section.heading} body={section.body} cta={section.cta} venues={entries.map(place=>({
    name:place.name,href:place.href,total:place.total,plan:catalogImage(place.image),art:venueArt[place.filters.venue],
    location:[place.city,place.country].filter(Boolean).join(ar?"، ":", "),
    date:displayDate.format(new Date(place.next)),
  }))}/>;
  const cities=kind==="cities";
  return <section className={cities?"shell places cities":"shell country-directory"} id={kind}>
    <div className="section-heading"><div><h2>{section.heading}</h2><p>{section.body}</p></div>
      {!cities && <Globe2 size={44} strokeWidth={1.2}/>}
    </div>
    <div className={cities?"place-grid":"destination-links"}>{entries.map((place,index)=>
      <Link key={place.href} prefetch={false} href={place.href} className={cities?"place":undefined}>
        {cities?<><CityScene city={place.filters.city}/><span className="rank">{String(index+1).padStart(2,"0")}</span></>:<CountryFlag country={place.filters.country}/>}
        <div className={cities?"place-info":undefined}><h3><bdi>{place.name}</bdi></h3>
          <p>{cities?<>{place.country}<span className="city-count">{place.total}</span></>:place.total}</p>
        </div>
        <ArrowUpRight size={18}/>
      </Link>
    )}</div>
  </section>;
}

export default async function Home({params}:Props) {
  const ui = await getCopy("homepage");
  const {lang}=await params;
  const path=(value:string)=>localizedPath(lang,value);
  const destinations=publicRead(`/api/public/destinations/${lang}/`,60)
    .then(async res=>res.ok?await res.json() as Places:null).catch(()=>null);
  const [pages,competitions]=await Promise.all([
    pagesFor(lang),
    competitionsFor(lang).catch(()=>null),
  ]);
  const home=pages.homepage;
  if(!home) notFound();
  const limit=(key:string)=>home.sections.find(s=>s.key===key)?.limit || 0;
  const featured=competitions?.data.find(c=>competitionSlug(c)==="premier-league-tickets");
  const scope=featured?{tournamentId:featured.tournament_id}:{footballOnly:true};
  const browsePath=path(featured?"/"+competitionSlug(featured):"/advance-search");
  const n=limit("fixtures");
  const [places,clubs,initial]=await Promise.all([
    destinations,
    limit("clubs")?clubsFor(lang,limit("clubs"),featured?.tournament_id).catch(()=>null):null,
    n?fixturesFor(lang,scope,{},n).catch(()=>null):null,
  ]);
  return <div className="matchday-home">
    <div className="home-lead">
      <Spotlight lang={lang} href={n ? "#fixtures" : path("/advance-search")}/>
      <MatchFinder lang={lang}
        today={new Intl.DateTimeFormat("sv-SE",{timeZone:lang==="ar"?"Asia/Dubai":"Europe/London"}).format(new Date())}
        clubs={(clubs?.data || []).map(c=>({label:c.name,image:catalogImage(c.image)}))}
        cities={(places?.cities || []).map(c=>({label:c.name,value:c.filters.city,detail:c.country}))}/>
    </div>
    {home.sections.map(s=>{
      const key=s.key;
      switch(key){
        case "spotlight":return null;
        case "clubs":return clubs?.data.length?<section key={key} className="shell home-clubs" id="clubs">
          <div className="section-heading"><h2>{s.heading}</h2>
            <Link className="outline-button" href={path("/top-teams-tickets")}>{ui(lang==="ar"?"كل الأندية":"All clubs")}<ArrowUpRight size={16}/></Link></div>
          <ClubCarousel lang={lang} heading={s.heading}><ClubGrid lang={lang} clubs={clubs.data}/></ClubCarousel>
        </section>:null;
        case "fixtures":
        case "tournaments":{
          const matches=key==="fixtures";
          if(!matches && !competitions?.data.length)return null;
          return <section key={key} className="shell" id={key}>
            <div className="section-heading"><div><h2>{s.heading}</h2><p>{s.body || (matches?featured?.tournament_name:null)}</p></div>
            <Link className="outline-button" href={matches?browsePath:path("/tournament-tickets")}>{s.cta}<ArrowUpRight size={16}/></Link></div>
            {matches ? initial?.result?.data.length ?
              <TicketBoard lang={lang} fixtures={initial.result.data} total={initial.result.meta.total}/> :
              <FixtureExplorer lang={lang} path={browsePath} scope={scope} initial={initial}/> :
              <CompetitionGrid lang={lang} competitions={competitions!.data.slice(0,s.limit)}/>}

          </section>;
        }
        case "seller":return <aside key={key} className="shell seller-ticket" id="seller">
          <div className="seller-banner">
            <div className="seller-face">
              <span className="seller-print" aria-hidden="true"><Ticket size={21}/> {ui(lang==="ar"?"إي بي إل وورلد":"EPL WORLD")}</span>
              <h2>{s.heading}</h2>
              <p>{s.body}</p>
            </div>
            <div className="seller-stub">
              <Link href={path("/sell")} className="gold-button">{s.cta}<ArrowUpRight size={18}/></Link>
            </div>
          </div>
        </aside>;
        default:return places?.[key]?.length?<Destinations key={key} lang={lang} section={s} places={places[key]}/>:null;
      }
    })}
    <FanGuides lang={lang} pages={pages}/>
  </div>;
}
