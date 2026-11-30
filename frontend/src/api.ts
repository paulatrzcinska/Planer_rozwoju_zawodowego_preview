// Klient API REST backendu (token JWT w localStorage).

const KLUCZ_TOKENU = "planer_token";

export const token = {
  pobierz: () => localStorage.getItem(KLUCZ_TOKENU),
  zapisz: (t: string) => localStorage.setItem(KLUCZ_TOKENU, t),
  usun: () => localStorage.removeItem(KLUCZ_TOKENU),
};

export class BladApi extends Error {
  status: number;
  constructor(status: number, komunikat: string) {
    super(komunikat);
    this.status = status;
  }
}

function komunikatBledu(detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail))
    return detail.map((d) => (typeof d === "string" ? d : (d?.msg ?? JSON.stringify(d)))).join("; ");
  return "Wystąpił nieoczekiwany błąd";
}

async function zapytanie<T>(metoda: string, sciezka: string, cialo?: unknown, formularz = false): Promise<T> {
  const naglowki: Record<string, string> = {};
  const t = token.pobierz();
  if (t) naglowki.Authorization = `Bearer ${t}`;
  let body: BodyInit | undefined;
  if (formularz) body = new URLSearchParams(cialo as Record<string, string>);
  else if (cialo !== undefined) {
    naglowki["Content-Type"] = "application/json";
    body = JSON.stringify(cialo);
  }

  const odp = await fetch(`/api${sciezka}`, { method: metoda, headers: naglowki, body });
  if (odp.status === 401 && t) {
    token.usun(); // wygasły token — wymuszamy ponowne logowanie
    window.location.assign("/");
  }
  if (!odp.ok) {
    const dane = await odp.json().catch(() => ({}));
    throw new BladApi(odp.status, komunikatBledu(dane.detail));
  }
  return odp.status === 204 ? (undefined as T) : odp.json();
}

// --- typy ---
export interface Technologia { id: number; nazwa: string; kategoria: string }
export interface Slowniki {
  stanowiska: string[];
  kategorie: string[];
  poziomy: string[];
  technologie: Technologia[];
  prog_luki: number;
}
export interface TechnologiaProfilu { technologia_id: number; poziom: string; nazwa?: string; kategoria?: string }
export interface Profil {
  stanowisko: string;
  lata_doswiadczenia: number;
  preferencje: string;
  wynik_gallupa: string[] | null;
  technologie: TechnologiaProfilu[];
}
export interface Certyfikat { nazwa: string; wystawca: string; poziom: string; link: string }
export interface Etap {
  numer: number;
  miesiac_od: number;
  miesiac_do: number;
  technologia: string;
  kategoria: string;
  udzial_w_ofertach: number;
  udzial_dotyczy_stanowiska: string;
  plan_dzialan: string;
  linki_do_kursow: Record<string, string>;
  certyfikaty: Certyfikat[];
}
export interface Sciezka {
  data_wygenerowania: string;
  horyzont_miesiecy: number;
  uzasadnienie: string;
  etapy: Etap[];
  dane_rynkowe_z_dnia: string | null;
  ostrzezenie: string | null;
}
export interface Trendy {
  stanowisko: string;
  liczba_ofert: number;
  dane_rynkowe_z_dnia: string | null;
  technologie: { nazwa: string; kategoria: string; udzial_w_ofertach: number; liczba_ofert: number }[];
  rosnace: {
    dostepny: boolean;
    liczba_ofert_nowych: number;
    liczba_ofert_wczesniejszych: number;
    min_ofert: number;
    prog_pp: number;
    technologie: { nazwa: string; kategoria: string; udzial_poprzedni: number; udzial_biezacy: number; zmiana_pp: number }[];
  };
}

// --- endpointy ---
export const api = {
  rejestracja: (email: string, haslo: string, zgoda_na_przetwarzanie: boolean) =>
    zapytanie<{ access_token: string }>("POST", "/auth/rejestracja", { email, haslo, zgoda_na_przetwarzanie }),
  logowanie: (email: string, haslo: string) =>
    zapytanie<{ access_token: string }>("POST", "/auth/logowanie", { username: email, password: haslo }, true),
  usunKonto: () => zapytanie<void>("DELETE", "/konto"),
  slowniki: () => zapytanie<Slowniki>("GET", "/slowniki"),
  profil: () => zapytanie<Profil>("GET", "/profil"),
  zapiszProfil: (p: Profil) => zapytanie<Profil>("PUT", "/profil", p),
  generuj: (horyzont_miesiecy: number) => zapytanie<Sciezka>("POST", "/sciezki", { horyzont_miesiecy }),
  najnowszaSciezka: () => zapytanie<Sciezka>("GET", "/sciezki/najnowsza"),
  trendy: (stanowisko: string, limit = 20) =>
    zapytanie<Trendy>("GET", `/trendy?${new URLSearchParams({ stanowisko, limit: String(limit) })}`),
};

export const formatDaty = (iso: string | null) =>
  iso ? new Date(iso).toLocaleDateString("pl-PL") : "brak danych";
