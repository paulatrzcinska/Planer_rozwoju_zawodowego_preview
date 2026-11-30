// Ekran trendów rynkowych.
import { useEffect, useState } from "react";
import { api, formatDaty, type Trendy } from "../api";

export default function TrendyStrona() {
  const [stanowiska, setStanowiska] = useState<string[]>([]);
  const [stanowisko, setStanowisko] = useState("");
  const [trendy, setTrendy] = useState<Trendy | null>(null);
  const [blad, setBlad] = useState<string | null>(null);

  useEffect(() => {
    api.slowniki().then((s) => setStanowiska(s.stanowiska)).catch((e) => setBlad(e.message));
    api.profil().then((p) => setStanowisko(p.stanowisko)).catch(() => setStanowisko("Backend Developer"));
  }, []);

  useEffect(() => {
    if (stanowisko) api.trendy(stanowisko, 30).then(setTrendy).catch((e) => setBlad(e.message));
  }, [stanowisko]);

  const kategorie = new Map<string, Trendy["technologie"]>();
  trendy?.technologie.forEach((t) => kategorie.set(t.kategoria, [...(kategorie.get(t.kategoria) ?? []), t]));

  return (
    <div className="karta trendy">
      <div className="naglowek-sekcji">
        <h1>Trendy rynkowe</h1>
        <select value={stanowisko} onChange={(e) => setStanowisko(e.target.value)}>
          {stanowiska.map((s) => <option key={s}>{s}</option>)}
        </select>
      </div>
      {blad && <p className="blad">{blad}</p>}
      {trendy && (
        <>
          <p className="podtytul">
            {trendy.liczba_ofert} ofert · dane z dnia {formatDaty(trendy.dane_rynkowe_z_dnia)}
          </p>
          <section className="rosnace">
            <h2>Rosnące znaczenie</h2>
            {!trendy.rosnace.dostepny ? (
              <p className="podtytul">
                Za mało danych do porównania okresów: potrzeba co najmniej {trendy.rosnace.min_ofert} nowych
                i {trendy.rosnace.min_ofert} wcześniejszych ofert (jest {trendy.rosnace.liczba_ofert_nowych}{" "}
                i {trendy.rosnace.liczba_ofert_wczesniejszych}).
              </p>
            ) : trendy.rosnace.technologie.length === 0 ? (
              <p className="podtytul">Żadna technologia nie zyskała co najmniej {trendy.rosnace.prog_pp} pp.</p>
            ) : (
              <>
                <p className="podtytul">
                  Oferty z ostatniego pobrania ({trendy.rosnace.liczba_ofert_nowych}) wobec wcześniejszych
                  ({trendy.rosnace.liczba_ofert_wczesniejszych}); wzrost udziału o co najmniej {trendy.rosnace.prog_pp} pp.
                </p>
                {trendy.rosnace.technologie.map((t) => (
                  <div className="pasek" key={t.nazwa}>
                    <span className="nazwa">{t.nazwa}</span>
                    <span className="wykres"><span style={{ width: `${t.udzial_biezacy}%` }} /></span>
                    <span className="wartosc">
                      {t.udzial_poprzedni}% → {t.udzial_biezacy}% (+{t.zmiana_pp} pp)
                    </span>
                  </div>
                ))}
              </>
            )}
          </section>
          {[...kategorie.entries()].map(([kategoria, technologie]) => (
            <section key={kategoria}>
              <h2>{kategoria}</h2>
              {technologie.map((t) => (
                <div className="pasek" key={t.nazwa}>
                  <span className="nazwa">{t.nazwa}</span>
                  <span className="wykres"><span style={{ width: `${t.udzial_w_ofertach}%` }} /></span>
                  <span className="wartosc">{t.udzial_w_ofertach}% ({t.liczba_ofert})</span>
                </div>
              ))}
            </section>
          ))}
        </>
      )}
    </div>
  );
}
