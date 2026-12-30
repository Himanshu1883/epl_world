"use client";

import { useCopy } from "@/lib/copy-client";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { localize, type Locale } from "@/lib/locale";

export default function ClubCarousel({lang, children, heading}: {heading:string;lang: Locale; children: ReactNode}) {
  const ui = useCopy("club-carousel");
  const t = (ar: string, en: string) => ui(localize(lang, ar, en));
  const viewport = useRef<HTMLDivElement>(null);
  const [start, setStart] = useState(true);
  const [end, setEnd] = useState(false);

  useEffect(() => {
    const track = viewport.current!;
    function update() {
      const position = Math.abs(track.scrollLeft);
      setStart(position < 1);
      setEnd(position + track.clientWidth >= track.scrollWidth - 1);
    }
    const observer = new ResizeObserver(update);
    observer.observe(track);
    track.addEventListener("scroll", update);
    update();
    return () => {
      observer.disconnect();
      track.removeEventListener("scroll", update);
    };
  }, [children]);

  function move(step: number) {
    const track = viewport.current!;
    track.scrollBy({left: step * track.clientWidth * (lang === "ar" ? -1 : 1)});
  }

  return <section className="belt" aria-label={heading}>
    <button disabled={start} onClick={() => move(-1)} aria-label={t("الأندية السابقة", "Previous clubs")}>
      <ChevronLeft size={19}/>
    </button>
    <div className="club-window" ref={viewport}>{children}</div>
    <button disabled={end} onClick={() => move(1)} aria-label={t("الأندية التالية", "Next clubs")}>
      <ChevronRight size={19}/>
    </button>
  </section>;
}
