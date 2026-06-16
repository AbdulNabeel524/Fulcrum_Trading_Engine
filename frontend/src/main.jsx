import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  ArrowDownLeft,
  ArrowUpRight,
  BarChart3,
  BellRing,
  BookOpen,
  CheckCircle2,
  Clock3,
  Layers3,
  LineChart,
  Menu,
  RefreshCcw,
  Send,
  ShieldCheck,
  Smartphone,
  WalletCards,
  X,
} from "lucide-react";
import { api } from "./lib/api";
import "./styles.css";

const currency = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const number = new Intl.NumberFormat("en-US");

function App() {
  const [accounts, setAccounts] = useState([]);
  const [instruments, setInstruments] = useState([]);
  const [orders, setOrders] = useState([]);
  const [trades, setTrades] = useState([]);
  const [events, setEvents] = useState([]);
  const [portfolio, setPortfolio] = useState(null);
  const [depth, setDepth] = useState(null);
  const [selectedAccount, setSelectedAccount] = useState(1);
  const [selectedSymbol, setSelectedSymbol] = useState("ASTR");
  const [activeView, setActiveView] = useState("trade");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const selectedInstrument = useMemo(
    () => instruments.find((instrument) => instrument.symbol === selectedSymbol),
    [instruments, selectedSymbol],
  );

  async function loadData() {
    setError("");
    try {
      const [nextAccounts, nextInstruments, nextOrders, nextTrades, nextEvents] = await Promise.all([
        api.accounts(),
        api.instruments(),
        api.orders(),
        api.trades(),
        api.events(),
      ]);
      setAccounts(nextAccounts);
      setInstruments(nextInstruments);
      setOrders(nextOrders);
      setTrades(nextTrades);
      setEvents(nextEvents);
      const accountId = selectedAccount || nextAccounts[0]?.id || 1;
      const symbol = selectedSymbol || nextInstruments[0]?.symbol || "ASTR";
      setSelectedAccount(accountId);
      setSelectedSymbol(symbol);
      const [nextPortfolio, nextDepth] = await Promise.all([api.portfolio(accountId), api.depth(symbol)]);
      setPortfolio(nextPortfolio);
      setDepth(nextDepth);
    } catch (err) {
      setError(err.message || "Unable to reach trading API");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
    const timer = window.setInterval(loadData, 12000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!selectedAccount || !selectedSymbol) return;
    Promise.all([api.portfolio(selectedAccount), api.depth(selectedSymbol)])
      .then(([nextPortfolio, nextDepth]) => {
        setPortfolio(nextPortfolio);
        setDepth(nextDepth);
      })
      .catch((err) => setError(err.message));
  }, [selectedAccount, selectedSymbol]);

  async function handleOrder(payload) {
    await api.submitOrder(payload);
    await loadData();
  }

  const totalMarketValue = portfolio?.positions.reduce((sum, position) => sum + Number(position.market_value), 0) || 0;
  const totalPnl = portfolio?.positions.reduce((sum, position) => sum + Number(position.unrealized_pnl), 0) || 0;

  return (
    <main className="app-shell">
      <aside className="rail" aria-label="Primary">
        <div className="brand-mark">
          <LineChart size={28} />
        </div>
        <button className={activeView === "trade" ? "active" : ""} onClick={() => setActiveView("trade")} title="Trade">
          <Send size={20} />
        </button>
        <button className={activeView === "book" ? "active" : ""} onClick={() => setActiveView("book")} title="Book">
          <BookOpen size={20} />
        </button>
        <button className={activeView === "portfolio" ? "active" : ""} onClick={() => setActiveView("portfolio")} title="Portfolio">
          <WalletCards size={20} />
        </button>
        <button className={activeView === "events" ? "active" : ""} onClick={() => setActiveView("events")} title="Events">
          <Activity size={20} />
        </button>
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div>
            <p className="eyebrow">Enterprise order engine</p>
            <h1>Astra Trading Console</h1>
          </div>
          <div className="topbar-actions">
            <select value={selectedAccount} onChange={(event) => setSelectedAccount(Number(event.target.value))}>
              {accounts.map((account) => (
                <option key={account.id} value={account.id}>
                  {account.name}
                </option>
              ))}
            </select>
            <select value={selectedSymbol} onChange={(event) => setSelectedSymbol(event.target.value)}>
              {instruments.map((instrument) => (
                <option key={instrument.symbol} value={instrument.symbol}>
                  {instrument.symbol}
                </option>
              ))}
            </select>
            <button className="icon-button" onClick={loadData} title="Refresh">
              <RefreshCcw size={18} />
            </button>
          </div>
        </header>

        {error && (
          <div className="banner" role="alert">
            <BellRing size={18} />
            <span>{error}</span>
          </div>
        )}

        <section className="market-strip">
          <Metric icon={<WalletCards />} label="Cash" value={currency.format(Number(portfolio?.account.cash_balance || 0))} />
          <Metric icon={<Layers3 />} label="Exposure" value={currency.format(totalMarketValue)} />
          <Metric icon={<BarChart3 />} label="Unrealized P/L" value={currency.format(totalPnl)} intent={totalPnl >= 0 ? "good" : "bad"} />
          <Metric icon={<ShieldCheck />} label="Open Orders" value={number.format(orders.filter((order) => ["OPEN", "PARTIALLY_FILLED"].includes(order.status)).length)} />
        </section>

        <section className="stage">
          <div className="primary-panel">
            {(activeView === "trade" || activeView === "book") && (
              <TradingDesk
                instruments={instruments}
                selectedInstrument={selectedInstrument}
                selectedAccount={selectedAccount}
                selectedSymbol={selectedSymbol}
                onSymbolChange={setSelectedSymbol}
                onOrder={handleOrder}
                loading={loading}
              />
            )}
            {activeView === "portfolio" && <Portfolio portfolio={portfolio} />}
            {activeView === "events" && <EventStream events={events} />}
          </div>

          <aside className="side-stack">
            <DepthPanel depth={depth} />
            <OrdersPanel orders={orders} onCancel={async (id) => { await api.cancelOrder(id); await loadData(); }} />
            <TradesPanel trades={trades} />
          </aside>
        </section>
      </section>

      <nav className="mobile-nav" aria-label="Mobile primary">
        {[
          ["trade", Send],
          ["book", BookOpen],
          ["portfolio", WalletCards],
          ["events", Activity],
        ].map(([view, Icon]) => (
          <button key={view} className={activeView === view ? "active" : ""} onClick={() => setActiveView(view)}>
            <Icon size={20} />
            <span>{view}</span>
          </button>
        ))}
      </nav>
    </main>
  );
}

function Metric({ icon, label, value, intent }) {
  return (
    <article className={`metric ${intent || ""}`}>
      <div className="metric-icon">{icon}</div>
      <div>
        <span>{label}</span>
        <strong>{value}</strong>
      </div>
    </article>
  );
}

function TradingDesk({ instruments, selectedInstrument, selectedAccount, selectedSymbol, onSymbolChange, onOrder, loading }) {
  const [side, setSide] = useState("BUY");
  const [orderType, setOrderType] = useState("LIMIT");
  const [quantity, setQuantity] = useState(100);
  const [price, setPrice] = useState("");
  const [timeInForce, setTimeInForce] = useState("DAY");
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    if (selectedInstrument?.last_price) {
      setPrice(selectedInstrument.last_price);
    }
  }, [selectedInstrument?.symbol]);

  async function submit(event) {
    event.preventDefault();
    setSubmitting(true);
    setNotice("");
    try {
      await onOrder({
        account_id: selectedAccount,
        symbol: selectedSymbol,
        side,
        order_type: orderType,
        time_in_force: timeInForce,
        quantity: Number(quantity),
        price: orderType === "LIMIT" ? String(price) : null,
      });
      setNotice("Order routed through risk checks and matching.");
    } catch (err) {
      setNotice(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="trade-layout">
      <div className="instrument-hero">
        <div>
          <p className="eyebrow">Active instrument</p>
          <h2>{selectedInstrument?.symbol || "Loading"}</h2>
          <span>{selectedInstrument?.name || "Instrument universe"}</span>
        </div>
        <strong>{selectedInstrument ? currency.format(Number(selectedInstrument.last_price)) : "--"}</strong>
      </div>

      <form className="order-ticket" onSubmit={submit}>
        <div className="segmented">
          <button type="button" className={side === "BUY" ? "buy active" : "buy"} onClick={() => setSide("BUY")}>
            <ArrowDownLeft size={18} /> Buy
          </button>
          <button type="button" className={side === "SELL" ? "sell active" : "sell"} onClick={() => setSide("SELL")}>
            <ArrowUpRight size={18} /> Sell
          </button>
        </div>

        <label>
          Symbol
          <select value={selectedSymbol} onChange={(event) => onSymbolChange(event.target.value)}>
            {instruments.map((instrument) => (
              <option key={instrument.symbol} value={instrument.symbol}>
                {instrument.symbol} - {instrument.name}
              </option>
            ))}
          </select>
        </label>

        <div className="field-grid">
          <label>
            Type
            <select value={orderType} onChange={(event) => setOrderType(event.target.value)}>
              <option value="LIMIT">Limit</option>
              <option value="MARKET">Market</option>
            </select>
          </label>
          <label>
            TIF
            <select value={timeInForce} onChange={(event) => setTimeInForce(event.target.value)}>
              <option value="DAY">Day</option>
              <option value="GTC">GTC</option>
              <option value="IOC">IOC</option>
            </select>
          </label>
        </div>

        <div className="field-grid">
          <label>
            Quantity
            <input min="1" type="number" value={quantity} onChange={(event) => setQuantity(event.target.value)} />
          </label>
          <label>
            Limit Price
            <input
              min="0"
              step="0.01"
              type="number"
              value={price}
              disabled={orderType === "MARKET"}
              onChange={(event) => setPrice(event.target.value)}
            />
          </label>
        </div>

        <button className={`route-button ${side.toLowerCase()}`} disabled={submitting || loading}>
          {submitting ? <Clock3 size={18} /> : <Send size={18} />}
          Route {side} Order
        </button>
        {notice && <p className="ticket-notice">{notice}</p>}
      </form>
    </section>
  );
}

function DepthPanel({ depth }) {
  return (
    <section className="panel">
      <PanelTitle icon={<BookOpen size={18} />} title="Market Depth" />
      <div className="depth-grid">
        <DepthSide title="Bids" levels={depth?.bids || []} intent="bid" />
        <DepthSide title="Asks" levels={depth?.asks || []} intent="ask" />
      </div>
    </section>
  );
}

function DepthSide({ title, levels, intent }) {
  const max = Math.max(...levels.map((level) => level.quantity), 1);
  return (
    <div className="depth-side">
      <h3>{title}</h3>
      {levels.length === 0 && <p className="empty">No resting liquidity</p>}
      {levels.map((level, index) => (
        <div className="depth-row" key={`${level.price}-${index}`}>
          <span>{level.price ? currency.format(Number(level.price)) : "MKT"}</span>
          <strong>{number.format(level.quantity)}</strong>
          <i className={intent} style={{ width: `${Math.max(10, (level.quantity / max) * 100)}%` }} />
        </div>
      ))}
    </div>
  );
}

function OrdersPanel({ orders, onCancel }) {
  return (
    <section className="panel compact">
      <PanelTitle icon={<Menu size={18} />} title="Orders" />
      <div className="table-list">
        {orders.slice(0, 8).map((order) => (
          <article key={order.id} className="list-row">
            <div>
              <strong>{order.symbol}</strong>
              <span>{order.side} {order.quantity} @ {order.price ? currency.format(Number(order.price)) : "MKT"}</span>
            </div>
            <div className="row-actions">
              <Status value={order.status} />
              {["OPEN", "PARTIALLY_FILLED"].includes(order.status) && (
                <button title="Cancel" onClick={() => onCancel(order.id)}>
                  <X size={14} />
                </button>
              )}
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

function TradesPanel({ trades }) {
  return (
    <section className="panel compact">
      <PanelTitle icon={<CheckCircle2 size={18} />} title="Executions" />
      <div className="table-list">
        {trades.slice(0, 6).map((trade) => (
          <article key={trade.id} className="list-row">
            <div>
              <strong>{trade.symbol}</strong>
              <span>{number.format(trade.quantity)} shares</span>
            </div>
            <div className="right">
              <strong>{currency.format(Number(trade.price))}</strong>
              <span>{trade.settlement_status}</span>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

function Portfolio({ portfolio }) {
  return (
    <section className="panel wide">
      <PanelTitle icon={<WalletCards size={18} />} title="Portfolio" />
      <div className="position-grid">
        {(portfolio?.positions || []).map((position) => (
          <article className="position-card" key={position.symbol}>
            <div>
              <strong>{position.symbol}</strong>
              <span>{position.name}</span>
            </div>
            <dl>
              <dt>Qty</dt>
              <dd>{number.format(position.quantity)}</dd>
              <dt>Avg</dt>
              <dd>{currency.format(Number(position.average_price))}</dd>
              <dt>Value</dt>
              <dd>{currency.format(Number(position.market_value))}</dd>
              <dt>P/L</dt>
              <dd className={Number(position.unrealized_pnl) >= 0 ? "positive" : "negative"}>
                {currency.format(Number(position.unrealized_pnl))}
              </dd>
            </dl>
          </article>
        ))}
      </div>
    </section>
  );
}

function EventStream({ events }) {
  return (
    <section className="panel wide">
      <PanelTitle icon={<Activity size={18} />} title="Event Stream" />
      <div className="event-stream">
        {events.map((event) => (
          <article key={event.id}>
            <span>{event.topic}</span>
            <strong>{event.event_type}</strong>
            <Status value={event.status} />
          </article>
        ))}
      </div>
      <div className="mobile-callout">
        <Smartphone size={20} />
        <span>Responsive controls are optimized for tablet and mobile operations teams.</span>
      </div>
    </section>
  );
}

function PanelTitle({ icon, title }) {
  return (
    <div className="panel-title">
      {icon}
      <h2>{title}</h2>
    </div>
  );
}

function Status({ value }) {
  return <span className={`status ${String(value).toLowerCase()}`}>{value}</span>;
}

createRoot(document.getElementById("root")).render(<App />);

