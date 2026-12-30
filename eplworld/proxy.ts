import {NextResponse,type NextRequest} from "next/server";
import {publicRead} from "./lib/django";
import type {PageCopy} from "./lib/pages";

export async function proxy(request:NextRequest){
  const [,lang,,slug]=request.nextUrl.pathname.split("/");
  if(!/^(ar|en)$/.test(lang))return NextResponse.next();
  const response=await publicRead(`/api/public/epl-pages/${lang}/`,20);
  if(!response.ok)return NextResponse.next();
  const pages:Record<string,PageCopy>=await response.json();
  const key=Object.keys(pages).find(k=>pages[k].alias===slug);
  if(!key || !/^[a-z0-9-]+$/.test(key))return NextResponse.next();
  const target=pages[key].target || key;
  if(!/^[a-zA-Z0-9_-]+(\/[a-zA-Z0-9_-]+)*$/.test(target) || target.startsWith("p/"))return NextResponse.next();
  const url=request.nextUrl.clone();
  url.pathname="/"+lang+(target==="homepage"?"":"/"+target);
  return NextResponse.rewrite(url);
}

export const config={matcher:["/:lang/p/:slug"]};
