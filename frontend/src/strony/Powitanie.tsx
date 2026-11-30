// Ekran 1: powitanie, opis działania aplikacji i zgoda na przetwarzanie danych.
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api, BladApi, token } from "../api";

export default function Powitanie({ onZalogowano }: { onZalogowano: () => void }) {
  const [tryb, setTryb] = useState<"rejestracja" | "logowanie">("rejestracja");
  const [email, setEmail] = useState("");
  const [haslo, setHaslo] = useState("");
  const [zgoda, setZgoda] = useState(false);
  const [blad, setBlad] = useState<string | null>(null);
  const [wysylanie, setWysylanie] = useState(false);
  const navigate = useNavigate();

  const wyslij = async (e: FormEvent) => {
    e.preventDefault();
    setBlad(null);
    setWysylanie(true);
    try {
      const odp =
        tryb === "rejestracja" ? await api.rejestracja(email, haslo, zgoda) : await api.logowanie(email, haslo);
      token.zapisz(odp.access_token);
      // Bez profilu (nowe konto albo profil nieuzupełniony) — od razu do profilu, w przeciwnym razie do wyników
      const maProfil =
        tryb === "logowanie" &&
        (await api.profil().then(
          () => true,
          (e) => !(e instanceof BladApi && e.status === 404),
        ));
      onZalogowano();
      navigate(maProfil ? "/wyniki" : "/profil");
    } catch (err) {
      setBlad((err as Error).message);
    } finally {
      setWysylanie(false);
    }
  };

  return (
    <div className="powitanie">
      <section className="opis">
        <h1>Planer rozwoju zawodowego</h1>
        <p>
          Aplikacja porównuje Twoje kompetencje z wymaganiami z aktualnych ofert pracy w branży IT, wskazuje luki
          kompetencyjne i proponuje ścieżkę rozwoju podzieloną na etapy - z tematami do nauki i certyfikatami.
        </p>
        <ol>
          <li>Uzupełnij profil: stanowisko, doświadczenie i znane technologie.</li>
          <li>System porówna profil z ofertami pracy dla Twojego stanowiska.</li>
          <li>Otrzymasz plan rozwoju na 3–12 miesięcy z rekomendacjami.</li>
        </ol>
      </section>

      <form className="karta formularz-konta" onSubmit={wyslij}>
        <h2>{tryb === "rejestracja" ? "Załóż konto" : "Zaloguj się"}</h2>
        <label>
          E-mail
          <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </label>
        <label>
          Hasło {tryb === "rejestracja" && <small>(min. 8 znaków)</small>}
          <input type="password" required minLength={8} value={haslo} onChange={(e) => setHaslo(e.target.value)} />
        </label>

        {tryb === "rejestracja" && (
          <label className="zgoda">
            <input type="checkbox" checked={zgoda} onChange={(e) => setZgoda(e.target.checked)} />
            <span>
              Wyrażam zgodę na przetwarzanie moich danych (adres e-mail i profil zawodowy) w celu wygenerowania
              rekomendacji rozwojowych. Dane mogę w każdej chwili usunąć wraz z kontem. Do zewnętrznego modelu
              językowego trafiają wyłącznie dane zawodowe, bez adresu e-mail.
            </span>
          </label>
        )}

        {blad && <p className="blad">{blad}</p>}
        <button type="submit" disabled={wysylanie || (tryb === "rejestracja" && !zgoda)}>
          {tryb === "rejestracja" ? "Załóż konto" : "Zaloguj"}
        </button>
        <button
          type="button"
          className="link"
          onClick={() => {
            setTryb(tryb === "rejestracja" ? "logowanie" : "rejestracja");
            setBlad(null);
          }}
        >
          {tryb === "rejestracja" ? "Mam już konto - zaloguj się" : "Nie mam konta - zarejestruj się"}
        </button>
      </form>
    </div>
  );
}
