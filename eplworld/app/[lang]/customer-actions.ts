"use server";

import { getCopy } from "@/lib/copy-server";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { django } from "@/lib/django";
import { localize, localizedPath, type Locale } from "@/lib/locale";

type Tokens = { access: string; refresh: string; access_expires_in: number; refresh_expires_in: number };
type AccountAction = "login" | "register" | "verify";
export type AuthState = { message: string; verificationEmail?: string };

async function setSession(tokens: Tokens) {
  const jar = await cookies();
  const secure = process.env.EPLWORLD_COOKIE_SECURE !== "false" && process.env.NODE_ENV === "production";
  const options = { httpOnly: true, secure, sameSite: "lax" as const, path: "/" };
  jar.set("eplworld_access", tokens.access, { ...options, maxAge: tokens.access_expires_in });
  jar.set("eplworld_refresh", tokens.refresh, { ...options, maxAge: tokens.refresh_expires_in });
}

async function postAuth(path: string, lang: Locale, body: Record<string, string>) {
  return django(`/api/auth/${path}/?lang=${lang}`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
}

export async function authenticateCustomer(mode: AccountAction, locale: Locale, previous: AuthState, form: FormData): Promise<AuthState> {
  const ui = await getCopy("customer-actions");
  const lang = locale === "ar" ? "ar" : "en";
  const t = (ar: string, en: string) => ui(localize(lang, ar, en));
  const email = String(form.get("email") || "").trim().slice(0, 254);
  const password = String(form.get("password") || "").slice(0, 256);
  const name = String(form.get("name") || "").trim().slice(0, 255);
  const otp = String(form.get("otp") || "").trim().slice(0, 12);
  const retryState = { verificationEmail: mode === "verify" ? previous.verificationEmail || email : undefined };
  let tokens: Tokens | undefined;

  try {
    if (mode === "login" || mode === "register") {
      if (mode === "register" && password !== form.get("confirm_password")) {
        return { message: t("كلمتا المرور غير متطابقتين.", "The passwords do not match.") };
      }
      const response = await postAuth(mode === "login" ? "login" : "signup", lang,
        mode === "login" ? { email, password } : { email, password, name });
      if (response.ok && mode === "register") return {
        message: t("أرسلنا رمز التحقّق إلى بريدك الإلكتروني.", "We sent a verification code to your email."),
        verificationEmail: email,
      };
      if (response.ok) tokens = (await response.json()).data.tokens;
      else if (response.status === 429) return { message: t("حاول مرة أخرى بعد قليل.", "Too many attempts. Try again shortly.") };
      else return { message: mode === "login"
        ? t("تحقّق من البريد الإلكتروني وكلمة المرور.", "Check your email and password.")
        : t("تعذّر إنشاء الحساب. راجع البيانات وحاول مرة أخرى.", "Registration could not be started. Check your details and try again.") };
    } else {
      const response = await postAuth("signup/verify", lang, { email, otp });
      if (!response.ok) return {
        ...retryState,
        message: t("تعذّر التحقّق من الرمز. تأكّد منه وحاول مرة أخرى.", "The code could not be verified. Check it and try again."),
      };
      tokens = (await response.json()).data.tokens;
    }
  } catch {
    return { ...retryState, message: t("تعذّر إتمام العملية الآن.", "We could not complete the request right now.") };
  }

  if (!tokens) return { ...retryState, message: t("تعذّر بدء الجلسة.", "Unable to start the session.") };
  await setSession(tokens);
  redirect(localizedPath(lang, "/my-account"));
}

export async function renewCustomerSession(locale: Locale) {
  const lang = locale === "ar" ? "ar" : "en";
  const jar = await cookies();
  const refresh = jar.get("eplworld_refresh")?.value;
  const response = refresh ? await postAuth("refresh", lang, { refresh }).catch(() => null) : null;
  if (response?.ok) {
    await setSession((await response.json()).data.tokens);
    redirect(localizedPath(lang, "/my-account"));
  }
  if (!response || response.status === 401 || response.status === 400) {
    jar.delete("eplworld_access");
    jar.delete("eplworld_refresh");
    redirect(localizedPath(lang, "/login"));
  }
  redirect(localizedPath(lang, "/my-account?session=retry"));
}

export async function signOutCustomer(locale: Locale) {
  const lang = locale === "ar" ? "ar" : "en";
  const jar = await cookies();
  const refresh = jar.get("eplworld_refresh")?.value;
  if (refresh) await postAuth("logout", lang, { refresh }).catch(() => null);
  jar.delete("eplworld_access");
  jar.delete("eplworld_refresh");
  redirect(localizedPath(lang, "/login"));
}
