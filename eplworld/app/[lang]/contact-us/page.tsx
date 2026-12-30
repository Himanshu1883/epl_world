import { getCopy } from "@/lib/copy-server";
import {labelsFor} from "@/lib/pages";
import {formsOpen} from "@/lib/pages";
import "../company.css";
import {pagesFor} from "@/lib/pages";
import {ArrowUpRight} from "lucide-react";
import Link from "next/link";
import { localize, type Locale } from "@/lib/locale";

import PublicForm from "../public-form";

export async function generateMetadata({ params }: { params: Promise<{ lang: Locale }> }) {
  const ui = await getCopy("contact-us");
  return { title: ui(localize((await params).lang, "تواصل معنا", "Contact us")) };
}

export default async function Contact({ params }: { params: Promise<{ lang: Locale }> }) {
  const ui = await getCopy("contact-us");
  const { lang } = await params;
  const terms = await formsOpen(lang) ? "/"+lang+"/terms-and-conditions" : undefined;
  const pages=await pagesFor(lang);
  const page=pages["contact-us"];
  return <div className="shell company contact-layout">
    <div>
      <header><h1>{page.title}</h1><p>{page.description}</p></header>
      {page.sections.map(s=><section key={s.key}><h2>{s.heading}</h2><p>{s.body}</p></section>)}
      <nav className="company-links">
        <Link href={`/${lang}/trackorder`}>{ui(lang==="ar"?"تتبّع طلبك":"Track your order")}<ArrowUpRight size={17}/></Link>
        <Link href={`/${lang}/faq`}>{pages.faq?.title || "FAQ"}<ArrowUpRight size={17}/></Link>
      </nav>
    </div>
    {terms ? <PublicForm labels={await labelsFor(lang,"support")} kind="contact" lang={lang} terms={terms} /> : <p className="empty directory-content">
      {ui(localize(lang, "نموذج التواصل غير متاح حالياً.", "The contact form is currently unavailable."))}</p>}
  </div>;
}
