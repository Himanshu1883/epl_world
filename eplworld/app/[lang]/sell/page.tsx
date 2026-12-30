import { getCopy } from "@/lib/copy-server";
import {labelsFor} from "@/lib/pages";
import {formsOpen} from "@/lib/pages";
import {Editorial} from "../editorial";
import Link from "next/link";
import { ArrowLeft, ClipboardList, Ticket } from "lucide-react";
import { localize, localizedPath, type Locale } from "@/lib/locale";
import SellerForm from "./seller-form";

export async function generateMetadata({ params }: { params: Promise<{ lang: Locale }> }) {
  const ui = await getCopy("sell");
  return { title: ui(localize((await params).lang, "بيع التذاكر", "Sell tickets")) };
}

export default async function Sell({ params }: { params: Promise<{ lang: Locale }> }) {
  const ui = await getCopy("sell");
  const { lang } = await params;
  const t = (ar: string, en: string) => ui(localize(lang, ar, en));
  const terms = await formsOpen(lang) ? "/"+lang+"/terms-and-conditions" : undefined;
  return <div className="shell inner-page">
    <Editorial lang={lang} slug="sell"/>
    {terms ? <SellerForm labels={await labelsFor(lang,"seller")} terms={terms} lang={lang} /> : <div className="empty detail-heading">
      <ClipboardList size={24} /><p>{t("سنبدأ باستقبال طلبات البيع بعد نشر شروط البائعين.", "Seller applications will open once the seller terms are published.")}</p>
      <Link href={localizedPath(lang, "/faq")}>{t("زيارة مركز المساعدة", "Visit the help centre")}</Link>
    </div>}
  </div>;
}
