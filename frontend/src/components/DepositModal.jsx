import { useState, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { useAuth } from "../context/AuthContext";
import { createPayin } from "../services/api";

// ── Payment methods available per country ────────────────────────────────────
const COUNTRY_METHODS = {
  BRA: [
    { id: "pix",          icon: "⚡", labelKey: "method_pix" },
    { id: "bank_transfer",icon: "🏦", labelKey: "method_bank_transfer" },
    { id: "boleto",       icon: "📄", labelKey: "method_boleto" },
    { id: "picpay",       icon: "💚", labelKey: "method_picpay" },
    { id: "credit_card",  icon: "💳", labelKey: "method_credit_card" },
  ],
  ARG: [
    { id: "bank_transfer",icon: "🏦", labelKey: "method_bank_transfer" },
    { id: "wallet",       icon: "📱", labelKey: "method_wallet_qr" },
  ],
  COL: [
    { id: "pse",          icon: "🏦", labelKey: "method_pse" },
    { id: "nequi",        icon: "💜", labelKey: "method_nequi" },
    { id: "nequi_v2",     icon: "💜", labelKey: "method_nequi_hpp" },
    { id: "bancolombia",  icon: "🏦", labelKey: "method_bancolombia" },
    { id: "transfiya",    icon: "💱", labelKey: "method_transfiya" },
    { id: "breb",         icon: "📱", labelKey: "method_breb" },
    { id: "efecty",       icon: "💰", labelKey: "method_efecty" },
  ],
};

// PSE bank list (Colombia)
const PSE_BANKS = [
  { code: "1007", name: "Bancolombia" },
  { code: "1006", name: "Banco de Bogotá" },
  { code: "1551", name: "Davivienda" },
  { code: "1040", name: "Banco Agrario" },
  { code: "1052", name: "AV Villas" },
  { code: "1032", name: "Banco Caja Social" },
  { code: "1023", name: "Citibank Colombia" },
  { code: "1062", name: "Falabella" },
  { code: "1058", name: "Banco Procredit" },
  { code: "1060", name: "Banco Pichincha" },
  { code: "1066", name: "Banco Cooperativo Coopcentral" },
];

// Methods that open a URL in a new tab (no in-app payment data to render)
const REDIRECT_METHODS = new Set([
  "pse", "nequi", "nequi_v2", "bancolombia", "efecty", "credit_card",
]);

// Methods that auto-close the modal after payment is initiated
const AUTO_CLOSE_METHODS = new Set([
  "pse", "nequi", "nequi_v2", "bancolombia", "efecty", "credit_card", "transfiya",
]);

const AUTO_CLOSE_SECONDS = 30;

const PAID_STATUSES = new Set(["paid", "success", "authorized"]);
const FAILED_STATUSES = new Set(["cancelled", "canceled", "failed", "expired", "denied"]);

export default function DepositModal({ currency, onClose, onSuccess, transactions = [] }) {
  const { t } = useTranslation();
  const { user } = useAuth();
  const country = user?.country || "BRA";

  const [step, setStep] = useState("method"); // "method" | "form" | "result"
  const [method, setMethod] = useState(null);
  const [amount, setAmount] = useState("");
  const [bankCode, setBankCode] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [payment, setPayment] = useState(null);
  const [txId, setTxId] = useState(null);
  const [copied, setCopied] = useState(false);
  const [countdown, setCountdown] = useState(null);

  // Live status derived from the transactions list (updated via SSE + silentLoad)
  const liveStatus = txId
    ? (transactions.find((tx) => String(tx.id) === String(txId))?.status ?? "pending")
    : "pending";

  const methods = COUNTRY_METHODS[country] || [];

  // Auto-close countdown for redirect / no-action methods
  useEffect(() => {
    if (step !== "result" || !method || !AUTO_CLOSE_METHODS.has(method.id)) return;
    setCountdown(AUTO_CLOSE_SECONDS);
    const interval = setInterval(() => {
      setCountdown((n) => {
        if (n <= 1) {
          clearInterval(interval);
          onClose();
          return 0;
        }
        return n - 1;
      });
    }, 1000);
    return () => clearInterval(interval);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [step]);

  const handleSelectMethod = (m) => {
    setMethod(m);
    setError("");
    setStep("form");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    const parsed = parseFloat(amount);
    if (!parsed || parsed <= 0) {
      setError(t("error_generic"));
      return;
    }

    // Pre-open a blank window NOW — synchronously inside the user-gesture event —
    // so the browser won't classify the subsequent window.open as a popup after
    // the async API call returns (which would get blocked by popup blockers).
    // NOTE: do NOT pass noopener here — that causes window.open to return null
    // in Chrome/Firefox, making it impossible to navigate the pre-opened window.
    const isRedirect = REDIRECT_METHODS.has(method.id);
    const popupWin = isRedirect
      ? window.open("", "_blank")
      : null;

    setLoading(true);
    try {
      const body = { currency, amount: parsed, payment_method: method.id };
      if (method.id === "pse" && bankCode) {
        body.extra = { bank_code: bankCode };
      }
      const res = await createPayin(body);
      const { payment: pmtData, transaction_id } = res.data;
      setPayment(pmtData || {});
      if (transaction_id) setTxId(transaction_id);

      // Navigate the pre-opened window to the payment URL
      if (popupWin) {
        if (pmtData?.url) {
          popupWin.location.href = pmtData.url;
        } else {
          popupWin.close();
        }
      }

      setStep("result");
      onSuccess?.();
    } catch (err) {
      if (popupWin) popupWin.close();
      setError(err.response?.data?.error || t("error_generic"));
    } finally {
      setLoading(false);
    }
  };

  const handleCopy = (text) => {
    navigator.clipboard.writeText(text).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };

  // ── Live status banner (reacts to SSE-driven transaction updates) ─────────
  const StatusBanner = () => {
    const isPaid   = PAID_STATUSES.has(liveStatus);
    const isFailed = FAILED_STATUSES.has(liveStatus);
    return (
      <div className={`payment-pending-banner${isPaid ? " banner-paid" : isFailed ? " banner-failed" : ""}`}>
        <div className="pending-banner-row">
          <span className="pending-check">{isPaid ? "✓" : isFailed ? "✕" : "⏳"}</span>
          <div>
            <p className="pending-title">
              {isPaid ? t("status_paid") : isFailed ? t("status_failed") : t("tx_created")}
            </p>
            <p className="pending-subtitle">
              {isPaid ? t("payment_confirmed") : isFailed ? t("payment_failed") : t("awaiting_payment_confirmation")}
            </p>
          </div>
          <span className={`pending-badge${isPaid ? " badge-paid" : isFailed ? " badge-failed" : ""}`}>
            {isPaid ? t("status_paid") : isFailed ? t("status_failed") : t("status_pending")}
          </span>
        </div>
        {!isPaid && !isFailed && (
          <p className="pending-auto-note">{t("balance_auto_update")}</p>
        )}
      </div>
    );
  };

  // ── Payment result renderer ───────────────────────────────────────────────
  const renderResult = () => {
    const m = (payment && payment.method) || method?.id;

    // PIX — copy-paste code
    if (m === "pix") {
      return (
        <div className="payment-result">
          <StatusBanner />
          <p className="payment-result-title">{t("pix_instructions")}</p>
          {payment.qr_code && (
            <>
              <div className="payment-code">{payment.qr_code}</div>
              <button className="btn-copy" onClick={() => handleCopy(payment.qr_code)}>
                {copied ? t("copied") : t("copy")}
              </button>
            </>
          )}
          {payment.url && (
            <a href={payment.url} target="_blank" rel="noopener noreferrer" className="btn-pay">
              {t("open_payment_page")}
            </a>
          )}
        </div>
      );
    }

    // Boleto — barcode + print link
    if (m === "boleto") {
      return (
        <div className="payment-result">
          <StatusBanner />
          <p className="payment-result-title">{t("boleto_instructions")}</p>
          {payment.bar_code && (
            <>
              <div className="payment-code">{payment.bar_code}</div>
              <button className="btn-copy" onClick={() => handleCopy(payment.bar_code)}>
                {copied ? t("copied") : t("copy")}
              </button>
            </>
          )}
          {payment.url && (
            <a href={payment.url} target="_blank" rel="noopener noreferrer" className="btn-pay">
              {t("open_payment_page")}
            </a>
          )}
        </div>
      );
    }

    // PicPay — QR + app link
    if (m === "picpay") {
      return (
        <div className="payment-result">
          <StatusBanner />
          <p className="payment-result-title">{t("picpay_instructions")}</p>
          {payment.qr_code && (
            <>
              <div className="payment-code small">{payment.qr_code}</div>
              <button className="btn-copy" onClick={() => handleCopy(payment.qr_code)}>
                {copied ? t("copied") : t("copy")}
              </button>
            </>
          )}
          {payment.url && (
            <a href={payment.url} target="_blank" rel="noopener noreferrer" className="btn-pay">
              {t("open_payment_page")}
            </a>
          )}
        </div>
      );
    }

    // Bank transfer — details table
    if (m === "bank_transfer") {
      const rows = [
        [t("bank_name"),           payment.name       || payment.bankName],
        [t("bank_code"),           payment.code],
        [t("bank_agency"),         payment.agency],
        [t("bank_account_number"), payment.account    || payment.accountNumber],
        [t("bank_account_type"),   payment.account_operation],
        [t("document"),            payment.document],
        [t("beneficiary"),         payment.beneficiary || payment.beneficiaryName],
        ["Operation ID",           payment.operationId],
      ].filter(([, v]) => v);

      return (
        <div className="payment-result">
          <StatusBanner />
          <p className="payment-result-title">{t("bank_transfer_instructions")}</p>
          <table className="payment-details-table">
            <tbody>
              {rows.map(([label, value]) => (
                <tr key={label}>
                  <td className="detail-label">{label}</td>
                  <td className="detail-value">{value}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {payment.url && (
            <a href={payment.url} target="_blank" rel="noopener noreferrer" className="btn-pay">
              {t("open_payment_page")}
            </a>
          )}
        </div>
      );
    }

    // Breb — base64 QR image + key
    if (m === "breb") {
      return (
        <div className="payment-result">
          <StatusBanner />
          {payment.qr_code && (
            <img
              src={`data:image/png;base64,${payment.qr_code}`}
              alt="QR Code"
              className="qr-image"
            />
          )}
          {payment.breb_key && (
            <>
              <p className="payment-result-title">
                {t("payment_key")}: <strong>{payment.breb_key}</strong>
              </p>
              <button className="btn-copy" onClick={() => handleCopy(payment.breb_key)}>
                {copied ? t("copied") : t("copy")}
              </button>
            </>
          )}
          {payment.url && (
            <a href={payment.url} target="_blank" rel="noopener noreferrer" className="btn-pay">
              {t("open_payment_page")}
            </a>
          )}
        </div>
      );
    }

    // Wallet QR (ARG) — QR URL as image + open link
    if (m === "wallet") {
      const qrSrc = payment.qr_url || payment.qr_code;
      return (
        <div className="payment-result">
          <StatusBanner />
          {qrSrc && (
            <img
              src={qrSrc}
              alt="QR Code"
              className="qr-image"
              onError={(e) => { e.target.style.display = "none"; }}
            />
          )}
          {payment.url && (
            <a href={payment.url} target="_blank" rel="noopener noreferrer" className="btn-pay">
              {t("open_payment_page")}
            </a>
          )}
        </div>
      );
    }

    // Transfiya — no payment data, pending confirmation
    if (m === "transfiya") {
      return (
        <div className="payment-result">
          <StatusBanner />
          <p className="payment-result-title">{t("transfiya_instructions")}</p>
        </div>
      );
    }

    // Redirect methods (PSE, nequi, bancolombia, efecty, credit_card, …)
    // URL was auto-opened on submit; show confirmation + countdown + re-open button
    if (payment?.url) {
      return (
        <div className="payment-result">
          <StatusBanner />
          <div className="page-opened-chip">
            <span>↗</span> {t("page_opened_new_tab")}
          </div>
          <p className="payment-result-title">{t("redirect_complete_instructions")}</p>
          <a href={payment.url} target="_blank" rel="noopener noreferrer" className="btn-pay">
            {t("reopen_payment_page")}
          </a>
          {countdown !== null && (
            <p className="auto-close-note">{t("closing_in", { count: countdown })}</p>
          )}
        </div>
      );
    }

    // Transfiya or any method with no payment data → auto-close
    return (
      <div className="payment-result">
        <StatusBanner />
        {m === "transfiya" && (
          <p className="payment-result-title">{t("transfiya_instructions")}</p>
        )}
        {countdown !== null && (
          <p className="auto-close-note">{t("closing_in", { count: countdown })}</p>
        )}
      </div>
    );
  };

  // ── Render ──────────────────────────────────────────────────────────────
  return (
    <div className="modal-overlay">
      <div className="modal deposit-modal">
        <h3>{t("deposit")} — {t(currency)}</h3>

        {/* Step 1: method selection */}
        {step === "method" && (
          <>
            <p className="modal-subtitle">{t("select_payment_method")}</p>
            <div className="method-grid">
              {methods.map((m) => (
                <button
                  key={m.id}
                  className="method-btn"
                  onClick={() => handleSelectMethod(m)}
                >
                  <span className="method-icon">{m.icon}</span>
                  <span>{t(m.labelKey)}</span>
                </button>
              ))}
            </div>
            <div className="modal-actions">
              <button type="button" onClick={onClose}>{t("cancel")}</button>
            </div>
          </>
        )}

        {/* Step 2: amount + extras */}
        {step === "form" && (
          <form onSubmit={handleSubmit}>
            <p className="modal-subtitle">{t(method.labelKey)}</p>
            <label>{t("amount")}</label>
            <input
              type="number"
              min="0.01"
              step="0.01"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              autoFocus
              required
            />

            {method.id === "pse" && (
              <>
                <label>{t("select_bank")}</label>
                <select
                  value={bankCode}
                  onChange={(e) => setBankCode(e.target.value)}
                  required
                >
                  <option value="">{t("select_bank")}</option>
                  {PSE_BANKS.map((b) => (
                    <option key={b.code} value={b.code}>{b.name}</option>
                  ))}
                </select>
              </>
            )}

            {error && <p className="error-msg">{error}</p>}

            <div className="modal-actions">
              <button type="submit" disabled={loading}>
                {loading ? t("loading") : t("pay")}
              </button>
              <button type="button" onClick={() => setStep("method")}>
                {t("back")}
              </button>
            </div>
          </form>
        )}

        {/* Step 3: payment result */}
        {step === "result" && (
          <>
            {renderResult()}
            <div className="modal-actions">
              <button type="button" className="btn-close-result" onClick={onClose}>
                {countdown !== null
                  ? t("close_now_countdown", { count: countdown })
                  : t("close")}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

