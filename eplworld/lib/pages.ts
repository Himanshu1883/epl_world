import {cache} from "react";
import {publicRead} from "./django";
import type {Locale} from "./locale";

export type PageCopy = {target?:string;image?:string;link?:string;action?:string;alias?:string;title:string;description:string;sections:{key:string;heading:string;body:string;cta:string;image?:string;href?:string;limit?:number}[]};
export const pagesFor = cache(async (lang:Locale):Promise<Record<string,PageCopy>>=>{
  const res = await publicRead(`/api/public/epl-pages/${lang}/`,20);
  if(!res.ok) throw new Error("Content service unavailable");
  return res.json();
});

export async function formsOpen(lang:Locale) {
  const pages = await pagesFor(lang);
  return ["terms-and-conditions","privacy-policy"].every(key=>pages[key]?.sections.length);
}

export async function labelsFor(lang:Locale, group:string) {
  const page=(await pagesFor(lang))["labels-"+group];
  return Object.fromEntries((page?.sections || []).map(s=>[s.heading,s.body]));
}
