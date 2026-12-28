import {labelsFor} from "@/lib/pages";
import {Editorial} from "../editorial";
import { localize, type Locale } from "@/lib/locale";

import CustomerForm from "../customer-form";

export default async function Register({ params }: { params: Promise<{ lang: Locale }> }) {
  const { lang } = await params;
  return <div className="shell inner-page"><Editorial lang={lang} slug="register"/>
    <CustomerForm labels={await labelsFor(lang,"account")} lang={lang} register />
  </div>;
}
