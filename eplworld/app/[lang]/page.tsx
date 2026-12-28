import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowUpRight, Ticket, MapPin, Globe2, Landmark } from "lucide-react";
import { competitionSlug } from "@/lib/catalog";
import { clubsFor, competitionsFor, fixturesFor, catalogImage } from "@/lib/catalog-server";
import { localizedPath, type Locale } from "@/lib/locale";
import { pagesFor, type PageCopy } from "@/lib/pages";
import { django } from "@/lib/django";
import { ClubGrid, CompetitionGrid, FixtureExplorer } from "./catalog-components";
import ClubCarousel from "./club-carousel";
import Spotlight from "./spotlight";

type Destination = {name:string;city:string;country:string;filters:Record<string,string>;count:number;image?:string;next:string};
type Places = Record<string,Destination[]>;
type Props = {params:Promise<{lang:Locale}>};

export async function generateMetadata({params}:Props){
  const home=(await pagesFor((await params).lang)).homepage;
  return {title:home?.title,description:home?.description};
}

function Destinations({lang,section,places}:{lang:Locale;section:PageCopy["sections"][number];places:Destination[]}) {
  const kind=section.key;
  const ar=lang==="ar";
  const displayDate=new Intl.DateTimeFormat(ar?"ar-AE":"en-GB",{day:"numeric",month:"short",timeZone:ar?"Asia/Dubai":"Europe/London"});
  return <section className={"places "+kind} id={kind}>
    <div className="section-heading"><div><h2>{section.heading}</h2><p>{section.body}</p></div>
      {kind==="countries" && <Globe2 size={44} strokeWidth={1.2}/>}
    </div>
    <div className="place-grid">{places.slice(0,section.limit).map((place,i)=>{
      const params=new URLSearchParams({...place.filters,exact:"1"});
      const src=catalogImage(place.image);
      const total=ar ? (place.count===1?"مباراة واحدة":place.count===2?"مباراتان":place.count+" "+(place.count%100>=3 && place.count%100<=10?"مباريات":"مباراة")) :
        place.count+(place.count===1?" match":" matches");
      return <Link key={params.toString()} prefetch={false} href={localizedPath(lang,"/advance-search?"+params+"#matches")} className="place">
        {kind==="venues" && <div className="stadium-map">
          {src?<img loading="lazy" src={src} alt=""/>:<Landmark size={60}/>}
          <span>{total}</span>
        </div>}
        {kind==="cities" && <span className="rank">{String(i+1).padStart(2,"0")}</span>}
        <div className="place-info"><h3><bdi>{place.name}</bdi></h3>
          {kind==="venues"?<p><MapPin size={15}/>{[place.city,place.country].filter(Boolean).join(ar?"، ":", ")}</p>:
           <p>{kind==="cities"?place.country:total}</p>}
        </div>
        {kind==="cities" && <span className="city-count">{total}</span>}
        {kind==="venues" && <div className="place-action"><span>{ar?"أقرب مباراة":"Next match"} · {displayDate.format(new Date(place.next))}</span><strong>{section.cta}</strong></div>}
        <ArrowUpRight size={18}/>
      </Link>;
    })}</div>
  </section>;
}

export default async function Home({params}:Props) {
  const {lang}=await params;
  const path=(value:string)=>localizedPath(lang,value);
  const [home,competitions,places]=await Promise.all([
    pagesFor(lang).then(p=>p.homepage),
    competitionsFor(lang).catch(()=>null),
    django(`/api/public/destinations/${lang}/`).then(async res=>res.ok?await res.json() as Places:null).catch(()=>null),
  ]);
  if(!home) notFound();
  const limit=(key:string)=>home.sections.find(s=>s.key===key)?.limit || 0;
  const featured=competitions?.data.find(c=>competitionSlug(c)==="premier-league-tickets");
  const scope=featured?{tournamentId:featured.tournament_id}:{footballOnly:true};
  const browsePath=path(featured?"/"+competitionSlug(featured):"/advance-search");
  const n=Math.max(limit("spotlight"),limit("fixtures"));
  const [clubs,events]=await Promise.all([
    limit("clubs")?clubsFor(lang,limit("clubs"),featured?.tournament_id).catch(()=>null):null,
    n?fixturesFor(lang,scope,{},n).catch(()=>null):null,
  ]);
  const slides=(events?.result?.data || []).slice(0,limit("spotlight")).map(f=>({
    ...f,team_image_a:catalogImage(f.team_image_a)||undefined,team_image_b:catalogImage(f.team_image_b)||undefined,
  }));
  const initial=events?.result?{...events,result:{...events.result,data:events.result.data.slice(0,limit("fixtures"))}}:null;
  return <div className="shell content home-sections">
    {!slides.length && <h1 className="sr-only">{home.title}</h1>}
    {home.sections.map(s=>{
      const key=s.key;
      switch(key){
        case "spotlight":return slides.length?<Spotlight key={key} matches={slides} lang={lang} copy={s}/>:null;
        case "clubs":return clubs?.data.length?<ClubCarousel key={key} lang={lang} heading={s.heading}><ClubGrid lang={lang} clubs={clubs.data}/></ClubCarousel>:null;
        case "fixtures":
        case "tournaments":{
          const matches=key==="fixtures";
          if(!matches && !competitions?.data.length)return null;
          return <section key={key} id={key}>
            <div className="section-heading"><div><h2>{s.heading}</h2><p>{s.body || (matches?featured?.tournament_name:null)}</p></div>
            <Link className="outline-button" href={matches?browsePath:path("/tournament-tickets")}>{s.cta}<ArrowUpRight size={16}/></Link></div>
            {matches?<FixtureExplorer lang={lang} path={browsePath} scope={scope} initial={initial}/>:<CompetitionGrid lang={lang} competitions={competitions!.data.slice(0,s.limit)}/>}
          </section>;
        }
        case "seller":return <aside key={key} className="seller-banner"><div><Ticket size={27}/><h2>{s.heading}</h2><p>{s.body}</p></div>
          <Link href={path("/sell")} className="gold-button">{s.cta}<ArrowUpRight size={18}/></Link></aside>;
        default:return places?.[key]?.length?<Destinations key={key} lang={lang} section={s} places={places[key]}/>:null;
      }
    })}
  </div>;
}
