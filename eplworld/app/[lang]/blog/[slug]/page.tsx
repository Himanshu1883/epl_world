import { getCopy } from "@/lib/copy-server";
import {cache} from "react";
import Link from "next/link";
import CopyLink from "./copy-link";
import {ChevronRight,Clock3} from "lucide-react";
import {notFound} from "next/navigation";
import {publicRead} from "@/lib/django";
import {pagesFor} from "@/lib/pages";
import {localizedPath,type Locale} from "@/lib/locale";
import {cover,guides,Stories,type Story} from "../journal";

type Article=Story & {author?:string;content_html?:string;related?:Story[];seo?:{title:string;description:string}};
type Props={params:Promise<{lang:Locale;slug:string}>};

const read=cache(async(lang:Locale,slug:string)=>{
  if(!/^[a-zA-Z0-9_-]{1,180}$/.test(slug))notFound();
  const pages=await pagesFor(lang);
  const library=guides(pages);
  const guide=library.find(g=>g.slug===slug);
  if(guide)return {post:guide as Article,sections:pages[slug].sections,library};
  const res=await publicRead(`/api/public/blog/${slug}/?lang=${lang}`,30);
  if(res.status===404)notFound();
  if(!res.ok)throw Error("Article unavailable");
  return {post:(await res.json()).data as Article,sections:[],library};
});

export async function generateMetadata({params}:Props){
  const {lang,slug}=await params;
  const {post}=await read(lang,slug);
  return {title:post.seo?.title||post.title,description:post.seo?.description||post.excerpt};
}

export default async function ArticlePage({params}:Props){
  const ui = await getCopy("blog-slug");
  const {lang,slug}=await params;
  const {post,sections,library}=await read(lang,slug);
  const related=[...post.related||[],...library].filter(item=>item.slug!==slug).slice(0,3);
  const ar=lang==="ar";
  const plain=post.content_html?.replace(/<[^>]+>/g," ").replace(/\s+/g," ").trim()||"";
  const words=(plain||sections.map(s=>s.body).join(" ")).split(/\s+/).length;
  const minutes=Math.max(1,Math.ceil(words/200));
  const excerpt=post.excerpt?.trim();
  const showIntro=excerpt && !/(…|\.\.\.)$/.test(excerpt) && !plain.startsWith(excerpt);
  return <div className="shell journal-page article-detail">
    <div className="article-tools">
      <nav className="story-path" aria-label={ui(ar?"مسار التنقل":"Breadcrumb")}>
        <ol>
          <li><Link href={localizedPath(lang)}>{ui(ar?"الرئيسية":"Home")}</Link></li>
          <li><ChevronRight aria-hidden size={14}/><Link href={localizedPath(lang,"/blog")}>{ui(ar?"المدوّنة":"Blog")}</Link></li>
          <li aria-current="page"><ChevronRight aria-hidden size={14}/><bdi title={post.title}>{post.title}</bdi></li>
        </ol>
      </nav>
      <CopyLink lang={lang}/>
    </div>
    <article className="journal-article">
      <header className="article-lead">
        <div>
          <div className="article-topic">{post.badge || (ui(ar?"دليل المشجّع":"Fan guide"))}</div>
          <h1>{post.title}</h1>
          {showIntro && <p>{excerpt}</p>}
          <div className="article-byline">
            {post.author && <strong>{post.author}</strong>}
            {post.published_at && <time dateTime={post.published_at}>{new Date(post.published_at).toLocaleDateString(ar?"ar-AE":"en-GB",{dateStyle:"long",timeZone:"UTC"})}</time>}
            <span><Clock3 size={16}/>{ui(ar?(minutes===1?"دقيقة للقراءة":minutes===2?"دقيقتان للقراءة":"{count} دقائق للقراءة"):"{count} min read").replace("{count}",String(minutes))}</span>
          </div>
        </div>
        <img className="story-hero" src={cover(post)} alt={post.image_url?post.title:""} fetchPriority="high"/>
      </header>
      {sections.map(s=><section key={s.key}><h2>{s.heading}</h2><p>{s.body}</p></section>)}
      {post.content_html && <div className="rich-article" dangerouslySetInnerHTML={{__html:post.content_html}}/>}
    </article>
    {related.length>0 && <section className="story-more"><h2>{ui(lang==="ar"?"اقرأ أيضاً":"More to read")}</h2><Stories posts={related} lang={lang}/></section>}
  </div>;
}
