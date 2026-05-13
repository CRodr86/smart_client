import { createContext, useContext, useState, useEffect } from "react";
import i18n from "../i18n";

const AuthContext = createContext(null);

const COUNTRY_LANG = { BRA: "pt", ARG: "es", COL: "es" };

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => {
    const stored = localStorage.getItem("sfp_user");
    return stored ? JSON.parse(stored) : null;
  });

  // Set language based on country whenever user changes
  useEffect(() => {
    if (user?.country) {
      const lang = COUNTRY_LANG[user.country] || "pt";
      i18n.changeLanguage(lang);
    }
  }, [user]);

  const login = (userData, token) => {
    localStorage.setItem("sfp_token", token);
    localStorage.setItem("sfp_user", JSON.stringify(userData));
    setUser(userData);
  };

  const logout = () => {
    localStorage.removeItem("sfp_token");
    localStorage.removeItem("sfp_user");
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
