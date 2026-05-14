import { useState, useEffect, useCallback, useRef } from "react";
import { useTranslation } from "react-i18next";
import { useSearchParams } from "react-router-dom";
import { getBalances, getTransactions, syncPending } from "../services/api";
import { useAuth } from "../context/AuthContext";
import DepositModal from "../components/DepositModal";
import WithdrawModal from "../components/WithdrawModal";
import TransactionList from "../components/TransactionList";

const COUNTRY_CURRENCY = { BRA: "BRL", ARG: "ARS", COL: "COP" };

const STATUS_MSG_MAP = {
  success: "transaction_paid",
  cancelled: "transaction_cancelled",
  failed: "transaction_failed",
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
  const pollTimerRef = useRef(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [balRes, txRes] = await Promise.all([
        getBalances(),
        getTransactions(),
      ]);
      setBalances(balRes.data.balances);
      setTransactions(txRes.data.transactions);
    } finally {
      setLoading(false);
    }
  }, []);

  // Silent reload (no spinner) used by the auto-poll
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

  // Sync pending txs with SFP then refresh local data (silent, no spinner)
  const syncAndLoad = useCallback(async () => {
    try { await syncPending(); } catch (_) { /* ignore */ }
    await silentLoad();
  }, [silentLoad]);

  // Auto-poll every 5 s BUT ONLY while there are pending transactions
  useEffect(() => {
    const hasPending = transactions.some((t) => t.status === "pending");
    if (!hasPending) return;                        // stop polling when no pending
    pollTimerRef.current = setInterval(syncAndLoad, 5000);
    return () => clearInterval(pollTimerRef.current);
  }, [transactions, syncAndLoad]);

  const handleRefresh = async () => {
    setRefreshing(true);
    await syncAndLoad();
    setRefreshing(false);
  };

  useEffect(() => {
    // Initial load: fetch data, then sync pending txs with SFP in the background
    load().then(() => syncAndLoad());
    // Show redirect status feedback from checkout
    const status = searchParams.get("status");
    if (status && STATUS_MSG_MAP[status]) {
      setStatusMsg(t(STATUS_MSG_MAP[status]));
      setSearchParams({}, { replace: true });
    }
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
          onSuccess={load}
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
