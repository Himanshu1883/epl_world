"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { localize, localizedPath } from "@/lib/locale";

export default function NotFound() {
  const lang = usePathname().startsWith("/en") ? "en" : "ar";
  return <div className="shell inner-page">
    <Link href={localizedPath(lang, "/advance-search")} className="back"><ArrowLeft size={16} /> {localize(lang, "جميع المباريات", "All matches")}</Link>
    <h1>{localize(lang, "الصفحة غير متاحة", "Page unavailable")}</h1>
    <p>{localize(lang, "تصفّح المباريات القادمة للعثور على مباراة أخرى.", "Browse upcoming fixtures to find another match.")}</p>
  </div>;
}
