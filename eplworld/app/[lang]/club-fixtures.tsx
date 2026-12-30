"use client";

import { useCopy } from "@/lib/copy-client";
import Link from "next/link";
import EventLink from "./event-link";
import { useRef, useState } from "react";
import { CalendarDays, ChevronDown, ChevronRight, Clock3, Expand, MapPin, Search, Shield, SlidersHorizontal, Ticket, X } from "lucide-react";
import type { CatalogQuery } from "@/lib/catalog-server";
import { localizedPath, type Locale } from "@/lib/locale";
import type { ScheduleRow as Game } from "@/lib/schedule";

export function SeatingPlan({ src, title, lang }: { src: string; title: string; lang: Locale }) {
  const ui = useCopy("club-fixtures");
  const dialog = useRef<HTMLDialogElement>(null);
  const label = ui(lang === "ar" ? "خريطة المقاعد" : "Seating plan");
  return <>
    <button className="club-plan" onClick={() => dialog.current?.showModal()} aria-haspopup="dialog">
      <img src={src} alt="" loading="lazy"/>
      <span><Expand size={15}/>{label}</span>
    </button>
    <dialog className="club-map" ref={dialog} aria-label={title + " · " + label}
      onClick={event => { if (event.target === dialog.current) dialog.current?.close(); }}>
      <div>
        <header><h3>{title} · {label}</h3>
          <button aria-label={ui(lang === "ar" ? "إغلاق" : "Close")} onClick={() => dialog.current?.close()}><X/></button>
        </header>
        <img src={src} loading="lazy" alt={title}/>
      </div>
    </dialog>
  </>;
}

export type TournamentChoices = {
  key: "team" | "venue";
  items: { id: string; name: string; image?: string | null; city?: string; count?: number }[];
};
type Filters = CatalogQuery & { side?: string; month?: string; team?: string };
const pageSize = 8;
const filterKeys = ["q", "city", "country", "venue", "exact", "date", "sort", "side", "month", "team"] as const;

function MonthPicker({ value, months, onChange, lang }: {
  value: string; months: Map<string, string>; onChange: (month: string) => void; lang: Locale;
}) {
  const ui = useCopy("club-fixtures");
  const menu = useRef<HTMLDetailsElement>(null);
  const all = ui(lang === "ar" ? "كل الشهور" : "All months");
  return <details className="club-month" ref={menu}
    onBlur={e => { if (!e.currentTarget.contains(e.relatedTarget)) e.currentTarget.open = false; }}
    onKeyDown={e => {
      if (e.key === "Escape") {
        e.currentTarget.open = false;
        e.currentTarget.querySelector("summary")?.focus();
      }
    }}>
    <summary><CalendarDays size={17}/>{months.get(value) || all}<ChevronDown size={15}/></summary>
    <div>{[["", all], ...months].map(([id, label]) =>
      <button key={id} aria-pressed={value === id} onClick={() => {
        onChange(id);
        menu.current!.open = false;
        menu.current?.querySelector("summary")?.focus();
      }}>{label}</button>
    )}</div>
  </details>;
}

function MatchRow({ game, ar }: { game: Game; ar: boolean }) {
  const ui = useCopy("club-fixtures");
  return <li><EventLink eventId={game.id} lang={ar?"ar":"en"} href={game.path} className="club-game">
    <time dateTime={game.iso || undefined} aria-label={game.date.full}>
      <strong>{game.date.day}</strong><span>{game.date.month}</span>
      {game.date.kickoff && <small>{game.date.kickoff}</small>}
    </time>
    <span className="club-pair">{game.crests.map((src, i) =>
      src ? <img key={i} src={src} alt="" loading="lazy"/> : <Shield key={i}/>)}</span>
    <span className="club-opponent">
      <small>{game.caption}</small>
      <strong><bdi>{game.name}</bdi></strong>
      {game.location && <span><MapPin size={14}/>{game.location}</span>}
    </span>
    <span className="club-action">
      {game.price && <span><small>{ui(ar ? "ابتداءً من" : "From")}</small> <bdi>{game.price}</bdi></span>}
      <strong><Ticket size={17}/><span>{ui(ar ? "عرض التذاكر" : "View tickets")}</span><ChevronRight size={16}/></strong>
    </span>
  </EventLink></li>;
}

function TournamentPicker({ choices, value, lang, select }: {
  choices: TournamentChoices; value?: string; lang: Locale; select: (id: string) => void;
}) {
  const ui = useCopy("club-fixtures");
  const ar = lang === "ar";
  const teams = choices.key === "team";
  const title = teams ? (ui(ar ? "تصفية حسب الفريق" : "Filter by team")) : (ui(ar ? "تصفية حسب الملعب" : "Filter by venue"));
  return <aside className="cup-picker" id="participants" aria-label={title}>
    <header>
      <h2>{title}</h2>
      {value ? <button onClick={() => select("")}>{ui(ar ? "إلغاء" : "Clear")}<X size={14}/></button> : <span>{choices.items.length}</span>}
    </header>
    <div className={teams ? "cup-teams" : "cup-grounds"}>
      {choices.items.map(item => <button key={item.id} aria-pressed={value === item.id}
        onClick={() => select(value === item.id ? "" : item.id)}>
        {teams ? (item.image ? <img src={item.image} alt="" loading="lazy"/> : <Shield/>) : <MapPin size={18}/>}
        <span><bdi>{item.name}</bdi>{item.city && <small>{item.city}</small>}</span>
        {item.count && <strong>{item.count}</strong>}
      </button>)}
    </div>
  </aside>;
}

export function FixtureSchedule({ games, lang, query, error, tournament }: {
  games: Game[]; lang: Locale; query: Filters; error: boolean; tournament?: TournamentChoices;
}) {
  const ui = useCopy("club-fixtures");
  const ar = lang === "ar";
  const [filters, setFilters] = useState<Filters>(() => Object.fromEntries(
    filterKeys.filter(k => typeof query[k] === "string" && query[k]).map(k => [k, query[k]])
  ));
  const [expanded, setExpanded] = useState(!!((!tournament && filters.q) || filters.city || filters.country || filters.date || filters.sort));
  const [limit, setLimit] = useState(pageSize * Math.max(1, parseInt(query.page || "1", 10) || 1));
  const months = new Map(games.filter(g => g.day).map(g => [g.day.slice(0, 7), g.month]));
  const side = !tournament && ["home", "away"].includes(filters.side || "") ? filters.side : "";
  function update(changes: Filters, reset = false) {
    const next = reset ? {} : { ...filters, ...changes };
    setFilters(next);
    setLimit(pageSize);
    const url = new URL(window.location.href);
    url.searchParams.delete("page");
    for (const key of filterKeys) {
      if (next[key]) url.searchParams.set(key, next[key]);
      else url.searchParams.delete(key);
    }
    window.history.replaceState(null, "", url);
  }
  function contains(value = "", search = "", exact = false) {
    const term = search.trim().toLowerCase();
    const text = (value || "").toLowerCase();
    return !term || (exact ? text === term : text.includes(term));
  }
  const filtered = games.filter(game =>
    (!side || game.side === side) &&
    (!tournament || !filters.team || game.teams?.includes(filters.team)) &&
    (!filters.month || game.day.startsWith(filters.month)) &&
    (!filters.date || game.day === filters.date) &&
    (!filters.venue || game.venue === filters.venue) &&
    contains(game.city, filters.city, filters.exact === "1") &&
    contains(game.country, filters.country, filters.exact === "1") &&
    contains([game.name, game.league, game.location].join(" "), filters.q)
  );
  if (filters.sort === "latest") filtered.reverse();
  const groups = new Map<string, Game[]>();
  for (const game of filtered.slice(0, limit)) {
    const group = groups.get(game.month);
    if (group) group.push(game);
    else groups.set(game.month, [game]);
  }
  const active = Object.values(filters).some(Boolean);
  const fields = [
    ["q", ui(ar ? "الفريق أو الملعب" : "Team or stadium")],
    ["city", ui(ar ? "المدينة" : "City")],
    ["country", ui(ar ? "الدولة" : "Country")],
    ["date", ui(ar ? "التاريخ" : "Match date")],
  ] as const;

  const selected = tournament?.items.find(item => item.id === filters[tournament.key]);
  const schedule = useRef<HTMLElement>(null);
  function selectParticipant(id: string) {
    if (!tournament) return;
    update({ [tournament.key]: id });
    // Selecting a team near the bottom of a long list can leave the first results off screen.
    if (schedule.current && schedule.current.getBoundingClientRect().top < -100) {
      schedule.current.scrollIntoView({ block: "start" });
    }
  }
  return <>
    {!!tournament?.items.length && <TournamentPicker choices={tournament} value={filters[tournament.key]}
      lang={lang} select={selectParticipant}/>}
    <section id="matches" className="club-schedule" ref={schedule}>
      <div className="club-schedule-title">
        <h2>{ui(ar ? "المباريات القادمة" : "Upcoming matches")}</h2>
        {!!games.length && <span><Clock3 size={15}/>{ui(ar ? "بتوقيت الإمارات" : "UK local time")}</span>}
      </div>
      {!!games.length && <>
        <div className="club-controls">
          {tournament ? <label className="cup-search">
            <Search size={18}/>
            <input type="search" maxLength={100} value={filters.q || ""}
              placeholder={ui(ar ? "ابحث عن فريق أو ملعب" : "Search teams or stadiums")}
              aria-label={ui(ar ? "ابحث عن فريق أو ملعب" : "Search teams or stadiums")}
              onChange={e => update({ q: e.target.value })}/>
          </label> : <div className="club-switch" role="group" aria-label={ui(ar ? "مكان المباراة" : "Match location")}>
            {[["", ui(ar ? "الكل" : "All matches")], ["home", ui(ar ? "على أرضه" : "Home")], ["away", ui(ar ? "خارج أرضه" : "Away")]].map(([id, text]) =>
              <button key={id} aria-pressed={side === id} onClick={() => update({ side: id })}>{text}</button>)}
          </div>}
          <MonthPicker lang={lang} months={months} value={filters.month || ""} onChange={month => update({ month, date: "" })}/>
          <button className="club-filter-toggle" aria-expanded={expanded} aria-label={ui(ar ? "تصفية" : "Filters")}
            onClick={() => setExpanded(!expanded)}><SlidersHorizontal size={17}/><span>{ui(ar ? "تصفية" : "Filters")}</span></button>
        </div>
        {expanded && <div className="club-filters" role="search">
          {fields.slice(tournament ? 1 : 0).map(([key, label]) => <label key={key}>{label}
            <input type={key === "date" ? "date" : "search"} maxLength={100} value={filters[key] || ""}
              onChange={e => update({ [key]: e.target.value, ...(key === "date" ? { month: "" } : {}) })}/>
          </label>)}
          <label><input type="checkbox" checked={filters.sort === "latest"} onChange={e => update({ sort: e.target.checked ? "latest" : "" })}/>
            {ui(ar ? "الأحدث أولاً" : "Latest first")}</label>
        </div>}
        {active && <div className="club-results" role="status">
          <span>{selected && <><bdi>{selected.name}</bdi> · </>}{filtered.length} {ui(ar ? "مباراة" : filtered.length === 1 ? "match" : "matches")}</span>
          <button onClick={() => update({}, true)}>{ui(ar ? "إلغاء التصفية" : "Clear filters")}<X size={14}/></button>
        </div>}
      </>}
      {!filtered.length && <div className="club-empty">
        <Search size={26}/>
        <p>{error ? (ui(ar ? "تعذر تحميل المباريات." : "Fixtures are temporarily unavailable."))
          : games.length ? (ui(ar ? "لا توجد مباريات مطابقة." : "No matches fit these filters."))
          : (ui(ar ? "لا توجد مباريات قادمة حالياً." : "No upcoming matches are listed yet."))}</p>
        {error && <button onClick={() => window.location.reload()}>{ui(ar ? "إعادة المحاولة" : "Try again")}</button>}
        {!games.length && !error && (tournament
          ? <Link href={localizedPath(lang, "/tournament-tickets")}>{ui(ar ? "كل البطولات" : "Browse all tournaments")}</Link>
          : <Link href={localizedPath(lang, "/top-teams-tickets")}>{ui(ar ? "كل الأندية" : "Browse all clubs")}</Link>)}
      </div>}
      {Array.from(groups, ([month, group]) => <div className="club-month-group" key={month}>
        <h3>{month || (ui(ar ? "يحدد لاحقاً" : "Date to be confirmed"))}</h3>
        <ul>{group.map(f => <MatchRow key={f.id} game={f} ar={ar}/>)}</ul>
      </div>)}
      {filtered.length > limit && <button className="club-more" onClick={() => setLimit(limit + pageSize)}>
        {ui(ar ? "عرض المزيد" : "Show more matches")}<ChevronDown size={17}/></button>}
    </section>
  </>;
}
