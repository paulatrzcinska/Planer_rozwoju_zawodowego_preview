// Układ aplikacji i nawigacja: Profil | Wyniki | Rekomendacje | Trendy.
import { useState, type ReactNode } from "react";
import { Navigate, NavLink, Route, Routes, useNavigate } from "react-router-dom";
import { token } from "./api";
import Powitanie from "./strony/Powitanie";
import ProfilStrona from "./strony/Profil";
import Rekomendacje from "./strony/Rekomendacje";
import TrendyStrona from "./strony/Trendy";
import Wyniki from "./strony/Wyniki";

function Uklad({ children, onWyloguj }: { children: ReactNode; onWyloguj: () => void }) {
  return (
    <div className="aplikacja">
      <header className="naglowek">
        <span className="logo">Planer rozwoju</span>
        <nav className="nawigacja">
          <NavLink to="/profil">Profil</NavLink>
          <NavLink to="/wyniki">Wyniki</NavLink>
          <NavLink to="/rekomendacje">Rekomendacje</NavLink>
          <NavLink to="/trendy">Trendy</NavLink>
        </nav>
        <button className="link" onClick={onWyloguj}>Wyloguj</button>
      </header>
      <main className="tresc">{children}</main>
    </div>
  );
}

export default function App() {
  const [zalogowany, setZalogowany] = useState(Boolean(token.pobierz()));
  const navigate = useNavigate();

  const wyloguj = () => {
    token.usun();
    setZalogowany(false);
    navigate("/");
  };
  const chronione = (strona: ReactNode) =>
    zalogowany ? <Uklad onWyloguj={wyloguj}>{strona}</Uklad> : <Navigate to="/" replace />;

  return (
    <Routes>
      <Route
        path="/"
        element={zalogowany ? <Navigate to="/wyniki" replace /> : <Powitanie onZalogowano={() => setZalogowany(true)} />}
      />
      <Route path="/profil" element={chronione(<ProfilStrona onUsunietoKonto={wyloguj} />)} />
      <Route path="/wyniki" element={chronione(<Wyniki />)} />
      <Route path="/rekomendacje" element={chronione(<Rekomendacje />)} />
      <Route path="/trendy" element={chronione(<TrendyStrona />)} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
