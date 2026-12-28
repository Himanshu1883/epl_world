import {ArticlePage} from "../../editorial";
import Link from "next/link";
import { notFound } from "next/navigation";
import { django } from "@/lib/django";
import { localize, localizedPath, type Locale } from "@/lib/locale";

export default async function Article({ params }: { params: Promise<{ lang: Locale; slug: string }> }) {
  const { lang, slug } = await params;
  const t = (ar: string, en: string) => localize(lang, ar, en);
  if (!slug || slug.length > 180) notFound();
  if(slug.startsWith("guide-")) return <ArticlePage lang={lang} slug={slug}/>;
  const response = await django(`/api/public/blog/${encodeURIComponent(slug)}/?lang=${lang}`).catch(() => null);
  if (response?.status === 404) notFound();
  if (!response?.ok) return <div className="shell inner-page"><h1>{t("يتعذّر تحميل المقال", "Article unavailable")}</h1></div>;
  const { data } = await response.json();
  return <article className="shell inner-page">
    <Link className="back" href={localizedPath(lang, "/blog")}>{t("العودة إلى المدوّنة", "Back to the journal")}</Link>
    <div className="match-hero"><h1>{data.title}</h1>{data.author && <p>{data.author}</p>}</div>
    {/* The public blog endpoint sanitizes article HTML before returning it. */}
    <div className="rich-article" dangerouslySetInnerHTML={{ __html: data.content_html }} />
  </article>;
}
