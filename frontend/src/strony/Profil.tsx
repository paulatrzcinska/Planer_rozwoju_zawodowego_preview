// Ekran 2: formularz profilu.
import { useEffect, useMemo, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api, BladApi, type Profil, type Slowniki, type TechnologiaProfilu } from "../api";
import { MAKS_TALENTOW, TALENTY_GALLUPA } from "../talenty";

const PUSTY: Profil = { stanowisko: "", lata_doswiadczenia: 0, preferencje: "", wynik_gallupa: [], technologie: [] };

export default function ProfilStrona({ onUsunietoKonto }: { onUsunietoKonto: () => void }) {
  const [slowniki, setSlowniki] = useState<Slowniki | null>(null);
  const [profil, setProfil] = useState<Profil>(PUSTY);
  const [fraza, setFraza] = useState("");
  // Tekst pola „Lata doświadczenia” — osobno od liczby, żeby dało się wyczyścić pole (bez wymuszonego 0)
  const [lata, setLata] = useState("");
  const [blad, setBlad] = useState<string | null>(null);
  const [zapisywanie, setZapisywanie] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    api.slowniki().then(setSlowniki).catch((e) => setBlad(e.message));
    api
      .profil()
      .then((p) => {
        setProfil({ ...p, wynik_gallupa: p.wynik_gallupa ?? [] });
        setLata(String(p.lata_doswiadczenia));
      })
      .catch((e) => {
        if (!(e instanceof BladApi && e.status === 404)) setBlad(e.message); // 404 = profil jeszcze nie istnieje
      });
  }, []);

  const nazwy = useMemo(
    () => new Map((slowniki?.technologie ?? []).map((t) => [t.id, t.nazwa])),
    [slowniki],
  );

  // Podpowiedzi ze słownika technologii: technologii nie wpisuje się dowolnie
  const podpowiedzi = useMemo(() => {
    const f = fraza.trim().toLowerCase();
    if (!f || !slowniki) return [];
    const wybrane = new Set(profil.technologie.map((t) => t.technologia_id));
    return slowniki.technologie.filter((t) => t.nazwa.toLowerCase().includes(f) && !wybrane.has(t.id)).slice(0, 6);
  }, [fraza, slowniki, profil.technologie]);

  const ustaw = <K extends keyof Profil>(pole: K, wartosc: Profil[K]) => setProfil((p) => ({ ...p, [pole]: wartosc }));
  const dodajTechnologie = (id: number) => {
    ustaw("technologie", [...profil.technologie, { technologia_id: id, poziom: slowniki!.poziomy[0] }]);
    setFraza("");
  };
  const zmienTechnologie = (id: number, zmiana: Partial<TechnologiaProfilu> | null) =>
    ustaw(
      "technologie",
      zmiana === null
        ? profil.technologie.filter((t) => t.technologia_id !== id)
        : profil.technologie.map((t) => (t.technologia_id === id ? { ...t, ...zmiana } : t)),
    );
  const przelaczTalent = (talent: string) => {
    const obecne = profil.wynik_gallupa ?? [];
    ustaw("wynik_gallupa", obecne.includes(talent) ? obecne.filter((t) => t !== talent) : [...obecne, talent]);
  };

  const zapisz = async (e: FormEvent) => {
    e.preventDefault();
    setBlad(null);
    setZapisywanie(true);
    try {
      await api.zapiszProfil({
        ...profil,
        lata_doswiadczenia: Number(lata),
        wynik_gallupa: profil.wynik_gallupa?.length ? profil.wynik_gallupa : null,
      });
      navigate("/wyniki", { state: { generuj: true } }); // „Zapisz i wygeneruj”
    } catch (err) {
      setBlad((err as Error).message);
    } finally {
      setZapisywanie(false);
    }
  };

  const usunKonto = async () => {
    if (!window.confirm("Czy na pewno usunąć konto? Profil, ścieżki rozwoju i rekomendacje zostaną trwale usunięte.")) return;
    await api.usunKonto();
    onUsunietoKonto();
  };

  if (!slowniki) return <p>{blad ?? "Ładowanie…"}</p>;
  const talenty = profil.wynik_gallupa ?? [];

  return (
    <form className="karta formularz-profilu" onSubmit={zapisz}>
      <h1>Twój profil zawodowy</h1>

      <label>
        Stanowisko
        <select required value={profil.stanowisko} onChange={(e) => ustaw("stanowisko", e.target.value)}>
          <option value="" disabled>wybierz…</option>
          {slowniki.stanowiska.map((s) => <option key={s}>{s}</option>)}
        </select>
      </label>

      <label>
        Lata doświadczenia
        <input
          type="number" min={0} max={50} step={1} required value={lata}
          onChange={(e) => setLata(e.target.value)}
        />
      </label>

      <div className="pole">
        <span>Technologie</span>
        <div className="podpowiedzi">
          <input placeholder="wpisz, np. Py…" value={fraza} onChange={(e) => setFraza(e.target.value)} />
          {podpowiedzi.length > 0 && (
            <ul>
              {podpowiedzi.map((t) => (
                <li key={t.id}>
                  <button type="button" onClick={() => dodajTechnologie(t.id)}>{t.nazwa}</button>
                </li>
              ))}
            </ul>
          )}
        </div>
        {profil.technologie.map((t) => (
          <div className="technologia" key={t.technologia_id}>
            <span>{nazwy.get(t.technologia_id)}</span>
            <select value={t.poziom} onChange={(e) => zmienTechnologie(t.technologia_id, { poziom: e.target.value })}>
              {slowniki.poziomy.map((p) => <option key={p}>{p}</option>)}
            </select>
            <button type="button" className="link" onClick={() => zmienTechnologie(t.technologia_id, null)}>Usuń</button>
          </div>
        ))}
      </div>

      <label>
        Preferowany kierunek rozwoju
        <select required value={profil.preferencje} onChange={(e) => ustaw("preferencje", e.target.value)}>
          <option value="" disabled>wybierz…</option>
          {slowniki.kategorie.map((k) => <option key={k}>{k}</option>)}
        </select>
      </label>

      <fieldset className="talenty">
        <legend>Wynik testu Gallupa (opcjonalnie, maks. {MAKS_TALENTOW})</legend>
        {TALENTY_GALLUPA.map((t) => (
          <label key={t}>
            <input
              type="checkbox" checked={talenty.includes(t)} onChange={() => przelaczTalent(t)}
              disabled={!talenty.includes(t) && talenty.length >= MAKS_TALENTOW}
            />
            {t}
          </label>
        ))}
      </fieldset>

      {blad && <p className="blad">{blad}</p>}
      <div className="akcje">
        <button type="button" className="link niebezpieczny" onClick={usunKonto}>Usuń konto</button>
        <button type="submit" disabled={zapisywanie || profil.technologie.length === 0}>Zapisz i wygeneruj</button>
      </div>
    </form>
  );
}
