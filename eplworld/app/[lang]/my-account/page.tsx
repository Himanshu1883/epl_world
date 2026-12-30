import { getCopy } from "@/lib/copy-server";
import {Editorial} from "../editorial";
import Link from "next/link";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { django } from "@/lib/django";
import { localize, localizedPath, type Locale } from "@/lib/locale";

import { renewCustomerSession, signOutCustomer } from "../customer-actions";

export default async function MyAccount({ params }: { params: Promise<{ lang: Locale }> }) {
  const ui = await getCopy("my-account");
  const { lang } = await params;
  const t = (ar: string, en: string) => ui(localize(lang, ar, en));
  const jar = await cookies();
  const token = jar.get("eplworld_access")?.value;
  const refresh = jar.get("eplworld_refresh")?.value;
  if (!token && !refresh) redirect(localizedPath(lang, "/login"));
  const response = token ? await django(`/api/auth/me/?lang=${lang}`, { headers: { Authorization: `Bearer ${token}` } }).catch(() => null) : null;
  const user = response?.ok ? (await response.json()).data.user : null;
  return <div className="shell inner-page">
    <Editorial lang={lang} slug="my-account"/>
    {user ? <div className="order-result"><h2><bdi>{user.name || user.email}</bdi></h2><p><bdi>{user.email}</bdi></p>
      <Link className="back mt-4" href={localizedPath(lang, "/trackorder")}>{t("تتبّع طلبك", "Track an order")}</Link>
    </div> : refresh ? <form className="order-result" action={renewCustomerSession.bind(null, lang)}>
      <button className="gold-button">{t("متابعة الجلسة", "Continue session")}</button>
    </form> : <p role="status">{t("يتعذّر عرض الحساب حالياً.", "Your account is temporarily unavailable.")}</p>}
    <form className="mt-5" action={signOutCustomer.bind(null, lang)}>
      <button className="outline-button">{t("تسجيل الخروج", "Sign out")}</button>
    </form>
  </div>;
}
