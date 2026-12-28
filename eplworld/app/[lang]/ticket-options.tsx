"use client";

import { useEffect, useState } from "react";
import { Ticket } from "lucide-react";
import { localize, type Locale } from "@/lib/locale";

type Listing = {
  id: string; category: string; block: string; row: string; type: string;
  quantity: number; split: number[]; label: string; currency: string; amount: number;
};

export default function TicketOptions({ id, lang }: { id: string; lang: Locale }) {
  const t = (ar: string, en: string) => localize(lang, ar, en);
  const [listings, setListings] = useState<Listing[]>([]);
  const [status, setStatus] = useState<"loading" | "ready" | "failed">("loading");
  const [seats, setSeats] = useState(1);
  const [category, setCategory] = useState("");
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    async function load(attempt = 0) {
      try {
        const response = await fetch(`/api/event-inventory/${encodeURIComponent(id)}?lang=${lang}`, { signal: controller.signal });
        const payload = await response.json();
        if (controller.signal.aborted) return;
        if (response.ok) {
          setListings(payload.tickets);
          setStatus("ready");
        } else if (payload.refreshing && attempt < 4) {
          timer = setTimeout(() => load(attempt + 1), 3000);
        } else {
          setStatus("failed");
        }
      } catch {
        if (!controller.signal.aborted) setStatus("failed");
      }
    }
    void load();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [id, lang, refresh]);

  if (status !== "ready" || !listings.length) {
    return <div className="empty" role="status"><Ticket size={24} />
      <p>{status === "loading" ? t("نتحقّق من التذاكر المتاحة…", "Checking ticket availability…")
        : status === "failed" ? t("يتعذّر التحقّق من التذاكر حالياً.", "Ticket availability could not be checked.")
        : t("لا توجد تذاكر معروضة لهذه المباراة حالياً.", "There are no tickets listed for this match right now.")}</p>
      {status === "failed" && <button className="outline-button" onClick={() => { setStatus("loading"); setRefresh(refresh + 1); }}>
        {t("إعادة المحاولة", "Try again")}
      </button>}
    </div>;
  }

  const categories = [...new Set(listings.map((listing) => listing.category).filter(Boolean))];
  const quantities = [...new Set([1, ...listings.flatMap((listing) => listing.split.length ? listing.split :
    Array.from({ length: Math.min(Math.max(listing.quantity, 0), 50) }, (_, index) => index + 1))])].filter((count) => count > 0).sort((a, b) => a - b);
  const visible = listings.filter((listing) => (!category || category === listing.category) &&
    (listing.split.length ? listing.split.includes(seats) : listing.quantity >= seats));
  const number = new Intl.NumberFormat(lang === "ar" ? "ar-AE" : "en-GB");
  return <>
    <div className="ticket-filters">
      <label>{t("عدد التذاكر", "Ticket quantity")}<select value={seats} onChange={(event) => setSeats(Number(event.target.value))}>
        {quantities.map((count) => <option value={count} key={count}>{number.format(count)}</option>)}
      </select></label>
      <label>{t("فئة المقعد", "Seat category")}<select value={category} onChange={(event) => setCategory(event.target.value)}>
        <option value="">{t("جميع الفئات", "All categories")}</option>
        {categories.map((name) => <option key={name}>{name}</option>)}
      </select></label>
    </div>
    {visible.length ? <ul className="fixture-list">{visible.map((listing, index) => <li className="fixture-row" key={`${listing.id}-${index}`}>
      <Ticket size={24} /><div className="fixture-info">
        <h3><bdi>{listing.category || t("تذكرة المباراة", "Match ticket")}</bdi></h3>
        <p>{[listing.block && `${t("القسم", "Block")} ${listing.block}`, listing.row && `${t("الصف", "Row")} ${listing.row}`, listing.type].filter(Boolean).join(" · ")}</p>
      </div>
      <div className="price"><strong><bdi>{listing.amount > 0 && /^[A-Z]{3}$/.test(listing.currency)
        ? new Intl.NumberFormat(lang === "ar" ? "ar-AE" : "en-GB", { style: "currency", currency: listing.currency }).format(listing.amount)
        : listing.label}</bdi></strong><small>{t("للتذكرة", "per ticket")}</small></div>
    </li>)}</ul> : <div className="empty">{t("لا توجد تذاكر تطابق هذه الفلاتر.", "No tickets match those filters.")}</div>}
  </>;
}
