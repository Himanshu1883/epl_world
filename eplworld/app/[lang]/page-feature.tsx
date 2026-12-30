"use client";
import {usePathname} from "next/navigation";
import Link from "next/link";
import type {PageCopy} from "@/lib/pages";
import type {Locale} from "@/lib/locale";

export default function PageFeature({lang,items}:{lang:Locale;items:Record<string,PageCopy>}){
  const path=usePathname().split("/").slice(2).join("/")||"homepage";
  const page=items[path] || Object.values(items).find(p=>p.alias && path==="p/"+p.alias);
  if(!page)return null;
  const target=page.link?.startsWith("/")?"/"+lang+page.link:page.link;
  return <aside className="shell page-feature">
    {page.image && <img src={page.image} alt=""/>}
    <div>
      {page.title && <h2>{page.title}</h2>}
      {page.description && <p>{page.description}</p>}
      {page.sections.map(s=><section key={s.key}><h3>{s.heading}</h3><p>{s.body}</p></section>)}
      {target && <Link className="gold-button" href={target}>{page.action}</Link>}
    </div>
  </aside>;
}
