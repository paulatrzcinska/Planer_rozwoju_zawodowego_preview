// Ekran 3: wyniki — mapa kompetencji i ścieżka rozwoju w etapach.
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { api, BladApi, formatDaty, type Profil, type Sciezka, type Slowniki, type Trendy } from "../api";
import BrakSciezki from "./BrakSciezki";

const HORYZONTY = [3, 6, 9, 12];

interface WierszMapy { kategoria: string; posiadane: string[]; luki: { nazwa: string; udzial: number }[] }

// Mapa kompetencji: technologie z profilu (✓) i luki — technologie powyżej progu spoza profilu (✗)
function zbudujMape(profil: Profil, trendy: Trendy, prog: number): WierszMapy[] {
  const posiadane = new Set(profil.technologie.map((t) => t.nazwa));
  const wiersze = new Map<string, WierszMapy>();
  const wiersz = (k: string) => wiersze.get(k) ?? wiersze.set(k, { kategoria: k, posiadane: [], luki: [] }).get(k)!;
  profil.technologie.forEach((t) => wiersz(t.kategoria!).posiadane.push(t.nazwa!));
  trendy.technologie
    .filter((t) => t.udzial_w_ofertach >= prog && !posiadane.has(t.nazwa))
    .forEach((t) => wiersz(t.kategoria).luki.push({ nazwa: t.nazwa, udzial: t.udzial_w_ofertach }));
  return [...wiersze.values()].sort((a, b) => a.kategoria.localeCompare(b.kategoria, "pl"));
}

export default function Wyniki() {
  const [profil, setProfil] = useState<Profil | null>(null);
  const [mapa, setMapa] = useState<WierszMapy[]>([]);
  const [trendy, setTrendy] = useState<Trendy | null>(null);
  const [sciezka, setSciezka] = useState<Sciezka | null>(null);
  const [horyzont, setHoryzont] = useState(12);
  const [generowanie, setGenerowanie] = useState(false);
  const [blad, setBlad] = useState<string | null>(null);
  const [brakProfilu, setBrakProfilu] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const uruchomiono = useRef(false);

  const generuj = useCallback(async (miesiace: number) => {
    setBlad(null);
    setGenerowanie(true); // wskaźnik postępu
    try {
      setSciezka(await api.generuj(miesiace));
    } catch (e) {
      setBlad((e as Error).message);
    } finally {
      setGenerowanie(false);
    }
  }, []);

  useEffect(() => {
    (async () => {
      try {
        const [p, s]: [Profil, Slowniki] = await Promise.all([api.profil(), api.slowniki()]);
        const t = await api.trendy(p.stanowisko, 200);
        setProfil(p);
        setTrendy(t);
        setMapa(zbudujMape(p, t, s.prog_luki));
        // Po „Zapisz i wygeneruj” na ekranie profilu generujemy od razu nową ścieżkę
        if (location.state?.generuj && !uruchomiono.current) {
          uruchomiono.current = true;
          navigate(location.pathname, { replace: true, state: null });
          await generuj(horyzont);
        } else {
          setSciezka(await api.najnowszaSciezka().catch(() => null));
        }
      } catch (e) {
        if (e instanceof BladApi && e.status === 404) setBrakProfilu(true); // brak profilu, więc i ścieżki
        else setBlad((e as Error).message);
      }
    })();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (brakProfilu) return <BrakSciezki />;
  if (!profil) return <p>{blad ?? "Ładowanie…"}</p>;
  const ostrzezenie = sciezka?.ostrzezenie;

  return (
    <div className="wyniki">
      {ostrzezenie && <p className="ostrzezenie">(!) {ostrzezenie}</p>}

      <section className="karta">
        <h1>Mapa kompetencji</h1>
        <p className="podtytul">
          {profil.stanowisko} · {trendy?.liczba_ofert} ofert z {formatDaty(trendy?.dane_rynkowe_z_dnia ?? null)}
        </p>
        <table className="mapa">
          <tbody>
            {mapa.map((w) => (
              <tr key={w.kategoria}>
                <th>{w.kategoria}</th>
                <td>
                  {w.posiadane.map((n) => <span key={n} className="posiadana">{n} ✓</span>)}
                  {w.luki.map((l) => <span key={l.nazwa} className="luka">{l.nazwa} ✗ {l.udzial}%</span>)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="legenda">✓ posiadane &nbsp; ✗ luka (udział w ofertach u(t))</p>
      </section>

      <section className="karta">
        <div className="naglowek-sekcji">
          <h2>Ścieżka rozwoju {sciezka && `(${sciezka.horyzont_miesiecy} miesięcy)`}</h2>
          <div className="generowanie">
            <select value={horyzont} onChange={(e) => setHoryzont(Number(e.target.value))} disabled={generowanie}>
              {HORYZONTY.map((h) => <option key={h} value={h}>{h} miesięcy</option>)}
            </select>
            <button onClick={() => generuj(horyzont)} disabled={generowanie}>
              {sciezka ? "Wygeneruj ponownie" : "Wygeneruj"}
            </button>
          </div>
        </div>

        {generowanie && (
          <p className="postep"><span className="spinner" /> Generowanie ścieżki rozwoju… (zwykle kilka sekund)</p>
        )}
        {blad && <p className="blad">{blad}</p>}

        {sciezka && !generowanie && (
          <>
            <p className="uzasadnienie">{sciezka.uzasadnienie}</p>
            {sciezka.etapy.map((e) => (
              <article key={e.numer} className="etap">
                <h3>
                  Etap {e.numer} (mies. {e.miesiac_od}–{e.miesiac_do}): {e.technologia}
                  <small>
                    {" "}· {e.udzial_w_ofertach}% ofert
                    {profil && e.udzial_dotyczy_stanowiska !== profil.stanowisko && ` (${e.udzial_dotyczy_stanowiska})`}
                  </small>
                </h3>
                <p>{e.plan_dzialan}</p>
                <Link to={`/rekomendacje#etap-${e.numer}`}>Rekomendacje &gt;</Link>
              </article>
            ))}
          </>
        )}
        {!sciezka && !generowanie && !blad && <p>Wybierz horyzont planu i wygeneruj ścieżkę rozwoju.</p>}
      </section>
    </div>
  );
}
