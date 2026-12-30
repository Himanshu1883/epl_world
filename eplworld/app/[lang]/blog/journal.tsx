import { useServerCopy, getCopy } from "@/lib/copy-server";
import Link from "next/link";
import {ArrowUpRight} from "lucide-react";
import {catalogImage} from "@/lib/catalog-server";
import {publicRead} from "@/lib/django";
import {localizedPath,type Locale} from "@/lib/locale";
import type {PageCopy} from "@/lib/pages";
import "./journal.css";

export type Story={slug:string;title:string;excerpt:string;image_url?:string;badge?:string;published_at?:string};
type Pages=Record<string,PageCopy>;
type Issue={featured?:Story;posts:Story[];meta?:{pagination:{has_next:boolean}}};

export function guides(pages:Pages):Story[]{
  return Object.entries(pages).filter(([key,page])=>key.startsWith("guide-") && page.title)
    .map(([slug,page])=>({slug,title:page.title,excerpt:page.description,image_url:page.image}));
}

export async function issue(lang:Locale,page?:number):Promise<Issue>{
  const query=page ? "page="+page : "latest=4";
  const res=await publicRead(`/api/public/blog/?lang=${lang}&${query}`,30).catch(()=>null);
  return res?.ok ? (await res.json()).data : {posts:[]};
}

const covers:Record<string,string>={"guide-travel":"/matchnight.webp","guide-seats":"/club-stand.webp","guide-mobile":"/matchday-fan.webp"};
export function cover(post:Story){
  return catalogImage(post.image_url) || covers[post.slug] || "/stand-roar.webp";
}

export function StoryMeta({post,lang}:{post:Story;lang:Locale}){
  const ui = useServerCopy("blog-journal");
  return <div className="story-meta">{post.badge || (ui(lang==="ar"?"دليل المشجّع":"Fan guide"))}
    {post.published_at && <time dateTime={post.published_at}>{new Date(post.published_at).toLocaleDateString(lang==="ar"?"ar-AE":"en-GB",{dateStyle:"medium",timeZone:"UTC"})}</time>}
  </div>;
}

export function Stories({posts,lang,featured=false}:{posts:Story[];lang:Locale;featured?:boolean}){
  return <div className="story-grid" data-featured={featured} data-count={posts.length}>
    {posts.map((post,i)=><Link key={post.slug} className="story-link" href={localizedPath(lang,"/blog/"+encodeURIComponent(post.slug))}>
      <div className="story-cover"><img src={cover(post)} alt="" loading={featured && !i?"eager":"lazy"}/></div>
      <div className="story-copy">
        <StoryMeta post={post} lang={lang}/>
        <h2><bdi>{post.title}</bdi><ArrowUpRight size={21}/></h2>
        <p>{post.excerpt}</p>
      </div>
    </Link>)}
  </div>;
}

export async function JournalPreview({lang,pages}:{lang:Locale;pages:Pages}){
  const ui = await getCopy("blog-journal");
  const posts=[...(await issue(lang)).posts,...guides(pages)].slice(0,3);
  if(!posts.length)return null;
  return <section className="shell journal-preview" id="blog">
    <div className="section-heading"><h2>{pages.blog.title}</h2>
      <Link className="outline-button" href={localizedPath(lang,"/blog")}>{ui(lang==="ar"?"كل المقالات":"All articles")}<ArrowUpRight size={17}/></Link>
    </div>
    <Stories posts={posts} lang={lang}/>
  </section>;
}
