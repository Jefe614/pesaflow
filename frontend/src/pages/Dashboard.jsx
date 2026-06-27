import { useState, useEffect, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { walletAPI, paymentAPI } from "../services/api";

// ─── icons (inline SVG, no extra deps) ─────────────────────────────────────
const Icon = {
  logout: (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/>
    </svg>
  ),
  deposit: (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="12" y1="5" x2="12" y2="19"/><polyline points="19 12 12 19 5 12"/>
    </svg>
  ),
  withdraw: (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="12" y1="19" x2="12" y2="5"/><polyline points="5 12 12 5 19 12"/>
    </svg>
  ),
  transfer: (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="17 1 21 5 17 9"/><path d="M3 11V9a4 4 0 0 1 4-4h14"/><polyline points="7 23 3 19 7 15"/><path d="M21 13v2a4 4 0 0 1-4 4H3"/>
    </svg>
  ),
  refresh: (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/>
    </svg>
  ),
  close: (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>
    </svg>
  ),
  phone: (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07A19.5 19.5 0 0 1 4.69 13a19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 3.55 2h3a2 2 0 0 1 2 1.72c.127.96.361 1.903.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.907.339 1.85.573 2.81.7A2 2 0 0 1 22 16.92z"/>
    </svg>
  ),
  mpesa: (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="2" y="5" width="20" height="14" rx="2"/><line x1="2" y1="10" x2="22" y2="10"/>
    </svg>
  ),
  history: (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>
    </svg>
  ),
  check: (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="20 6 9 17 4 12"/>
    </svg>
  ),
};

// ─── mock recent transactions (replace with real API call) ──────────────────
const MOCK_TXN = [
  { id: 1, type: "deposit",  label: "M-Pesa Deposit",         amount: 5000,  status: "confirmed", time: "Today, 09:14" },
  { id: 2, type: "transfer", label: "Sent to 254712345678",   amount: -1500, status: "confirmed", time: "Today, 08:02" },
  { id: 3, type: "withdraw", label: "M-Pesa Withdrawal",      amount: -2000, status: "confirmed", time: "Yesterday"    },
  { id: 4, type: "deposit",  label: "M-Pesa Deposit",         amount: 3000,  status: "confirmed", time: "Mon, 10:30"   },
];

// ─── small helpers ──────────────────────────────────────────────────────────
const fmt = (n) =>
  Number(n).toLocaleString("en-KE", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

function TxnIcon({ type }) {
  const cfg = {
    deposit:  { bg: "#DCFCE7", color: "#15803D", icon: Icon.deposit  },
    withdraw: { bg: "#FEF3C7", color: "#B45309", icon: Icon.withdraw  },
    transfer: { bg: "#EFF6FF", color: "#1D4ED8", icon: Icon.transfer  },
  }[type] || { bg: "#F3F4F6", color: "#6B7280", icon: Icon.history };
  return (
    <span style={{ width: 38, height: 38, borderRadius: "50%", background: cfg.bg, color: cfg.color, display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
      {cfg.icon}
    </span>
  );
}

// ─── modal shell ────────────────────────────────────────────────────────────
function Modal({ open, onClose, title, children }) {
  useEffect(() => {
    const fn = (e) => e.key === "Escape" && onClose();
    if (open) document.addEventListener("keydown", fn);
    return () => document.removeEventListener("keydown", fn);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div onClick={onClose} style={{ position: "fixed", inset: 0, background: "rgba(10,15,30,.55)", backdropFilter: "blur(4px)", zIndex: 50, display: "flex", alignItems: "center", justifyContent: "center", padding: 20 }}>
      <div onClick={(e) => e.stopPropagation()} style={{ background: "#fff", borderRadius: 20, width: "100%", maxWidth: 420, boxShadow: "0 24px 64px rgba(0,0,0,.18)", overflow: "hidden" }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "20px 24px 0" }}>
          <span style={{ fontSize: 16, fontWeight: 600, color: "#0A0F1E" }}>{title}</span>
          <button onClick={onClose} style={{ background: "#F3F4F6", border: "none", cursor: "pointer", borderRadius: 8, width: 32, height: 32, display: "flex", alignItems: "center", justifyContent: "center", color: "#6B7280" }}>
            {Icon.close}
          </button>
        </div>
        <div style={{ padding: "20px 24px 24px" }}>{children}</div>
      </div>
    </div>
  );
}

// ─── field + input primitives ───────────────────────────────────────────────
function Field({ label, hint, children, error }) {
  return (
    <div style={{ marginBottom: 18 }}>
      <label style={{ display: "block", fontSize: 12, fontWeight: 600, color: "#374151", marginBottom: 6, letterSpacing: ".03em", textTransform: "uppercase" }}>{label}</label>
      {children}
      {hint && <p style={{ fontSize: 12, color: "#9CA3AF", marginTop: 5 }}>{hint}</p>}
      {error && <p style={{ fontSize: 12, color: "#DC2626", marginTop: 5 }}>{error}</p>}
    </div>
  );
}

const inputStyle = { width: "100%", padding: "11px 14px", border: "1.5px solid #E5E7EB", borderRadius: 10, fontSize: 14, color: "#0A0F1E", outline: "none", background: "#F9FAFB", boxSizing: "border-box", fontFamily: "Inter,sans-serif" };
const focusStyle = { borderColor: "#00A86B", background: "#fff", boxShadow: "0 0 0 3px rgba(0,168,107,.12)" };

function StyledInput({ prefix, ...props }) {
  const [focused, setFocused] = useState(false);
  return (
    <div style={{ position: "relative" }}>
      {prefix && <span style={{ position: "absolute", left: 13, top: "50%", transform: "translateY(-50%)", fontSize: 13, fontWeight: 600, color: "#9CA3AF" }}>{prefix}</span>}
      <input {...props} style={{ ...inputStyle, ...(focused ? focusStyle : {}), ...(prefix ? { paddingLeft: 46 } : {}) }} onFocus={() => setFocused(true)} onBlur={(e) => { setFocused(false); props.onBlur?.(e); }} />
    </div>
  );
}

// ─── primary button ─────────────────────────────────────────────────────────
function Btn({ children, loading, color = "#00A86B", textColor = "#fff", ...props }) {
  return (
    <button {...props} style={{ width: "100%", padding: "13px", background: loading ? "#9CA3AF" : color, color: textColor, border: "none", borderRadius: 12, fontSize: 14, fontWeight: 600, cursor: loading ? "not-allowed" : "pointer", display: "flex", alignItems: "center", justifyContent: "center", gap: 8, transition: "opacity .15s", ...props.style }} disabled={loading}>
      {loading ? <span style={{ width: 16, height: 16, border: "2px solid rgba(255,255,255,.4)", borderTopColor: "#fff", borderRadius: "50%", display: "inline-block", animation: "spin 0.7s linear infinite" }} /> : children}
    </button>
  );
}

// ─── deposit modal ───────────────────────────────────────────────────────────
function DepositModal({ open, onClose, onSuccess }) {
  const [amount, setAmount] = useState("");
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState("");
  const [done, setDone] = useState(false);

  const reset = () => { setAmount(""); setErr(""); setDone(false); };
  const close = () => { reset(); onClose(); };

  const submit = async () => {
    const n = Number(amount);
    if (!n || n < 10) return setErr("Minimum deposit is KES 10");
    if (n > 150000)   return setErr("Maximum deposit is KES 150,000");
    setLoading(true); setErr("");
    try {
      await paymentAPI.deposit({ amount: n });
      setDone(true);
      setTimeout(() => { onSuccess(); close(); }, 2000);
    } catch (e) {
      setErr(e.response?.data?.detail || "Deposit failed. Try again.");
    } finally { setLoading(false); }
  };

  return (
    <Modal open={open} onClose={close} title="Deposit via M-Pesa">
      {done ? (
        <div style={{ textAlign: "center", padding: "24px 0" }}>
          <div style={{ width: 56, height: 56, borderRadius: "50%", background: "#DCFCE7", display: "flex", alignItems: "center", justifyContent: "center", margin: "0 auto 14px", color: "#15803D" }}>
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
          </div>
          <p style={{ fontSize: 15, fontWeight: 600, color: "#0A0F1E", marginBottom: 6 }}>STK Push Sent</p>
          <p style={{ fontSize: 13, color: "#6B7280" }}>Check your M-Pesa prompt and enter your PIN to complete.</p>
        </div>
      ) : (
        <>
          <div style={{ background: "#F0FDF4", border: "1px solid #BBF7D0", borderRadius: 10, padding: "10px 14px", marginBottom: 20, display: "flex", gap: 10, alignItems: "flex-start" }}>
            <span style={{ color: "#15803D", marginTop: 1 }}>{Icon.mpesa}</span>
            <p style={{ fontSize: 13, color: "#166534", margin: 0, lineHeight: 1.5 }}>You'll receive an M-Pesa prompt on your registered number. Enter your PIN to complete.</p>
          </div>
          <Field label="Amount" error={err}>
            <StyledInput type="number" placeholder="1,000" prefix="KES" value={amount} onChange={(e) => setAmount(e.target.value)} onKeyDown={(e) => e.key === "Enter" && submit()} />
          </Field>
          <div style={{ display: "flex", gap: 8, marginBottom: 18, flexWrap: "wrap" }}>
            {[500, 1000, 2000, 5000].map((v) => (
              <button key={v} onClick={() => setAmount(String(v))} style={{ padding: "6px 12px", borderRadius: 8, border: "1.5px solid #E5E7EB", background: amount == v ? "#DCFCE7" : "#F9FAFB", color: amount == v ? "#15803D" : "#374151", fontSize: 12, fontWeight: 600, cursor: "pointer" }}>
                {v.toLocaleString()}
              </button>
            ))}
          </div>
          <Btn loading={loading} onClick={submit}>Send STK Push → {amount ? `KES ${Number(amount).toLocaleString()}` : ""}</Btn>
        </>
      )}
    </Modal>
  );
}

// ─── withdraw modal ──────────────────────────────────────────────────────────
function WithdrawModal({ open, onClose, onSuccess, balance }) {
  const [amount, setAmount] = useState("");
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState("");

  const reset = () => { setAmount(""); setErr(""); };
  const close = () => { reset(); onClose(); };

  const submit = async () => {
    const n = Number(amount);
    if (!n || n < 10)        return setErr("Minimum withdrawal is KES 10");
    if (n > Number(balance)) return setErr("Insufficient balance");
    setLoading(true); setErr("");
    try {
      await paymentAPI.withdraw({ amount: n });
      onSuccess(); close();
    } catch (e) {
      setErr(e.response?.data?.detail || "Withdrawal failed. Try again.");
    } finally { setLoading(false); }
  };

  return (
    <Modal open={open} onClose={close} title="Withdraw to M-Pesa">
      <div style={{ background: "#FFFBEB", border: "1px solid #FDE68A", borderRadius: 10, padding: "10px 14px", marginBottom: 20 }}>
        <p style={{ fontSize: 13, color: "#92400E", margin: 0, lineHeight: 1.5 }}>Funds will be sent to your M-Pesa account. This may take up to 30 seconds.</p>
      </div>
      <Field label="Amount" error={err}>
        <StyledInput type="number" placeholder="500" prefix="KES" value={amount} onChange={(e) => setAmount(e.target.value)} onKeyDown={(e) => e.key === "Enter" && submit()} />
      </Field>
      <p style={{ fontSize: 12, color: "#9CA3AF", marginTop: -10, marginBottom: 18 }}>
        Available: <strong style={{ color: "#0A0F1E" }}>KES {balance !== null ? fmt(balance) : "---"}</strong>
      </p>
      <Btn loading={loading} color="#B45309" onClick={submit}>Withdraw to M-Pesa</Btn>
    </Modal>
  );
}

// ─── transfer modal ──────────────────────────────────────────────────────────
function TransferModal({ open, onClose, onSuccess, balance }) {
  const [recipient, setRecipient] = useState("");
  const [amount, setAmount]       = useState("");
  const [loading, setLoading]     = useState(false);
  const [errs, setErrs]           = useState({});

  const reset = () => { setRecipient(""); setAmount(""); setErrs({}); };
  const close = () => { reset(); onClose(); };

  const validate = () => {
    const e = {};
    if (!/^254\d{9}$/.test(recipient)) e.recipient = "Enter a valid number e.g. 254712345678";
    const n = Number(amount);
    if (!n || n < 1)             e.amount = "Minimum transfer is KES 1";
    if (n > Number(balance))     e.amount = "Insufficient balance";
    return e;
  };

  const submit = async () => {
    const e = validate();
    if (Object.keys(e).length) return setErrs(e);
    setLoading(true); setErrs({});
    try {
      await walletAPI.transfer({ recipient, amount: Number(amount) });
      onSuccess(); close();
    } catch (ex) {
      setErrs({ general: ex.response?.data?.detail || "Transfer failed. Try again." });
    } finally { setLoading(false); }
  };

  return (
    <Modal open={open} onClose={close} title="Send Money">
      {errs.general && <div style={{ background: "#FEF2F2", border: "1px solid #FECACA", borderRadius: 10, padding: "10px 14px", marginBottom: 16, fontSize: 13, color: "#DC2626" }}>{errs.general}</div>}
      <Field label="Recipient phone number" error={errs.recipient} hint="Must be a registered PesaFlow user">
        <StyledInput type="tel" placeholder="254712345678" value={recipient} onChange={(e) => setRecipient(e.target.value)} />
      </Field>
      <Field label="Amount" error={errs.amount}>
        <StyledInput type="number" placeholder="100" prefix="KES" value={amount} onChange={(e) => setAmount(e.target.value)} onKeyDown={(e) => e.key === "Enter" && submit()} />
      </Field>
      <p style={{ fontSize: 12, color: "#9CA3AF", marginTop: -10, marginBottom: 18 }}>
        Available: <strong style={{ color: "#0A0F1E" }}>KES {balance !== null ? fmt(balance) : "---"}</strong>
      </p>
      {recipient && amount && Number(amount) > 0 && (
        <div style={{ background: "#F0FDF4", border: "1px solid #BBF7D0", borderRadius: 10, padding: "10px 14px", marginBottom: 16, fontSize: 13, color: "#166534" }}>
          Sending <strong>KES {Number(amount).toLocaleString()}</strong> to <strong>{recipient}</strong>
        </div>
      )}
      <Btn loading={loading} color="#1D4ED8" onClick={submit}>Send Money</Btn>
    </Modal>
  );
}

// ─── main dashboard ──────────────────────────────────────────────────────────
export default function Dashboard() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [balance, setBalance]         = useState(null);
  const [balLoading, setBalLoading]   = useState(true);
  const [spinning, setSpinning]       = useState(false);
  const [globalErr, setGlobalErr]     = useState("");
  const [modal, setModal]             = useState(null); // "deposit"|"withdraw"|"transfer"

  const fetchBalance = useCallback(async (animate = false) => {
    if (animate) setSpinning(true);
    setBalLoading(true);
    try {
      const { data } = await walletAPI.balance();
      setBalance(data.balance);
      setGlobalErr("");
    } catch {
      setGlobalErr("Could not fetch balance. Check your connection.");
    } finally {
      setBalLoading(false);
      if (animate) setTimeout(() => setSpinning(false), 600);
    }
  }, []);

  useEffect(() => {
    if (!user) { navigate("/login"); return; }
    fetchBalance();
  }, [user]);

  const actions = [
    { key: "deposit",  label: "Deposit",  icon: Icon.deposit,  accent: "#00A86B", bg: "#F0FDF4", border: "#BBF7D0", text: "#166534", sub: "via M-Pesa STK Push" },
    { key: "withdraw", label: "Withdraw", icon: Icon.withdraw, accent: "#B45309", bg: "#FFFBEB", border: "#FDE68A", text: "#92400E", sub: "to M-Pesa account"    },
    { key: "transfer", label: "Send",     icon: Icon.transfer, accent: "#1D4ED8", bg: "#EFF6FF", border: "#BFDBFE", text: "#1E40AF", sub: "to PesaFlow user"     },
  ];

  return (
    <>
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
        *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: 'Inter', sans-serif; background: #F8F9FB; color: #0A0F1E; }
        @keyframes spin   { to { transform: rotate(360deg); } }
        @keyframes shimmer { 0%,100% { opacity:.06 } 50% { opacity:.14 } }
        @keyframes fadeUp { from { opacity:0; transform:translateY(8px) } to { opacity:1; transform:none } }
        .action-card:hover { transform: translateY(-2px); box-shadow: 0 8px 24px rgba(0,0,0,.08) !important; }
        .action-card { transition: transform .2s, box-shadow .2s; }
        .txn-row:hover { background: #F9FAFB; }
        .txn-row { transition: background .15s; }
        .nav-btn:hover { background: rgba(255,255,255,.1) !important; }
      `}</style>

      {/* ── nav ── */}
      <header style={{ background: "#0A0F1E", padding: "0 24px", height: 58, display: "flex", alignItems: "center", justifyContent: "space-between", position: "sticky", top: 0, zIndex: 40 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <div style={{ width: 32, height: 32, background: "#00A86B", borderRadius: 9, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 16 }}>💳</div>
          <span style={{ fontWeight: 700, fontSize: 17, color: "#fff", letterSpacing: "-.02em" }}>PesaFlow</span>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <span style={{ fontSize: 13, color: "rgba(255,255,255,.55)", display: "flex", alignItems: "center", gap: 5 }}>
            {Icon.phone} {user?.phone_number}
          </span>
          <button className="nav-btn" onClick={() => { logout(); navigate("/login"); }} style={{ background: "rgba(255,255,255,.07)", border: "1px solid rgba(255,255,255,.12)", color: "rgba(255,255,255,.8)", borderRadius: 9, padding: "7px 13px", fontSize: 13, fontWeight: 500, cursor: "pointer", display: "flex", alignItems: "center", gap: 6 }}>
            {Icon.logout} Sign out
          </button>
        </div>
      </header>

      <main style={{ maxWidth: 560, margin: "0 auto", padding: "28px 20px 60px" }}>

        {globalErr && (
          <div style={{ background: "#FEF2F2", border: "1px solid #FECACA", borderRadius: 12, padding: "12px 16px", marginBottom: 20, fontSize: 13, color: "#DC2626", display: "flex", justifyContent: "space-between", alignItems: "center", animation: "fadeUp .2s ease" }}>
            {globalErr}
            <button onClick={() => setGlobalErr("")} style={{ background: "none", border: "none", cursor: "pointer", color: "#DC2626" }}>{Icon.close}</button>
          </div>
        )}

        {/* ── balance card ── */}
        <div style={{ position: "relative", background: "#0A0F1E", borderRadius: 24, padding: "32px 28px", marginBottom: 20, overflow: "hidden", animation: "fadeUp .3s ease" }}>
          {/* shimmer blobs */}
          <div style={{ position: "absolute", top: -40, right: -40, width: 200, height: 200, borderRadius: "50%", background: "radial-gradient(circle, #00A86B 0%, transparent 70%)", animation: "shimmer 4s ease-in-out infinite", pointerEvents: "none" }} />
          <div style={{ position: "absolute", bottom: -60, left: -20, width: 160, height: 160, borderRadius: "50%", background: "radial-gradient(circle, #1D4ED8 0%, transparent 70%)", opacity: .08, pointerEvents: "none" }} />

          <p style={{ fontSize: 12, fontWeight: 600, letterSpacing: ".08em", textTransform: "uppercase", color: "rgba(255,255,255,.45)", marginBottom: 10 }}>Available Balance</p>

          <div style={{ display: "flex", alignItems: "flex-end", gap: 12, marginBottom: 28 }}>
            <span style={{ fontSize: 13, fontWeight: 500, color: "rgba(255,255,255,.5)", marginBottom: 4 }}>KES</span>
            <span style={{ fontSize: 44, fontWeight: 300, color: "#fff", letterSpacing: "-.03em", fontVariantNumeric: "tabular-nums", lineHeight: 1 }}>
              {balLoading ? <span style={{ opacity: .4 }}>─ ─ ─</span> : fmt(balance ?? 0)}
            </span>
          </div>

          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <span style={{ fontSize: 12, color: "rgba(255,255,255,.3)" }}>Last updated just now</span>
            <button onClick={() => fetchBalance(true)} title="Refresh" style={{ background: "rgba(255,255,255,.08)", border: "1px solid rgba(255,255,255,.12)", borderRadius: 9, width: 34, height: 34, display: "flex", alignItems: "center", justifyContent: "center", cursor: "pointer", color: "rgba(255,255,255,.6)" }}>
              <span style={{ display: "inline-block", animation: spinning ? "spin .6s linear infinite" : "none" }}>{Icon.refresh}</span>
            </button>
          </div>
        </div>

        {/* ── action cards ── */}
        <div style={{ display: "grid", gridTemplateColumns: "repeat(3,1fr)", gap: 12, marginBottom: 28, animation: "fadeUp .35s ease" }}>
          {actions.map(({ key, label, icon, bg, border, text, sub }) => (
            <button key={key} className="action-card" onClick={() => setModal(key)} style={{ background: bg, border: `1.5px solid ${border}`, borderRadius: 16, padding: "18px 14px", cursor: "pointer", textAlign: "center", display: "flex", flexDirection: "column", alignItems: "center", gap: 8 }}>
              <span style={{ color: text, opacity: .9 }}>{icon}</span>
              <span style={{ fontSize: 14, fontWeight: 700, color: text }}>{label}</span>
              <span style={{ fontSize: 11, color: text, opacity: .65, lineHeight: 1.4 }}>{sub}</span>
            </button>
          ))}
        </div>

        {/* ── recent transactions ── */}
        <div style={{ background: "#fff", borderRadius: 20, border: "1px solid #F3F4F6", overflow: "hidden", animation: "fadeUp .4s ease" }}>
          <div style={{ padding: "18px 20px 14px", display: "flex", alignItems: "center", justifyContent: "space-between", borderBottom: "1px solid #F3F4F6" }}>
            <span style={{ fontSize: 14, fontWeight: 600, color: "#0A0F1E" }}>Recent Transactions</span>
            <span style={{ fontSize: 12, color: "#00A86B", fontWeight: 500, cursor: "pointer" }}>View all</span>
          </div>

          {MOCK_TXN.length === 0 ? (
            <div style={{ padding: "40px 20px", textAlign: "center" }}>
              <p style={{ fontSize: 14, color: "#9CA3AF" }}>No transactions yet. Make your first deposit.</p>
            </div>
          ) : MOCK_TXN.map((txn) => (
            <div key={txn.id} className="txn-row" style={{ padding: "14px 20px", display: "flex", alignItems: "center", gap: 14, borderBottom: "1px solid #F9FAFB" }}>
              <TxnIcon type={txn.type} />
              <div style={{ flex: 1, minWidth: 0 }}>
                <p style={{ fontSize: 13, fontWeight: 500, color: "#0A0F1E", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{txn.label}</p>
                <p style={{ fontSize: 12, color: "#9CA3AF", marginTop: 2 }}>{txn.time}</p>
              </div>
              <div style={{ textAlign: "right" }}>
                <p style={{ fontSize: 14, fontWeight: 600, color: txn.amount > 0 ? "#15803D" : "#0A0F1E", fontVariantNumeric: "tabular-nums" }}>
                  {txn.amount > 0 ? "+" : ""}KES {Math.abs(txn.amount).toLocaleString()}
                </p>
                <span style={{ fontSize: 11, color: "#9CA3AF", display: "flex", alignItems: "center", justifyContent: "flex-end", gap: 3, marginTop: 2 }}>
                  <span style={{ color: "#15803D" }}>{Icon.check}</span> {txn.status}
                </span>
              </div>
            </div>
          ))}
        </div>
      </main>

      {/* ── modals ── */}
      <DepositModal  open={modal === "deposit"}  onClose={() => setModal(null)} onSuccess={() => fetchBalance(true)} />
      <WithdrawModal open={modal === "withdraw"} onClose={() => setModal(null)} onSuccess={() => fetchBalance(true)} balance={balance} />
      <TransferModal open={modal === "transfer"} onClose={() => setModal(null)} onSuccess={() => fetchBalance(true)} balance={balance} />
    </>
  );
}