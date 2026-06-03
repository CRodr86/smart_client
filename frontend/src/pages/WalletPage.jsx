import { useState, useEffect, useCallback } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";
import { getBalances, getTransactions, syncTransactions } from "../services/api";
import { useAuth } from "../context/AuthContext";
import DepositModal from "../components/DepositModal";
import WithdrawModal from "../components/WithdrawModal";
import TransactionList from "../components/TransactionList";

const COUNTRY_CURRENCY = { BRA: "BRL", ARG: "ARS", COL: "COP" };

// Maps local transaction status → i18n key for the redirect-back banner
const TX_STATUS_MSG = {
  pending:     "transaction_submitted",
  paid:        "transaction_paid",
  success:     "transaction_paid",
  authorized:  "transaction_paid",
  cancelled:   "transaction_cancelled",
  canceled:    "transaction_cancelled",
  failed:      "transaction_failed",
  expired:     "transaction_failed",
  denied:      "transaction_failed",
  chargeback: "transaction_cancelled",
};

export default function WalletPage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();

  // Derive the user's allowed currency from their registered country
  const userCurrency = COUNTRY_CURRENCY[user?.country] || "BRL";

  const [balances, setBalances] = useState([]);
  const [transactions, setTransactions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [depositOpen, setDepositOpen] = useState(false);
  const [withdrawOpen, setWithdrawOpen] = useState(false);
  const [selectedCurrency, setSelectedCurrency] = useState(userCurrency);
  const [statusMsg, setStatusMsg] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [balRes, txRes] = await Promise.all([
        getBalances(),
        getTransactions(),
      ]);
      setBalances(balRes.data.balances);
      setTransactions(txRes.data.transactions);
      return txRes.data.transactions;
    } finally {
      setLoading(false);
    }
  }, []);

  // Silent reload (no spinner) used by the refresh button
  const silentLoad = useCallback(async () => {
    try {
      const [balRes, txRes] = await Promise.all([
        getBalances(),
        getTransactions(),
      ]);
      setBalances(balRes.data.balances);
      setTransactions(txRes.data.transactions);
    } catch (_) { /* ignore */ }
  }, []);

  const handleRefresh = async () => {
    setRefreshing(true);
    try {
      const res = await syncTransactions();
      setBalances(res.data.balances);
      setTransactions(res.data.transactions);
    } catch (_) { /* ignore */ }
    setRefreshing(false);
  };

  // Open an SSE connection so the webhook can push updates in real-time.
  // When the backend commits a status change it calls sse_publish(); the
  // event arrives here and we reload balances + transactions immediately.
  useEffect(() => {
    const token = localStorage.getItem("sfp_token");
    if (!token) return;

    const base = import.meta.env.VITE_API_URL || "http://localhost:5000";
    const es = new EventSource(`${base}/api/wallet/events?token=${encodeURIComponent(token)}`);

    es.onmessage = async (e) => {
      if (e.data === "connected") return;
      try {
        const [balRes, txRes] = await Promise.all([getBalances(), getTransactions()]);
        setBalances(balRes.data.balances);
        setTransactions(txRes.data.transactions);
      } catch (_) { /* ignore */ }
    };

    es.onerror = () => es.close();

    return () => es.close();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const txId = searchParams.get("tx");
    setSearchParams({}, { replace: true });

    load().then((txs) => {
      if (!txId || !txs) return;
      const tx = txs.find((t) => t.id === txId);
      const msgKey = tx && TX_STATUS_MSG[tx.status];
      if (msgKey) {
        setStatusMsg(t(msgKey));
        setTimeout(() => setStatusMsg(""), 3000);
      }
    });
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []); // run once on mount

  const openDeposit = (currency) => {
    setSelectedCurrency(currency);
    setDepositOpen(true);
  };

  const openWithdraw = (currency) => {
    setSelectedCurrency(currency);
    setWithdrawOpen(true);
  };

  if (loading) return <p className="center">{t("loading")}</p>;

  return (
    <div className="wallet-page">
      {statusMsg && (
        <div className="status-banner" onClick={() => setStatusMsg("")}>
          {statusMsg}
        </div>
      )}

      <h2>{t("wallet")}</h2>

      <div className="balance-grid">
        {balances.map((w) => (
          <div key={w.currency} className="balance-card">
            <h3>{t(w.currency)}</h3>
            <p className="balance-amount">
              {Number(w.balance).toLocaleString(undefined, {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2,
              })}
            </p>
            <div className="card-actions">
              <button onClick={() => openDeposit(w.currency)}>
                {t("deposit")}
              </button>
              <button
                onClick={() => openWithdraw(w.currency)}
                disabled={Number(w.balance) === 0}
              >
                {t("withdraw")}
              </button>
            </div>
          </div>
        ))}
      </div>

      {depositOpen && (
        <DepositModal
          currency={selectedCurrency}
          onClose={() => setDepositOpen(false)}
          onSuccess={silentLoad}
          transactions={transactions}
        />
      )}

      {withdrawOpen && (
        <WithdrawModal
          currency={selectedCurrency}
          maxAmount={
            balances.find((b) => b.currency === selectedCurrency)?.balance || 0
          }
          onClose={() => setWithdrawOpen(false)}
          onSuccess={load}
        />
      )}

      <h3>{t("transactions")}</h3>
      <button
        onClick={handleRefresh}
        disabled={refreshing}
        className="btn-refresh"
      >
        {refreshing ? t("loading") : "↻ " + t("refresh")}
      </button>
      <TransactionList transactions={transactions} />
    </div>
  );
}
