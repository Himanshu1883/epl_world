import { getCopy } from "@/lib/copy-server";
import {pagesFor} from "@/lib/pages";
import Link from "next/link";
import { ArrowUp, CreditCard } from "lucide-react";
import { clubsFor, competitionsFor } from "@/lib/catalog-server";
import { competitionSlug } from "@/lib/catalog";
import { localize, localizedPath, type Locale } from "@/lib/locale";

type Entry = [string, string];

export default async function Footer({lang, children}: {lang:Locale; children:React.ReactNode}) {
  const ui = await getCopy("footer");
  const t = (ar:string,en:string) => ui(localize(lang,ar,en));
  const [pages, clubs, cups] = await Promise.all([
    pagesFor(lang).catch(()=>null),
    clubsFor(lang,6).catch(()=>null), competitionsFor(lang).catch(()=>null),
  ]);

  const footer=pages?.footer;
  if(pages && !footer) return null;
  const sections=Object.fromEntries((footer?.sections || []).map(s=>[s.key,s]));
  const groups: [string, Entry[]][] = [
    [t("استكشف","Explore"), [
      ["/advance-search",t("جدول المباريات","Match calendar")],
      ["/top-teams-tickets",t("جميع الأندية","All clubs")],
      ["/tournament-tickets",t("جميع البطولات","All tournaments")],
      ["/sell",t("بيع التذاكر","Sell tickets")],
    ]],
    [t("البطولات","Tournaments"), (cups?.data || []).slice(0,6).map(c=>["/"+competitionSlug(c),c.tournament_name])],
    [t("الأندية","Clubs"), (clubs?.data || []).map(c=>["/"+c.slug,c.name])],
    [t("حسابي وطلباتي","Account & orders"), [
      ["/my-account",t("حسابي","My account")],
      ["/login",t("تسجيل الدخول","Sign in")],
      ["/register",t("إنشاء حساب","Create account")],
      ["/trackorder",t("تتبّع الطلب","Track order")],
      ["/faq",t("الأسئلة الشائعة","FAQs")],
    ]],
    [t("إي بي إل وورلد","EPL World"), [
      ["/about-us",t("من نحن","About us")],
      ["/blog",t("المدوّنة","Journal")],
      ["/contact-us",t("تواصل معنا","Contact us")],
      ["/terms-and-conditions",t("الشروط والأحكام","Terms & conditions")],
      ["/privacy-policy",t("سياسة الخصوصية","Privacy policy")],
    ]],
  ];
  // Payment marks from https://github.com/richiehug/payment-icons
  const marks = [["visa","Visa"],["mastercard","Mastercard"],["google-pay","Google Pay"],["apple-pay","Apple Pay"]];
  return <footer className="site-footer">
    <div className="shell footer-directory">
      <div className="footer-brand">
        <div>{children}<p>{footer?.description || t("منصة مستقلة لتذاكر مباريات كرة القدم.","Independent football ticket marketplace.")}</p></div>
        <a href="#top" aria-label={sections["section-8"]?.heading || t("العودة إلى الأعلى","Back to top")}><span>{sections["section-8"]?.heading || t("العودة إلى الأعلى","Back to top")}</span><ArrowUp size={18}/></a>
      </div>
      <div className="footer-columns">
        {groups.map(([title,links],index)=>links.length ? <nav key={title} aria-label={title}>
          <h2>{sections["section-"+(index+1)]?.heading || title}</h2>
          {links.map(([href,label])=><Link key={href} prefetch={false} href={localizedPath(lang,pages?.[href.slice(1)]?.alias ? "/p/"+pages[href.slice(1)].alias : href)}><bdi>{pages?.[href.slice(1)]?.title || label}</bdi></Link>)}
        </nav> : null)}
      </div>
      <div className="footer-payment">
        <div><h2><CreditCard size={20}/>{sections["section-6"]?.heading || t("طرق الدفع","Payment methods")}</h2>
        <p>{sections["section-6"]?.body || t("الدفع الإلكتروني غير متاح حالياً. تُعرض هذه الشعارات للتوضيح فقط.","Online checkout is currently unavailable. Payment logos are shown for illustration.")}</p></div>
        <ul dir="ltr">{marks.map(([file,label])=><li key={file}><img src={`/payments/${file}.svg`} alt={label} width="60" height="40"/></li>)}</ul>
      </div>
      <div className="footer-base">
        <small>© {new Date().getFullYear()} {t("إي بي إل وورلد","EPL World")}. {sections["section-7"]?.heading || t("جميع الحقوق محفوظة.","All rights reserved.")}</small>
        <small>{sections["section-7"]?.body || t("قد تتغيّر مواعيد المباريات أو الملاعب. تحقّق من التفاصيل قبل السفر.","Match dates and venues may change. Check the details before travelling.")}</small>
      </div>
    </div>
  </footer>;
}
