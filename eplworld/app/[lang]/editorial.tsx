import Link from "next/link";
import {notFound} from "next/navigation";
import {pagesFor} from "@/lib/pages";
import {localize, localizedPath, type Locale} from "@/lib/locale";
import {CatalogHeading} from "./catalog-components";

export async function Editorial({lang,slug}:{lang:Locale;slug:string}) {
  const page=(await pagesFor(lang))[slug];
  if(!page?.title) notFound();
  return <>
    <CatalogHeading lang={lang} title={page.title} description={page.description}/>
    {page.sections.length>0 && (slug==="faq" ?
      <div className="faq">{page.sections.map(s=><details key={s.key}><summary>{s.heading}</summary><p>{s.body}</p></details>)}</div> :
      <div className={page.sections.length>3?"reading indexed":"reading"}>
        {page.sections.length>3 && <nav aria-label={localize(lang,"محتويات الصفحة","On this page")}>
          {page.sections.map(s=><a key={s.key} href={"#"+s.key}>{s.heading}</a>)}
        </nav>}
        <div>{page.sections.map(s=><section key={s.key} id={s.key}><h2>{s.heading}</h2><p>{s.body}</p></section>)}</div>
      </div>)}
  </>;
}

export async function ArticlePage({lang,slug}:{lang:Locale;slug:string}) {
  const pages=await pagesFor(lang);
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
