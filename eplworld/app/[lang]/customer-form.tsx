"use client";

import { useCopy } from "@/lib/copy-client";
import { useActionState } from "react";
import Link from "next/link";
import { localize, localizedPath, type Locale } from "@/lib/locale";
import { authenticateCustomer } from "./customer-actions";

export default function CustomerForm({ lang, register, labels }: { labels:Record<string,string>; lang: Locale; register?: boolean }) {
  const ui = useCopy("customer-form");
  const t = (ar: string, en: string) => ui(localize(lang, ar, en), labels[en]);
  const [signup, submitSignup, signingUp] = useActionState(authenticateCustomer.bind(null, register ? "register" : "login", lang), { message: "" });
  const [verification, verifyCode, verifying] = useActionState(authenticateCustomer.bind(null, "verify", lang), { message: "" });
  const email = signup.verificationEmail;

  if (register && email) return <form action={verifyCode} className="seller-form account-form">
    <p className="wide" role="status">{signup.message}</p>
    <input type="hidden" name="email" value={email} />
    <label className="wide">{t("رمز التحقّق", "Verification code")}<input dir="ltr" name="otp" autoComplete="one-time-code" inputMode="numeric" maxLength={12} required /></label>
    <button className="gold-button" disabled={verifying}>{t("تأكيد البريد الإلكتروني", "Verify email")}</button>
    {verification.message && <p className="wide" role="alert">{verification.message}</p>}
  </form>;

  return <form action={submitSignup} className="seller-form account-form">
    {register && <label className="wide">{t("الاسم الكامل", "Full name")}<input name="name" autoComplete="name" required maxLength={255} /></label>}
    <label className="wide">{t("البريد الإلكتروني", "Email address")}<input dir="ltr" type="email" name="email" autoComplete="email" required maxLength={254} /></label>
    <label className="wide">{t("كلمة المرور", "Password")}<input dir="ltr" type="password" name="password" autoComplete={register ? "new-password" : "current-password"} required maxLength={256} /></label>
    {register && <label className="wide">{t("تأكيد كلمة المرور", "Confirm password")}<input dir="ltr" type="password" name="confirm_password" autoComplete="new-password" required maxLength={256} /></label>}
    <button className="gold-button" disabled={signingUp}>{register ? t("إنشاء حساب", "Create account") : t("تسجيل الدخول", "Sign in")}</button>
    {signup.message && <p className="wide" role="alert">{signup.message}</p>}
    <Link className="back wide" href={localizedPath(lang, register ? "/login" : "/register")}>
      {register ? t("لديك حساب؟ سجّل الدخول", "Already have an account? Sign in") : t("ليس لديك حساب؟ سجّل الآن", "New here? Create an account")}
    </Link>
  </form>;
}
