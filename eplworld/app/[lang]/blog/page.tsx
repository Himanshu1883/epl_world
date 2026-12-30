import { getCopy } from "@/lib/copy-server";
import Link from "next/link";
import {pagesFor} from "@/lib/pages";
import {localizedPath,type Locale} from "@/lib/locale";
import {Stories,guides,issue} from "./journal";

type Props={params:Promise<{lang:Locale}>;searchParams:Promise<{page?:string}>};

export async function generateMetadata({params}:Props){
  const {blog}=await pagesFor((await params).lang);
  return {title:blog.title,description:blog.description};
}

export default async function Blog({params,searchParams}:Props){
  const ui = await getCopy("blog");
  const {lang}=await params;
  const current=Math.max(1,parseInt((await searchParams).page||"1",10)||1);
  const [pages,data]=await Promise.all([pagesFor(lang),issue(lang,current)]);
  const path=localizedPath(lang,"/blog");
  const ar=lang==="ar";
  const posts=[...(data.featured?[data.featured]:[]),...data.posts];
  return <div className="shell journal-page">
    <header><h1>{pages.blog.title}</h1><p>{pages.blog.description}</p></header>
    {pages.blog.sections.map(s=><section key={s.key}><h2>{s.heading}</h2><p>{s.body}</p></section>)}
    {posts.length?<Stories lang={lang} posts={posts} featured={current===1}/>:<p>{ui(ar?"لا توجد مقالات في هذه الصفحة.":"No articles on this page.")}</p>}
    <nav className="pagination" aria-label={ui(ar?"صفحات المدوّنة":"Blog pages")}>
      {current>1 && <Link className="outline-button" href={path+"?page="+(current-1)}>{ui(ar?"السابق":"Previous")}</Link>}
      {data.meta?.pagination.has_next && <Link className="outline-button" href={path+"?page="+(current+1)}>{ui(ar?"التالي":"Next")}</Link>}
    </nav>
    {current===1 && guides(pages).length>0 && <section className="story-more">
      <h2>{ui(ar?"أدلة المشجّعين":"Fan guides")}</h2>
      <Stories lang={lang} posts={guides(pages)}/>
    </section>}
  </div>;
}
