import {CopyProvider} from "@/lib/copy-client";
import {interfaceCopy} from "@/lib/copy-server";
import { getCopy, useServerCopy } from "@/lib/copy-server";
import PageFeature from "./page-feature";
import {pagesFor} from "@/lib/pages";
import type { Metadata } from "next";
import { Suspense } from "react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { UserRound } from "lucide-react";
import HeaderSearch from "./header-search";
import { isLocale, locales, localize, localizedPath, type Locale } from "@/lib/locale";
import Footer from "./footer";
import Navigation from "./navigation";
import LanguageSwitch from "./language-switch";
import "@fontsource-variable/nunito-sans";
import "@fontsource-variable/cairo";
import "../globals.css";
import "../matchday.css";

export const dynamicParams = false;

export function generateStaticParams() {
  return locales.map((lang) => ({ lang }));
}

export async function generateMetadata({ params }: { params: Promise<{ lang: Locale }> }): Promise<Metadata> {
  const ui = await getCopy("layout");
  const { lang } = await params;
  return {
    title: {
      default: ui(localize(lang, "إي بي إل وورلد | تذاكر مباريات كرة القدم", "EPL World | Live Football Tickets")),
      template: ui(localize(lang,"%s | إي بي إل وورلد","%s | EPL World")),
    },
    description: ui(localize(lang, "تصفّح مباريات الدوري الإنجليزي الممتاز وابحث عن التذاكر حسب النادي أو الملعب.", "Find Premier League fixtures and browse match tickets by club or venue.")),
  };
}

function Wordmark({ locale }: { locale: Locale }) {
  const ui = useServerCopy("layout");
  return <Link href={localizedPath(locale)} className="wordmark" dir="ltr" aria-label={ui(localize(locale, "إي بي إل وورلد، الصفحة الرئيسية", "EPL World home"))}>
    <img src="/eplworld-logo.png" width="150" height="43" alt={ui(locale==="ar"?"إي بي إل وورلد":"EPL World")} />
  </Link>;
}

export default async function LocaleLayout({ children, params }: Readonly<{ children: React.ReactNode; params: Promise<{ lang: string }> }>) {
  const ui = await getCopy("layout");
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  const t = (ar: string, en: string) => ui(localize(lang, ar, en));
  const path = (value: string) => localizedPath(lang, value);
  return <html data-scroll-behavior="smooth" lang={lang} dir={lang === "ar" ? "rtl" : "ltr"}><body id="top"><CopyProvider value={await interfaceCopy()}>
    <a className="skip" href="#main">{t("انتقل إلى المحتوى", "Skip to content")}</a>
    <header className="site-header">
      <div className="shell topbar">
        <Wordmark locale={lang} />
        <Navigation lang={lang} />
        <div className="header-actions">
          <HeaderSearch lang={lang}/>
          <Link className="nav-icon" href={path("/my-account")} aria-label={t("حسابي","My account")}><UserRound size={19}/></Link>
          <Suspense fallback={<Link className="language-switch" href={lang === "ar" ? "/en" : "/ar"}>{ui(lang==="ar"?"English":"العربية")}</Link>}>
            <LocalizedSwitch lang={lang}/>
          </Suspense>
          <Link className="sell-link" href={path("/sell")}>{t("بيع التذاكر", "Sell tickets")} </Link>
        </div>
      </div>
    </header>
    <main id="main"><Suspense fallback={null}><Features lang={lang}/></Suspense>{children}</main>
    <Suspense fallback={null}><Footer lang={lang}><Wordmark locale={lang} /></Footer></Suspense>
  </CopyProvider></body></html>;
}

async function Features({lang}:{lang:Locale}){
  const pages=await pagesFor(lang).catch(()=>null);
  if(!pages)return null;
  const items=Object.fromEntries(Object.entries(pages).flatMap(([key,page])=>{
    if(key==="about-us" || key==="footer" || key.startsWith("guide-") || key.startsWith("labels-"))return [];
    const extra=!!page.target || ["checkout","request-ticket"].includes(key);
    if(!page.image && !page.link && !page.target && !(extra && (page.sections.length || page.description)))return [];
    return [[page.target||key,{...page,title:extra?page.title:"",description:extra?page.description:"",sections:extra?page.sections:[]}]];
  }));
  return Object.keys(items).length?<PageFeature lang={lang} items={items}/>:null;
}

async function LocalizedSwitch({lang}:{lang:Locale}){
  const pages=await pagesFor(lang).catch(()=>null);
  const aliases=Object.fromEntries(Object.entries(pages||{}).filter(([,page])=>page.alias)
    .map(([key,page])=>[page.alias,page.target||key]));
  return <LanguageSwitch locale={lang} aliases={aliases}/>;
}
