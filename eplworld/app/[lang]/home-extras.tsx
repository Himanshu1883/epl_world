import Link from "next/link";
import { ArrowUpRight, Armchair, Plane, Smartphone, BookOpen, Plus } from "lucide-react";
import { localizedPath, type Locale } from "@/lib/locale";
import type { PageCopy } from "@/lib/pages";

export function FanGuides({lang,pages}:{lang:Locale;pages:Record<string,PageCopy>}) {
  const guides=Object.entries(pages).filter(([key])=>key.startsWith("guide-")).slice(0,3);
  const {faq,blog}=pages;
  const ar=lang==="ar";
  const path=(value:string)=>localizedPath(lang,value);
  return <>
    {!!guides.length && blog && <section className="shell journal-preview">
      <div className="section-heading"><h2>{blog.title}</h2>
        <Link className="outline-button" href={path("/blog")}>{ar?"عرض الكل":"View all"}<ArrowUpRight size={17}/></Link></div>
      <div className="journal-links">{guides.map(([key,guide])=>{
        const Icon=key==="guide-seats"?Armchair:key==="guide-travel"?Plane:key==="guide-mobile"?Smartphone:BookOpen;
        return <Link key={key} href={path("/blog/"+key)}>
          <Icon/><h3>{guide.title}</h3><p>{guide.description}</p><ArrowUpRight/>
        </Link>;
      })}</div>
    </section>}
    {!!faq?.sections.length && <section className="shell home-help">
      <div className="section-heading"><h2>{faq.title}</h2>
        <Link className="outline-button" href={path("/faq")}>{ar?"كل الأسئلة":"All FAQs"}<ArrowUpRight size={17}/></Link></div>
      <div>{faq.sections.slice(0,5).map(item=><details key={item.key}>
        <summary>{item.heading}<Plus size={20}/></summary><p>{item.body}</p>
      </details>)}</div>
    </section>}
  </>;
}
