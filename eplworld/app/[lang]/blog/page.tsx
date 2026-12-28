import {pagesFor} from "@/lib/pages";
import {Editorial} from "../editorial";
import Link from "next/link";
import { ArrowUpRight, BookOpen } from "lucide-react";
import { catalogImage } from "@/lib/catalog-server";
import { django } from "@/lib/django";
import { localize, localizedPath, type Locale } from "@/lib/locale";


type Post = { slug: string; title: string; excerpt: string; image_url: string };

export default async function Blog({ params, searchParams }: {
  params: Promise<{ lang: Locale }>; searchParams: Promise<{ page?: string }>;
}) {
  const { lang } = await params;
  const { page } = await searchParams;
  const current = Math.max(1, Number.parseInt(page || "1", 10) || 1);
  const t = (ar: string, en: string) => localize(lang, ar, en);
  const response = await django(`/api/public/blog/?lang=${lang}&page=${current}`).catch(() => null);
  const data = response?.ok ? (await response.json()).data : null;
  const posts: Post[] = data?.posts || [];
  const path = localizedPath(lang, "/blog");
  const guides=Object.entries(await pagesFor(lang)).filter(([key])=>key.startsWith("guide-"));
  return <div className="shell inner-page">
    <Editorial lang={lang} slug="blog"/>
    {current===1 && <div className="guide-cards">{guides.map(([key,guide])=>
      <Link key={key} href={path+"/"+key}><BookOpen size={24}/><h2>{guide.title}</h2><p>{guide.description}</p><ArrowUpRight size={18}/></Link>)}</div>}
    {posts.length ? <ul className="article-grid">{posts.map((post) => {
      const image = catalogImage(post.image_url);
      return <li key={post.slug}><Link className="article-card" href={`${path}/${encodeURIComponent(post.slug)}`}>
        {image && <img src={image} alt="" loading="lazy" />}
        <div><h2><bdi>{post.title}</bdi></h2><p>{post.excerpt}</p><ArrowUpRight size={18} /></div>
      </Link></li>;
    })}</ul> : current===1 && guides.length ? null : <div className="empty"><BookOpen size={24} />{t("لا توجد مقالات منشورة في هذه الصفحة حالياً.", "No articles are published on this page yet.")}</div>}
    {(Boolean(data?.meta?.pagination?.has_next) || current > 1) && <nav className="pagination" aria-label={t("صفحات المدوّنة", "Blog pages")}>
      {current > 1 && <Link className="outline-button" href={`${path}?page=${current - 1}`}>{t("السابق", "Previous")}</Link>}
      {(data?.meta?.pagination?.has_next) && <Link className="outline-button" href={`${path}?page=${current + 1}`}>{t("التالي", "Next")}</Link>}
    </nav>}
  </div>;
}
