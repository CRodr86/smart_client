import { Link, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "../context/AuthContext";
import i18n from "../i18n";

export default function Navbar() {
  const { t } = useTranslation();
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  const toggleLang = () => {
    const next = i18n.language.startsWith("pt") ? "es" : "pt";
    i18n.changeLanguage(next);
  };

  return (
    <nav className="navbar">
      <Link to="/" className="nav-brand">
        {t("app_name")}
      </Link>

      <div className="nav-links">
        {user ? (
          <>
            <Link to="/wallet">{t("wallet")}</Link>
            <span className="nav-user">{user.name.split(" ")[0]}</span>
            <button className="btn-link" onClick={toggleLang}>
              {i18n.language.startsWith("pt") ? "ES" : "PT"}
            </button>
            <button className="btn-link" onClick={handleLogout}>
              {t("logout")}
            </button>
          </>
        ) : (
          <>
            <Link to="/login">{t("login")}</Link>
            <Link to="/register">{t("register")}</Link>
            <button className="btn-link" onClick={toggleLang}>
              {i18n.language.startsWith("pt") ? "ES" : "PT"}
            </button>
          </>
        )}
      </div>
    </nav>
  );
}
