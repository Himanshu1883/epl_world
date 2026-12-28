export type Locale = "ar" | "en";
export const locales: Locale[] = ["ar", "en"];

export function isLocale(value: string): value is Locale {
  return value === "ar" || value === "en";
}

export function localize<T>(locale: Locale, arabic: T, english: T): T {
  return locale === "ar" ? arabic : english;
}

export function localizedPath(locale: Locale, path = "") {
  return `/${locale}${path}`;
}
