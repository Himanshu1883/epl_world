"use client";

import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import type { Locale } from "@/lib/locale";

export default function LanguageSwitch({ locale }: { locale: Locale }) {
  const pathname = usePathname();
  const query = useSearchParams().toString();
  const other = locale === "ar" ? "en" : "ar";
  const path = pathname.replace(/^\/(ar|en)(?=\/|$)/, `/${other}`);
  return <Link className="language-switch" href={`${path}${query ? `?${query}` : ""}`} lang={other} hrefLang={other}>
    {other === "ar" ? "العربية" : "English"}
  </Link>;
}
