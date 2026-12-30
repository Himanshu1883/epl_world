import { getCopy } from "@/lib/copy-server";
import {labelsFor} from "@/lib/pages";
import {Editorial} from "../editorial";
import { localize, type Locale } from "@/lib/locale";

import PublicForm from "../public-form";

export async function generateMetadata({ params }: { params: Promise<{ lang: Locale }> }) {
  const ui = await getCopy("trackorder");
  return { title: ui(localize((await params).lang, "تتبّع الطلب", "Track order")) };
}

export default async function TrackOrder({ params }: { params: Promise<{ lang: Locale }> }) {
  const { lang } = await params;
  return <div className="shell inner-page">
    <Editorial lang={lang} slug="trackorder"/>
    <PublicForm labels={await labelsFor(lang,"support")} kind="track" lang={lang} />
  </div>;
}
