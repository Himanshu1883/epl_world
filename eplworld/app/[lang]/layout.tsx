import type { Metadata } from "next";
import { Suspense } from "react";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowUpRight, Ticket, House, CalendarDays, Shield, Trophy, CircleHelp, UserRound, ScanLine, Search } from "lucide-react";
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
  const { lang } = await params;
  return {
    title: {
      default: localize(lang, "إي بي إل وورلد | تذاكر مباريات كرة القدم", "EPL World | Live Football Tickets"),
      template: "%s | EPL World",
    },
    description: localize(lang, "تصفّح مباريات الدوري الإنجليزي الممتاز وابحث عن التذاكر حسب النادي أو الملعب.", "Find Premier League fixtures and browse match tickets by club or venue."),
  };
}

function Wordmark({ locale }: { locale: Locale }) {
  return <Link href={localizedPath(locale)} className="wordmark" dir="ltr" aria-label={localize(locale, "إي بي إل وورلد، الصفحة الرئيسية", "EPL World home")}>
    <img src="/eplworld-logo.png" width="150" height="43" alt="EPL World" />
  </Link>;
}

export default async function LocaleLayout({ children, params }: Readonly<{ children: React.ReactNode; params: Promise<{ lang: string }> }>) {
  const { lang } = await params;
  if (!isLocale(lang)) notFound();
  const t = (ar: string, en: string) => localize(lang, ar, en);
  const path = (value: string) => localizedPath(lang, value);
  return <html lang={lang} dir={lang === "ar" ? "rtl" : "ltr"}><body id="top">
    <a className="skip" href="#main">{t("انتقل إلى المحتوى", "Skip to content")}</a>
    <header className="site-header">
      <div className="shell topbar">
        <Wordmark locale={lang} />
        <Navigation lang={lang} />
        <div className="header-actions">
          <button className="nav-icon" popoverTarget="site-search" aria-label={t("بحث","Search")}><Search size={19}/></button>
          <Link className="nav-icon" href={path("/my-account")} aria-label={t("حسابي","My account")}><UserRound size={19}/></Link>
          <Suspense fallback={<Link className="language-switch" href={lang === "ar" ? "/en" : "/ar"}>{t("English", "العربية")}</Link>}>
            <LanguageSwitch locale={lang} />
          </Suspense>
          <Link className="sell-link" href={path("/sell")}>{t("بيع التذاكر", "Sell tickets")} </Link>
        </div>
      </div>
      <div id="site-search" popover="auto">
        <form role="search" action={path("/advance-search#matches")}>
          <Search size={20}/><input autoFocus type="search" name="q" maxLength={100} aria-label={t("بحث","Search")} placeholder={t("ابحث عن نادٍ أو مباراة أو ملعب","Search clubs, matches or stadiums")} />
          <button>{t("بحث","Search")}</button>
        </form>
      </div>
    </header>
    <main id="main">{children}</main>
    <Footer lang={lang}><Wordmark locale={lang} /></Footer>
  </body></html>;
}
