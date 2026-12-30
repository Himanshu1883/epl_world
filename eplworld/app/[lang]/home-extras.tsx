import { useServerCopy } from "@/lib/copy-server";
import {Suspense} from "react";
import {JournalPreview} from "./blog/journal";
import Link from "next/link";
import { ArrowUpRight, Plus } from "lucide-react";
import { localizedPath, type Locale } from "@/lib/locale";
import type { PageCopy } from "@/lib/pages";

export function FanGuides({lang,pages}:{lang:Locale;pages:Record<string,PageCopy>}) {
  const ui = useServerCopy("home-extras");
  const {faq,blog}=pages;
  const ar=lang==="ar";
  const path=(value:string)=>localizedPath(lang,value);
  return <>
    {!!faq?.sections.length && <section className="shell home-help">
      <div className="section-heading"><h2>{faq.title}</h2>
        <Link className="outline-button" href={path("/faq")}>{ui(ar?"كل الأسئلة":"All FAQs")}<ArrowUpRight size={17}/></Link></div>
      <div>{faq.sections.slice(0,5).map(item=><details key={item.key}>
        <summary>{item.heading}<Plus size={20}/></summary><p>{item.body}</p>
      </details>)}</div>
    </section>}
    {blog && <Suspense fallback={null}><JournalPreview lang={lang} pages={pages}/></Suspense>}
  </>;
}
