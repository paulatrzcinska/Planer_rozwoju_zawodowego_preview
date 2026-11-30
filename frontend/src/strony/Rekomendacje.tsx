// Ekran 4: rekomendacje — tematy do nauki z odnośnikami do platform kursowych i certyfikaty.
import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { api, BladApi, type Sciezka } from "../api";
import BrakSciezki from "./BrakSciezki";

export default function Rekomendacje() {
  const [sciezka, setSciezka] = useState<Sciezka | null>(null);
  const [blad, setBlad] = useState<string | null>(null);
  const [brakSciezki, setBrakSciezki] = useState(false);
  const { hash } = useLocation();

  useEffect(() => {
    api
      .najnowszaSciezka()
      .then(setSciezka)
      .catch((e) => (e instanceof BladApi && e.status === 404 ? setBrakSciezki(true) : setBlad(e.message)));
  }, []);

  useEffect(() => {
    if (sciezka && hash) document.querySelector(hash)?.scrollIntoView({ behavior: "smooth" });
  }, [sciezka, hash]);

  if (brakSciezki) return <BrakSciezki />;
  if (blad) return <p className="blad">{blad}</p>;
  if (!sciezka) return <p>Ładowanie…</p>;

  return (
    <div className="rekomendacje">
      <h1>Rekomendacje</h1>
      <p className="podtytul">
        Rekomendacje wskazują, z jakiego obszaru warto zrobić kurs - konkretny kurs wybierasz na platformie.
      </p>
      {sciezka.etapy.map((e) => (
        <section key={e.numer} id={`etap-${e.numer}`} className="karta">
          <h2>
            Etap {e.numer} (mies. {e.miesiac_od}–{e.miesiac_do}): {e.technologia}
          </h2>

          <h3>Temat do nauki</h3>
          <p>
            {e.technologia} <small>({e.kategoria})</small> - szukaj kursów:{" "}
            {Object.entries(e.linki_do_kursow).map(([platforma, link], i) => (
              <span key={platforma}>
                {i > 0 && ", "}
                <a href={link} target="_blank" rel="noopener noreferrer">{platforma}</a>
              </span>
            ))}
          </p>

          <h3>Certyfikaty</h3>
          {e.certyfikaty.length === 0 ? (
            <p className="brak">Brak certyfikatu na liście dla tej technologii.</p>
          ) : (
            <ul className="certyfikaty">
              {e.certyfikaty.map((c) => (
                <li key={c.nazwa}>
                  <a href={c.link} target="_blank" rel="noopener noreferrer">{c.nazwa}</a>
                  <small> · {c.wystawca} · poziom {c.poziom}</small>
                </li>
              ))}
            </ul>
          )}
        </section>
      ))}
    </div>
  );
}
