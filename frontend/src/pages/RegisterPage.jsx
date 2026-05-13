import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { registerUser } from "../services/api";
import { useAuth } from "../context/AuthContext";

// Valid document types per country
const DOCUMENT_TYPES = {
  BRA: ["CPF", "Passaporte"],
  ARG: ["DNI", "PASS", "CUIT"],
  COL: ["CC", "CE", "NIT", "PA"],
};

const INITIAL_FORM = {
  name: "",
  email: "",
  password: "",
  country: "BRA",
  phone: "",
  address_1: "",
  address_2: "",
  number: "",
  neighborhood: "",
  city: "",
  state: "",
  postal_code: "",
  country_code: "BRA",
  document_type: "CPF",
  document_number: "",
};

export default function RegisterPage() {
  const { t } = useTranslation();
  const { login } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState(INITIAL_FORM);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleChange = (e) => {
    const { name, value } = e.target;
    const updated = { ...form, [name]: value };

    // Keep country_code in sync with country; reset document type
    if (name === "country") {
      updated.country_code = value;
      updated.document_type = DOCUMENT_TYPES[value][0];
    }

    setForm(updated);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await registerUser(form);
      login(res.data.user, res.data.access_token);
      navigate("/wallet");
    } catch (err) {
      setError(err.response?.data?.error || t("error_generic"));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-container">
      <h2>{t("register")}</h2>
      <form onSubmit={handleSubmit} className="auth-form">

        {/* Personal info */}
        <fieldset>
          <legend>Informações pessoais / Información personal</legend>

          <label>{t("name")}</label>
          <input name="name" value={form.name} onChange={handleChange} required />

          <label>{t("email")}</label>
          <input type="email" name="email" value={form.email} onChange={handleChange} required />

          <label>{t("password")} <small>({t("password_hint")})</small></label>
          <input type="password" name="password" value={form.password} onChange={handleChange} required minLength={8} />

          <label>{t("country")}</label>
          <select name="country" value={form.country} onChange={handleChange}>
            <option value="BRA">Brasil</option>
            <option value="ARG">Argentina</option>
            <option value="COL">Colombia</option>
          </select>

          <label>{t("phone")} <small>({t("phone_hint")})</small></label>
          <input name="phone" value={form.phone} onChange={handleChange} required placeholder="+55 11 912345678" />
        </fieldset>

        {/* Document */}
        <fieldset>
          <legend>{t("document_type")}</legend>

          <label>{t("document_type")}</label>
          <select name="document_type" value={form.document_type} onChange={handleChange}>
            {(DOCUMENT_TYPES[form.country] || []).map((dt) => (
              <option key={dt} value={dt}>{dt}</option>
            ))}
          </select>

          <label>{t("document_number")}</label>
          <input name="document_number" value={form.document_number} onChange={handleChange} required />
        </fieldset>

        {/* Address */}
        <fieldset>
          <legend>{t("address")}</legend>

          <label>{t("address_1")}</label>
          <input name="address_1" value={form.address_1} onChange={handleChange} required />

          <label>{t("address_2")}</label>
          <input name="address_2" value={form.address_2} onChange={handleChange} />

          <label>{t("number")}</label>
          <input name="number" value={form.number} onChange={handleChange} required />

          <label>{t("neighborhood")}</label>
          <input name="neighborhood" value={form.neighborhood} onChange={handleChange} required />

          <label>{t("city")}</label>
          <input name="city" value={form.city} onChange={handleChange} required />

          <label>{t("state")}</label>
          <input name="state" value={form.state} onChange={handleChange} required />

          <label>{t("postal_code")}</label>
          <input name="postal_code" value={form.postal_code} onChange={handleChange} required />
        </fieldset>

        {error && <p className="error-msg">{error}</p>}

        <button type="submit" disabled={loading}>
          {loading ? t("loading") : t("register")}
        </button>
      </form>

      <p>
        {t("has_account")}{" "}
        <Link to="/login">{t("login")}</Link>
      </p>
    </div>
  );
}
