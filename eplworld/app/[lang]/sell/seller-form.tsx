"use client";

import { useCopy } from "@/lib/copy-client";
import { useState, type FormEvent } from "react";

import { localize, type Locale } from "@/lib/locale";

const fields = [
  ["first_name", "الاسم الأول", "First name", "text", 100], ["last_name", "اسم العائلة", "Last name", "text", 100],
  ["email", "البريد الإلكتروني", "Email", "email", 254], ["phone", "رقم الهاتف", "Phone", "tel", 40],
  ["address", "عنوان الشارع", "Street address", "text", 500], ["city", "المدينة", "City", "text", 100],
  ["postal_code", "الرمز البريدي", "Postal code", "text", 32], ["country", "الدولة", "Country", "text", 100],
] as const;

export default function SellerForm({ terms, lang, labels }: { labels:Record<string,string>; terms: string; lang: Locale }) {
  const ui = useCopy("sell-seller-form");
  const t = (ar: string, en: string) => ui(localize(lang, ar, en), labels[en]);
  const [kind, setKind] = useState("individual");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [submitted, setSubmitted] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setMessage("");
    try {
      const response = await fetch(`/api/seller?lang=${lang}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...Object.fromEntries(data), terms: data.has("terms") }),
      });
      const result = await response.json();
      setMessage(result.message);
      setSubmitted(response.ok);
    } catch {
      setMessage(t("تعذّر إرسال طلبك. حاول مرة أخرى.", "The application could not be sent. Try again."));
    } finally {
      setBusy(false);
    }
  }

  if (submitted) return <div className="empty detail-heading" role="status">{message}</div>;

  return <form className="seller-form" onSubmit={submit}>
    <label>{t("نوع البائع", "Seller type")}<select name="seller_type" value={kind} onChange={(event) => setKind(event.target.value)}>
      <option value="individual">{t("فرد", "Individual")}</option><option value="business">{t("شركة", "Business")}</option>
    </select></label>
    {kind === "business" && <>
      <label>{t("اسم الشركة", "Company name")}<input name="company" required maxLength={200} /></label>
      <label>{t("الموقع الإلكتروني (اختياري)", "Website (optional)")}<input type="url" name="website" maxLength={500} /></label>
    </>}
    {fields.map(([name, ar, en, type, max]) => <label key={name}>{t(ar, en)}<input dir={type === "email" || type === "tel" ? "ltr" : undefined} name={name} type={type} maxLength={max} required /></label>)}
    <label className="wide">{t("خبرتك في بيع التذاكر", "Selling experience")}<textarea name="selling_history" maxLength={10000} rows={4} required /></label>
    <label className="wide check-label"><input type="checkbox" name="terms" required /> <span>{t("أوافق على", "I agree to the")} <a href={terms}>{t("شروط البائعين", "seller terms")}</a> {t("و","and")} <a href={`/${lang}/privacy-policy`}>{t("سياسة الخصوصية","privacy policy")}</a>.</span></label>
    <button className="gold-button" disabled={busy}>{busy ? t("جارٍ الإرسال…", "Sending…") : t("إرسال الطلب", "Submit application")}</button>
    {message && <p className="wide" role="status">{message}</p>}
  </form>;
}
