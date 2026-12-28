import {formsOpen} from "@/lib/pages";
import { django } from "../../../lib/django";

import { localize } from "@/lib/locale";

export async function POST(request: Request) {
  const lang = new URL(request.url).searchParams.get("lang") === "ar" ? "ar" : "en";
  const t = (ar: string, en: string) => localize(lang, ar, en);
  if (!(await formsOpen(lang))) {
    return Response.json({ message: t("استقبال طلبات البيع مغلق حالياً.", "Seller applications are currently closed.") }, { status: 503 });
  }

  let body: string;
  try {
    body = await request.text();
    if (body.length > 16000) return Response.json({ message: t("نص الطلب أطول من الحد المسموح.", "The application is too long.") }, { status: 413 });
    JSON.parse(body);
  } catch {
    return Response.json({ message: t("راجع بيانات الطلب وحاول مرة أخرى.", "Check your application and try again.") }, { status: 400 });
  }

  try {
    const response = await django(`/api/sell-tickets/?lang=${lang}`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body,
    });
    if (response.ok) return Response.json({ message: t("استلمنا طلبك وسنراجعه.", "Your application has been received for review.") }, { status: 201 });
    if (response.status === 400) {
      const result = await response.json();
      const details = result.error?.details;
      const messages = details && typeof details === "object" ? Object.values(details).flat().filter((value) => typeof value === "string") : [];
      return Response.json({ message: (lang === "en" && messages.join(" ")) || t("راجع بيانات الطلب وحاول مرة أخرى.", "Check your application and try again.") }, { status: 400 });
    }
    if (response.status === 429) return Response.json({ message: t("لقد تجاوزت عدد المحاولات المسموح به. حاول لاحقاً.", "Too many attempts. Try again later.") }, { status: 429 });
  } catch {
    // Keep upstream connection details out of the storefront response.
  }
  return Response.json({ message: t("تعذّر إرسال طلبك. حاول مرة أخرى لاحقاً.", "The application could not be sent. Try again later.") }, { status: 503 });
}
