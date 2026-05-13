import { useState } from "react";
import { useTranslation } from "react-i18next";
import { createCheckout } from "../services/api";

export default function DepositModal({ currency, onClose, onSuccess }) {
  const { t } = useTranslation();
  const [amount, setAmount] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    const parsed = parseFloat(amount);
    if (!parsed || parsed <= 0) {
      setError(t("error_generic"));
      return;
    }
    setLoading(true);
    try {
      const res = await createCheckout({ currency, amount: parsed });
      const checkoutUrl = res.data.checkout_url;
      // Redirect to Smartfastpay checkout page
      window.location.href = checkoutUrl;
    } catch (err) {
      setError(err.response?.data?.error || t("error_generic"));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-overlay">
      <div className="modal">
        <h3>
          {t("deposit")} — {t(currency)}
        </h3>
        <form onSubmit={handleSubmit}>
          <label>{t("amount")}</label>
          <input
            type="number"
            min="0.01"
            step="0.01"
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
            required
          />
          {error && <p className="error-msg">{error}</p>}
          <div className="modal-actions">
            <button type="submit" disabled={loading}>
              {loading ? t("loading") : t("confirm")}
            </button>
            <button type="button" onClick={onClose}>
              {t("cancel")}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
