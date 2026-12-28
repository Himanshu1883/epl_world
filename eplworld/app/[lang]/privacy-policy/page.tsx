import {ArticlePage} from "../editorial";
import {pagesFor} from "@/lib/pages";
import type {Locale} from "@/lib/locale";

type Props = {params:Promise<{lang:Locale}>};
export async function generateMetadata({params}:Props) {
  const {lang}=await params;
  const page=(await pagesFor(lang))["privacy-policy"];
  return {title:page?.title,description:page?.description};
}
export default async function Page({params}:Props) {
  return <ArticlePage lang={(await params).lang} slug="privacy-policy"/>;
}
