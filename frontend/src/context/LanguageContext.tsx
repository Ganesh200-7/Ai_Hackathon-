import React, { createContext, useContext, useEffect, useState } from "react";
import { TRANSLATIONS, type AppLang, type TranslationSet } from "@/i18n/translations";

interface LanguageContextValue {
  lang: AppLang;
  setLang: (next: AppLang) => void;
  t: TranslationSet;
}

const LanguageContext = createContext<LanguageContextValue>({
  lang: "en",
  setLang: () => {},
  t: TRANSLATIONS.en,
});

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<AppLang>(() => {
    try {
      const saved = window.localStorage.getItem("mandi_mitra_lang");
      return saved === "te" ? "te" : "en";
    } catch {
      return "en";
    }
  });

  useEffect(() => {
    try {
      window.localStorage.setItem("mandi_mitra_lang", lang);
    } catch {
      // Ignore storage failures
    }
  }, [lang]);

  return (
    <LanguageContext.Provider value={{ lang, setLang: setLangState, t: TRANSLATIONS[lang] }}>
      {children}
    </LanguageContext.Provider>
  );
}

export function useLanguage() {
  return useContext(LanguageContext);
}
