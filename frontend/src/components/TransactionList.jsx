import { useTranslation } from "react-i18next";

const STATUS_CLASS = {
  paid:        "status-paid",
  success:     "status-paid",
  authorized:  "status-paid",
  pending:     "status-pending",
  open:        "status-open",
  cancelled:   "status-cancelled",
  canceled:    "status-cancelled",
  failed:      "status-failed",
  expired:     "status-expired",
  denied:      "status-denied",
  chargeback:  "status-chargeback",
  contracargo: "status-chargeback",  // backward compat for existing DB records
  refunding:   "status-refunding",
  refunded:    "status-refunded",
};

export default function TransactionList({ transactions }) {
  const { t } = useTranslation();

  if (!transactions.length) {
    return <p className="center muted">—</p>;
  }

  const methodLabel = (method) => {
    if (!method) return "—";
    const key = `method_${method}`;
    const translated = t(key, { defaultValue: "" });
    return translated || method.replace(/_/g, " ").toUpperCase();
  };

  return (
    <table className="tx-table">
      <thead>
        <tr>
          <th>{t("date")}</th>
          <th>{t("direction")}</th>
          <th>{t("currency")}</th>
          <th>{t("amount")}</th>
          <th>{t("payment_method")}</th>
          <th>{t("status")}</th>
        </tr>
      </thead>
      <tbody>
        {transactions.map((tx) => (
          <tr key={tx.id}>
            <td>{new Date(tx.created_at).toLocaleString()}</td>
            <td>{t(`direction_${tx.direction}`)}</td>
            <td>{tx.currency}</td>
            <td>
              {Number(tx.amount).toLocaleString(undefined, {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2,
              })}
            </td>
            <td>{methodLabel(tx.payment_method)}</td>
            <td>
              <span className={`status-badge ${STATUS_CLASS[tx.status] || "status-unknown"}`}>
                {t(`status_${tx.status}`, { defaultValue: tx.status })}
              </span>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
