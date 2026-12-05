import type { Locale } from "@/i18n/types";

interface ExperienceCopy {
  role?: string;
  summary?: string;
  highlights?: string[];
}

// Traducción al inglés de cada experiencia de backend/app/data/experience.json
// (misma información que el JSON en español, sin añadir datos).
const EXPERIENCE_EN: Record<string, ExperienceCopy> = {
  "exp-eave-content-automation": {
    role: "Content and Automation Lead",
    summary: "AI-driven content automation and development of artificial intelligence solutions applied to different areas of the business.",
    highlights: [
      "Automation of content generation and management with AI.",
      "Design and implementation of all kinds of artificial intelligence solutions for internal processes.",
    ],
  },
  "exp-laliga-marketing-horeca": {
    role: "Marketing Manager — Horeca Project",
    summary: "Marketing manager for LaLiga's Horeca project in Santa Cruz de Tenerife.",
    highlights: [
      "Management and development of LaLiga's Horeca (hotel and restaurant) project in the province.",
      "In charge of the marketing actions linked to the project in Santa Cruz de Tenerife.",
    ],
  },
};

export function localizeExperienceFields<
  T extends {
    id: string;
    role: string;
    summary: string;
    highlights: string[];
  },
>(item: T, locale: Locale): T {
  if (locale !== "en") return item;
  const copy = EXPERIENCE_EN[item.id];
  if (!copy) return item;
  return {
    ...item,
    role: copy.role ?? item.role,
    summary: copy.summary ?? item.summary,
    highlights: copy.highlights ?? item.highlights,
  } as T;
}
