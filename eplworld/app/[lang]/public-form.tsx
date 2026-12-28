"use client";

import { useActionState } from "react";
import { localize, type Locale } from "@/lib/locale";
import { submitPublicForm } from "./public-actions";

const orderStatuses: Record<string, [string, string]> = {
  paid: ["تم الدفع", "Paid"], booking: ["جارٍ الحجز", "Booking"],
  awaiting_confirmation: ["بانتظار التأكيد", "Awaiting confirmation"], confirmed: ["تم التأكيد", "Confirmed"],
  partially_fulfilled: ["تم تسليم بعض التذاكر", "Partly delivered"], fulfilled: ["تم تسليم التذاكر", "Tickets delivered"],
  failed: ["تعذّر إتمام الطلب", "Failed"], cancelled: ["ملغى", "Cancelled"], refunded: ["تم ردّ المبلغ", "Refunded"],
};

export default function PublicForm({ kind, lang, fixed, terms, labels={} }: { labels?:Record<string,string>;
  kind: "track" | "ticket" | "contact"; lang: Locale; fixed?: Record<string, string>; terms?: string;
}) {
  const t = (ar: string, en: string) => labels[en] || localize(lang, ar, en);
  const [state, submit, busy] = useActionState(submitPublicForm.bind(null, kind, lang), { message: "" });
  const order = state.order;
  if (order) {
    const label = orderStatuses[order.status] || ["قيد المراجعة", "Under review"];
    const price = /^[A-Z]{3}$/.test(order.currency) ?
      new Intl.NumberFormat(lang === "ar" ? "ar-AE" : "en-GB", { style: "currency", currency: order.currency }).format(Number(order.total))
      : order.total;
    return <div className="order-result" role="status">
      <h2>{state.message}</h2><p><bdi>{order.booking_no}</bdi> · {t(...label)}</p>
      <p>{t("إجمالي الطلب", "Order total")} <bdi>{price}</bdi></p>
    </div>;
  }
  if (state.success) return <p className="empty" role="status">{state.message}</p>;
  return <form action={submit} className="seller-form public-form">
    {fixed && Object.entries(fixed).map(([key, value]) => <input key={key} type="hidden" name={key} value={value} />)}
    {kind === "track" && <label>{t("رقم الطلب", "Order reference")}<input dir="ltr" required name="order_reference" maxLength={32} /></label>}
    {kind === "ticket" && <label>{t("الاسم الكامل", "Full name")}<input required name="full_name" autoComplete="name" maxLength={255} /></label>}
    {kind === "contact" && <>
      <label>{t("الاسم الأول", "First name")}<input required name="first_name" autoComplete="given-name" maxLength={100} /></label>
      <label>{t("اسم العائلة", "Last name")}<input required name="last_name" autoComplete="family-name" maxLength={100} /></label>
    </>}
    <label>{t("البريد الإلكتروني", "Email address")}<input dir="ltr" required type="email" name="email" autoComplete="email" maxLength={254} /></label>
    {kind === "ticket" && <>
      <label>{t("رقم الهاتف (اختياري)", "Phone number (optional)")}<input dir="ltr" type="tel" name="phone" autoComplete="tel" maxLength={64} /></label>
      <label>{t("عدد التذاكر", "Ticket quantity")}<input name="quantity" type="number" min={1} max={50} defaultValue={2} required /></label>
    </>}
    {kind !== "track" && <label className="wide">{kind === "contact" ? t("رسالتك", "Your message") : t("ملاحظات عن طلبك (اختياري)", "Request notes (optional)")}
      <textarea name="message" rows={3} maxLength={2000} required={kind === "contact"} /></label>}
    {kind === "contact" && <label className="wide check-label"><input required type="checkbox" name="terms" /><span>
      {t("أوافق على", "I agree to the")} <a href={terms}>{t("الشروط والأحكام", "terms")}</a> {t("و","and")} <a href={`/${lang}/privacy-policy`}>{t("سياسة الخصوصية","privacy policy")}</a>.</span></label>}
    <button type="submit" disabled={busy} className="gold-button">{busy ? t("جارٍ الإرسال…", "Sending…") :
      kind === "track" ? t("اعرض حالة الطلب", "Find order") : t("إرسال", "Submit")}</button>
    {state.message && <p className="wide" role="alert">{state.message}</p>}
  </form>;
}
