// Komunikat dla ekranów „Wyniki” i „Rekomendacje”, gdy użytkownik nie ma jeszcze ścieżki rozwoju.
import { Link } from "react-router-dom";

export default function BrakSciezki() {
  return (
    <p>
      Nie wygenerowano jeszcze ścieżki rozwoju. <Link to="/profil">Przejdź do profilu</Link>, aby wygenerować
      ścieżkę.
    </p>
  );
}
