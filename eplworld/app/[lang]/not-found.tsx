"use client";

import { useCopy } from "@/lib/copy-client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { localize, localizedPath } from "@/lib/locale";

export default function NotFound() {
  const ui = useCopy("not-found");
  const lang = usePathname().startsWith("/en") ? "en" : "ar";
  return <div className="shell inner-page">
    <Link href={localizedPath(lang, "/advance-search")} className="back"><ArrowLeft size={16} /> {ui(localize(lang, "جميع المباريات", "All matches"))}</Link>
    <h1>{ui(localize(lang, "الصفحة غير متاحة", "Page unavailable"))}</h1>
    <p>{ui(localize(lang, "تصفّح المباريات القادمة للعثور على مباراة أخرى.", "Browse upcoming fixtures to find another match."))}</p>
  </div>;
}
