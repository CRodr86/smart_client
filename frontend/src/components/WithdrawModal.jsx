import { useState } from "react";
import { useTranslation } from "react-i18next";
import { requestPayout } from "../services/api";

// Payment methods and their form requirements per currency
const METHOD_CONFIG = {
  BRL: [
    { value: "pix", labelKey: "pix", fields: ["pix_key"] },
    {
      value: "bank_transfer",
      labelKey: "bank_transfer",
      fields: [
        "bank_agency",
        "bank_code",
        "bank_account_number",
        "bank_account_type",
        "bank_name",
      ],
    },
  ],
  ARS: [
    {
      value: "bank_transfer",
      labelKey: "bank_transfer",
      fields: ["bank_code", "bank_account_number", "bank_account_type"],
    },
  ],
  COP: [
    { value: "transfiya", labelKey: "transfiya", fields: ["transfer_value"] },
    { value: "breb", labelKey: "breb", fields: ["transfer_value"] },
    {
      value: "bank_transfer",
      labelKey: "bank_transfer",
      fields: ["bank_code", "bank_account_number", "bank_account_type"],
    },
  ],
};

const FIELD_LABEL_MAP = {
  pix_key: "pix_key",
  bank_agency: "bank_agency",
  bank_code: "bank_code",
  bank_account_number: "bank_account_number",
  bank_account_type: "bank_account_type",
  bank_name: "bank_name",
  transfer_value: "phone",
};

export default function WithdrawModal({ currency, maxAmount, onClose, onSuccess }) {
  const { t } = useTranslation();

  const methods = METHOD_CONFIG[currency] || [];
  const [method, setMethod] = useState(methods[0]?.value || "");
  const [amount, setAmount] = useState("");
  const [fields, setFields] = useState({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState(false);

  const selectedMethod = methods.find((m) => m.value === method);

  const handleFieldChange = (key, value) =>
    setFields((prev) => ({ ...prev, [key]: value }));

  /**
   * Build the method_data object expected by the backend based on
   * the selected payment method and the field values entered.
   */
  const buildMethodData = () => {
    if (!selectedMethod) return {};
    if (method === "pix") {
      return { transfer: { value: fields.pix_key } };
    }
    if (method === "transfiya" || method === "breb") {
      return { transfer: { value: fields.transfer_value } };
    }
    if (method === "bank_transfer") {
      const bt = {
        bank_code: fields.bank_code,
        bank_account_number: fields.bank_account_number,
        bank_account_type: fields.bank_account_type || "SAVINGS",
      };
      if (fields.bank_agency) bt.bank_agency = fields.bank_agency;
      if (fields.bank_name) bt.bank_name = fields.bank_name;
      return { bank_transfer: bt };
    }
    return {};
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    const parsed = parseFloat(amount);
    if (!parsed || parsed <= 0) {
      setError(t("error_generic"));
      return;
    }
    if (parsed > parseFloat(maxAmount)) {
      setError(t("insufficient_balance"));
      return;
    }
    setLoading(true);
    try {
      await requestPayout({
        currency,
        amount: parsed,
        payment_method: method,
        method_data: buildMethodData(),
      });
      setSuccess(true);
      onSuccess();
      setTimeout(onClose, 2500);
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
          {t("withdraw")} — {t(currency)}
        </h3>

        {success ? (
          <div className="modal-success">
            <div className="modal-success-icon">✓</div>
            <p>{t("payout_submitted")}</p>
          </div>
        ) : (
          <form onSubmit={handleSubmit}>
            <label>{t("amount")}</label>
            <input
              type="number"
              min="0.01"
              step="0.01"
              max={maxAmount}
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              required
            />

            <label>{t("payment_method")}</label>
            <select value={method} onChange={(e) => { setMethod(e.target.value); setFields({}); }}>
              {methods.map((m) => (
                <option key={m.value} value={m.value}>
                  {m.labelKey === "bank_transfer" ? "Bank Transfer" : m.labelKey === "pix" ? "PIX" : m.value.toUpperCase()}
                </option>
              ))}
            </select>

            {selectedMethod?.fields.map((fieldKey) => (
              <div key={fieldKey}>
                <label>{t(FIELD_LABEL_MAP[fieldKey] || fieldKey)}</label>
                {fieldKey === "bank_account_type" ? (
                  <select
                    value={fields[fieldKey] || "SAVINGS"}
                    onChange={(e) => handleFieldChange(fieldKey, e.target.value)}
                  >
                    <option value="SAVINGS">{t("savings")}</option>
                    <option value="CHECKING">{t("checking")}</option>
                  </select>
                ) : (
                  <input
                    value={fields[fieldKey] || ""}
                    onChange={(e) => handleFieldChange(fieldKey, e.target.value)}
                    required
                  />
                )}
              </div>
            ))}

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
        )}
      </div>
    </div>
  );
}
