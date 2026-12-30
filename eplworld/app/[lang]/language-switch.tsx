"use client";

import { useCopy } from "@/lib/copy-client";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import type { Locale } from "@/lib/locale";

export default function LanguageSwitch({ locale,aliases }: { locale: Locale;aliases:Record<string,string> }) {
  const ui = useCopy("language-switch");
  const pathname = usePathname();
  const query = useSearchParams().toString();
  const other = locale === "ar" ? "en" : "ar";
  const original=pathname.startsWith("/"+locale+"/p/")?aliases[pathname.split("/")[3]]:null;
  const path = typeof original==="string"?"/"+other+(original==="homepage"?"":"/"+original):pathname.replace(/^\/(ar|en)(?=\/|$)/, `/${other}`);
  return <Link className="language-switch" href={`${path}${query ? `?${query}` : ""}`} lang={other} hrefLang={other}>
    {ui(other === "ar" ? "العربية" : "English")}
  </Link>;
}
