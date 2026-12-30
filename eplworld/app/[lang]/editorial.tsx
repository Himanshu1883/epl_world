import { getCopy } from "@/lib/copy-server";
import "./company.css";
import {ArrowUpRight,Ticket,Trophy,Globe2,Plus} from "lucide-react";
import Link from "next/link";
import {notFound} from "next/navigation";
import {pagesFor} from "@/lib/pages";
import {localize, localizedPath, type Locale} from "@/lib/locale";
import {CatalogHeading} from "./catalog-components";

export async function Editorial({lang,slug}:{lang:Locale;slug:string}) {
  const ui = await getCopy("editorial");
  const page=(await pagesFor(lang))[slug];
  if(!page?.title) notFound();
  return <>
    <CatalogHeading lang={lang} title={page.title} description={page.description}/>
    {page.sections.length>0 && (slug==="faq" ?
      <div className="faq">{page.sections.map(s=><details key={s.key}><summary>{s.heading}</summary><p>{s.body}</p></details>)}</div> :
      <div className={page.sections.length>3?"reading indexed":"reading"}>
        {page.sections.length>3 && <nav aria-label={ui(localize(lang,"محتويات الصفحة","On this page"))}>
          {page.sections.map(s=><a key={s.key} href={"#"+s.key}>{s.heading}</a>)}
        </nav>}
        <div>{page.sections.map(s=><section key={s.key} id={s.key}><h2>{s.heading}</h2><p>{s.body}</p></section>)}</div>
      </div>)}
  </>;
}

export async function ArticlePage({lang,slug}:{lang:Locale;slug:string}) {
  const ui = await getCopy("editorial");
  const pages=await pagesFor(lang);
  const page=pages[slug];
  if(!page?.title)notFound();
  const about=slug==="about-us";
  const number=(i:number)=>String(i+1).padStart(2,"0");
  if(about){
    const intro=page.sections.slice(0,3);
    const details=page.sections.slice(3);
    const help=details.find(s=>s.key==="section-8");
    const action=page.link?.startsWith("/")?localizedPath(lang,page.link):page.link;
    return <article className="shell company about-world">
      <header className="about-intro">
        <img src={page.image||"/stand-roar.webp"} alt="" fetchPriority="high"/>
        <h1>{page.title}</h1><p>{page.description}</p>
        <Link className="gold-button" href={action||localizedPath(lang,"/advance-search")}>{page.action||(ui(lang==="ar"?"تصفّح المباريات":"Browse matches"))}<ArrowUpRight size={17}/></Link>
      </header>
      <div className="about-sections">{intro.map((s,i)=>{
        const Icon=[Ticket,Trophy,Globe2][i];
        return <section key={s.key}>{s.image?<img src={s.image} alt=""/>:<Icon size={30}/>}<h2>{s.heading}</h2><p>{s.body}</p></section>;
      })}</div>
      {details.some(s=>s!==help) && <section className="about-plan">
        <img src={details[0].image||"/club-stand.webp"} alt="" loading="lazy"/>
        <div>
          <h2>{ui(lang==="ar"?"دليلك ليوم المباراة":"Plan your matchday")}</h2>
          {details.filter(s=>s!==help).map((s,i)=><details key={s.key} open={i===0}>
            <summary>{s.heading}<Plus size={19}/></summary>
            {i>0 && s.image && <img src={s.image} alt="" loading="lazy"/>}<p>{s.body}</p>
          </details>)}
        </div>
      </section>}
      {help && <section className="about-support">
        {help.image && <img src={help.image} alt=""/>}
        <div><h2>{help.heading}</h2><p>{help.body}</p></div>
        <Link href={localizedPath(lang,"/request-ticket")} className="gold-button">{pages["request-ticket"]?.title}<ArrowUpRight size={17}/></Link>
      </section>}
    <nav className="company-links">{["contact-us","faq","terms-and-conditions","privacy-policy"].filter(k=>k!==slug && pages[k]).map(k=>
      <Link key={k} href={localizedPath(lang,"/"+k)}>{pages[k].title}<ArrowUpRight size={16}/></Link>)}</nav>
    </article>;
  }
  if(slug==="terms-and-conditions" || slug==="privacy-policy")return <article className="shell company">
    <header><h1>{page.title}</h1><p>{page.description}</p></header>
    <div className="policy-layout">
      <nav><strong>{ui(lang==="ar"?"محتويات الصفحة":"On this page")}</strong>
        {page.sections.map((s,i)=><a key={s.key} href={"#"+s.key}><span>{number(i)}</span>{s.heading}</a>)}
      </nav>
      <div>{page.sections.map((s,i)=><section key={s.key} id={s.key}>
        <h2><span>{number(i)}</span>{s.heading}</h2><p>{s.body}</p>
      </section>)}</div>
    </div>
    <nav className="company-links">{["contact-us","faq","terms-and-conditions","privacy-policy"].filter(k=>k!==slug && pages[k]).map(k=>
      <Link key={k} href={localizedPath(lang,"/"+k)}>{pages[k].title}<ArrowUpRight size={16}/></Link>)}</nav>
  </article>;
  return <article className="shell inner-page">
    <Editorial lang={lang} slug={slug}/>
    <div className="reading-links">
      {["contact-us","terms-and-conditions","privacy-policy","faq","advance-search"].filter(key=>key!==slug).map(key=>{
        const page=pages[key];
        return page && <Link key={key} className="outline-button" href={localizedPath(lang,"/"+key)}>{page.title}</Link>;
      })}
    </div>
  </article>;
}
