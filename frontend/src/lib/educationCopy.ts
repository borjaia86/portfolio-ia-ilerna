import type { Locale } from "@/i18n/types";

interface EducationCopy {
  degree?: string;
  fieldOfStudy?: string;
  status?: string;
  highlights?: string[];
}

// Traducción al inglés de cada estudio de backend/app/data/education.json.
const EDUCATION_EN: Record<string, EducationCopy> = {
  "edu-ilerna-master-ia-bigdata": {
    degree: "Vocational Master's in Artificial Intelligence and Big Data",
    fieldOfStudy: "Artificial Intelligence and Big Data",
  },
  "edu-ilerna-daw": {
    degree: "Higher Technician in Web Application Development",
    fieldOfStudy: "Web Application Development",
  },
  "edu-cifp-cesar-manrique-marketing": {
    degree: "Higher Technician in Marketing and Advertising",
    fieldOfStudy: "Marketing and Advertising",
  },
};

// Los datos guardan el estado como código ("completed", "in-progress"):
// aquí se traduce al idioma de la interfaz.
const STATUS_LABELS: Record<Locale, Record<string, string>> = {
  es: { completed: "Completado", "in-progress": "En curso", in_progress: "En curso" },
  en: { completed: "Completed", "in-progress": "In progress", in_progress: "In progress" },
};

function statusLabel(status: string, locale: Locale): string {
  return STATUS_LABELS[locale]?.[status] ?? status;
}

export function localizeEducationFields<
  T extends {
    id: string;
    degree: string;
    fieldOfStudy: string;
    status: string;
    highlights: string[];
  },
>(item: T, locale: Locale): T {
  if (locale !== "en") return { ...item, status: statusLabel(item.status, locale) } as T;
  const copy = EDUCATION_EN[item.id];
  if (!copy) return { ...item, status: statusLabel(item.status, locale) } as T;
  return {
    ...item,
    degree: copy.degree ?? item.degree,
    fieldOfStudy: copy.fieldOfStudy ?? item.fieldOfStudy,
    status: copy.status ?? statusLabel(item.status, locale),
    highlights: copy.highlights ?? item.highlights,
  } as T;
}
