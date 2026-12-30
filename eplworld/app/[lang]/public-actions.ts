"use server";

import { getCopy } from "@/lib/copy-server";
import { formsOpen } from "@/lib/pages";
import { django } from "@/lib/django";
import { localize, type Locale } from "@/lib/locale";

type FormKind = "track" | "ticket" | "contact";
type Order = { booking_no: string; status: string; quantity: number; currency: string; total: string };
export type FormState = { message: string; success?: boolean; order?: Order };

const route = {
  track: { endpoint: "/api/orders/lookup/", fields: ["order_reference", "email"] },
  ticket: { endpoint: "/api/request-ticket/", fields: ["full_name", "email", "phone", "quantity", "message", "event_name", "event_id", "event_date", "venue"] },
  contact: { endpoint: "/api/contact-us/", fields: ["first_name", "last_name", "email", "message", "terms"] },
};

export async function submitPublicForm(kind: FormKind, locale: Locale, _: FormState, data: FormData): Promise<FormState> {
  const ui = await getCopy("public-actions");
  const lang = locale === "ar" ? "ar" : "en";
  const t = (ar: string, en: string) => ui(localize(lang, ar, en));
  if (!Object.hasOwn(route, kind)) return { message: t("الطلب غير متاح.", "Request unavailable.") };

  if (kind === "contact" && !(await formsOpen(lang))) {
    return { message: t("استقبال الرسائل غير متاح حالياً.", "Contact submissions are currently closed.") };
  }

  const { endpoint, fields } = route[kind];
  const body: Record<string, string | boolean> = { locale: lang };
  for (const field of fields) {
    const value = data.get(field);
    if (field === "terms") body[field] = value === "on";
    else if (typeof value === "string") body[field] = value.trim().slice(0, 10000);
  }

  try {
    const response = await django(`${endpoint}?lang=${lang}`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    });
    if (response.ok && kind === "track") {
      const { data } = await response.json();
      const { booking_no, status, quantity, currency, total } = data;
      return { message: t("تم العثور على الطلب.", "Order found."), success: true, order: { booking_no, status, quantity, currency, total } };
    }
    if (response.ok) return { message: t("استلمنا طلبك.", "We received your request."), success: true };
    if (kind === "track" && response.status === 404) {
      return { message: t("لم نجد طلباً بهذه البيانات. راجع رقم الطلب والبريد الإلكتروني في رسالة التأكيد.", "No matching order. Check the reference and email on your confirmation.") };
    }
    if (response.status === 400) return { message: t("راجع البيانات التي أدخلتها وحاول مرة أخرى.", "Check your details and try again.") };
    if (response.status === 429) return { message: t("حاول مرة أخرى بعد قليل.", "Too many attempts. Try again later.") };
  } catch {
    // The browser receives only a localized service status.
  }
  return { message: t("تعذّر إتمام الطلب الآن. حاول مرة أخرى لاحقاً.", "The request could not be completed. Try again later.") };
}
