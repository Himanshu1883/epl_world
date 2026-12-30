import { useServerCopy } from "@/lib/copy-server";
import { ArrowRight } from "lucide-react";
import type { Locale } from "@/lib/locale";

export default function Spotlight({lang, href}: {lang: Locale; href: string}) {
  const ui = useServerCopy("spotlight");
  const ar = lang === "ar";
  return <section className="matchday-stage" aria-labelledby="matchday-title">
    <img className="stage-photo" src="/stand-roar.webp" width={2172} height={724} fetchPriority="high" alt="" />
    <div className="shell stage-content">
      <h1 id="matchday-title">
        {ui(ar ? "ارفع صوتك" : "Be part of")}{" "}
        <span>{ui(ar ? "من المدرّجات" : "the roar.")}
          <svg aria-hidden="true" viewBox="0 0 66 76" fill="currentColor">
            <path d="M2 32 19 0l9 5L6 36zM14 43 57 17l6 11-47 20zM18 57l48 5-3 12-46-12z"/>
          </svg>
        </span>
      </h1>
      <p>{ui(ar
        ? "من حماس الديربي إلى سحر الليالي الأوروبية، احجز تذكرتك وشجّع فريقك من قلب الملعب."
        : "From derby days to European nights, find tickets to see your club live.")}</p>
      <a href={href} className="gold-button">{ui(ar ? "تصفّح المباريات" : "Browse matches")}<ArrowRight size={19}/></a>
    </div>
  </section>;
}
