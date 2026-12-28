import {labelsFor} from "@/lib/pages";
import {formsOpen} from "@/lib/pages";
import {Editorial} from "../editorial";
import { localize, type Locale } from "@/lib/locale";

import PublicForm from "../public-form";

export async function generateMetadata({ params }: { params: Promise<{ lang: Locale }> }) {
  return { title: localize((await params).lang, "تواصل معنا", "Contact us") };
}

export default async function Contact({ params }: { params: Promise<{ lang: Locale }> }) {
  const { lang } = await params;
  const terms = await formsOpen(lang) ? "/"+lang+"/terms-and-conditions" : undefined;
  return <div className="shell inner-page">
    <Editorial lang={lang} slug="contact-us"/>
    {terms ? <PublicForm labels={await labelsFor(lang,"support")} kind="contact" lang={lang} terms={terms} /> : <p className="empty directory-content">
      {localize(lang, "نموذج التواصل غير متاح حالياً.", "The contact form is currently unavailable.")}</p>}
  </div>;
}
