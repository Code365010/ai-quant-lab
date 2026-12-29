import json
from pathlib import Path
import streamlit as st
import pandas as pd
st.set_page_config(page_title="AI Quant Lab",page_icon="📈",layout="wide")
st.title("AI Quant Lab")
st.caption("Mobile research dashboard · Simulated research only · No brokerage execution")
p=Path(__file__).resolve().parents[1]/"reports/latest.json"
if not p.exists():
 st.info("No report yet. Open GitHub → Actions → Daily paper research → Run workflow.");st.stop()
d=json.loads(p.read_text())
st.caption("Generated (UTC): "+d.get("generated_at","unknown"))
st.warning("Prototype backtests are hypothetical and do not establish a profitable strategy.")
cols=st.columns(2)
for col,(name,s) in zip(cols,d.get("strategies",{}).items()):
 with col:
  st.subheader(name.replace("_"," ").title())
  st.metric("Total return",f'{s["total_return"]:.1%}')
  st.metric("Annualized return",f'{s["annualized_return"]:.1%}')
  st.metric("Max drawdown",f'{s["max_drawdown"]:.1%}')
  st.metric("Sharpe (daily)",f'{s["sharpe"]:.2f}')
  st.metric("SPY total return",f'{s.get("benchmark_total_return", 0):.1%}')
  st.metric("Excess return vs SPY",f'{s.get("excess_return", 0):+.1%}')
  st.caption(f'Backtest observations: {s.get("observations", 0)} daily returns')
  curve = s.get("equity_curve", [])
  benchmark_curve = s.get("benchmark_curve", [])
  if curve and benchmark_curve:
   strategy_line = pd.DataFrame(curve).set_index("date")[["equity"]].rename(columns={"equity":"Strategy"})
   benchmark_line = pd.DataFrame(benchmark_curve).set_index("date")[["equity"]].rename(columns={"equity":"SPY"})
   st.line_chart(strategy_line.join(benchmark_line, how="inner"))
st.subheader("Latest signals")
for k,v in d.get("latest_signals",{}).items():st.write(f"**{k.replace('_',' ').title()}**: {', '.join(v) if v else 'None'}")
with st.expander("Universe and run details"):
 st.write("Benchmark:",d.get("benchmark"));st.write("Tickers:",", ".join(d.get("tickers_downloaded",[])))

st.divider()
st.header("Walk-forward validation · out-of-sample")
wf = d.get("walk_forward", {})
if wf.get("status") != "complete":
 st.info(wf.get("message", "Walk-forward validation will appear after a successful research run."))
else:
 st.caption(f'{wf.get("method", "Rolling validation")} · {wf.get("initial_training_observations", 0)} initial training observations · {wf.get("test_window_observations", 0)} observations per test block')
 for name, result in wf.get("strategies", {}).items():
  st.subheader(name.replace("_", " ").title())
  oos = result.get("out_of_sample", {})
  wcols = st.columns(5)
  wcols[0].metric("OOS total return", f'{oos.get("total_return", 0):.1%}')
  wcols[1].metric("OOS annualized", f'{oos.get("annualized_return", 0):.1%}')
  wcols[2].metric("OOS Sharpe", f'{oos.get("sharpe", 0):.2f}')
  wcols[3].metric("OOS max drawdown", f'{oos.get("max_drawdown", 0):.1%}')
  wcols[4].metric("OOS excess vs SPY", f'{oos.get("excess_vs_spy", 0):+.1%}')
  st.caption(f'{result.get("fold_count", 0)} sequential test folds · {result.get("candidate_count", 0)} parameter sets evaluated per fold · {oos.get("observations", 0)} OOS daily returns')
  if result.get("folds"):
   st.dataframe(pd.DataFrame(result["folds"]), use_container_width=True, hide_index=True)
st.caption("Parameters are selected using each fold's past training data only. Test blocks are sequential and excluded from that fold's parameter selection. This is still a limited historical validation, not proof of future performance.")

st.divider()
st.header("Paper portfolio · $10,000 virtual account")
paper = d.get("paper_portfolio")
if not paper:
 st.info("Paper portfolio data will appear after the next successful research run.")
else:
 st.caption("Historical replay simulation · Not brokerage fills · No live orders")
 pcols = st.columns(4)
 pcols[0].metric("Portfolio equity", f'${paper.get("equity", 10000):,.2f}')
 pcols[1].metric("Cash", f'${paper.get("cash", 10000):,.2f}')
 pcols[2].metric("Total return", f'{paper.get("total_return", 0):.2%}')
 pcols[3].metric("Open positions", paper.get("open_positions", 0))
 risk = paper.get("risk_metrics", {})
 rcols = st.columns(4)
 rcols[0].metric("Current drawdown", f'{risk.get("current_drawdown", 0):.2%}')
 rcols[1].metric("Max drawdown", f'{risk.get("max_drawdown", 0):.2%}')
 rcols[2].metric("Cash allocation", f'{risk.get("cash_pct", 0):.1%}')
 rcols[3].metric("Invested exposure", f'{risk.get("gross_exposure_pct", 0):.1%}')
 benchmark_return = paper.get("benchmark_return")
 if benchmark_return is not None:
  st.metric("SPY return since paper benchmark start", f'{benchmark_return:.2%}')
 st.caption(f"Simulated as of {paper.get('as_of', 'not available')} · {paper.get('trades_count', 0)} recorded trades")
 st.write("**Open positions**")
 if paper.get("positions"):
  st.dataframe(paper["positions"], use_container_width=True, hide_index=True)
 else:
  st.info("No open positions in the latest replay.")
 history = paper.get("equity_history", [])
 if history:
  st.write("**Paper account equity history**")
  chart = pd.DataFrame(history).set_index("date")
  chart_cols = ["equity"]
  if "benchmark_price" in chart and chart["benchmark_price"].notna().any():
   base = chart["benchmark_price"].dropna().iloc[0]
   chart["SPY (normalized to $10k)"] = chart["benchmark_price"] / base * 10000
   chart_cols.append("SPY (normalized to $10k)")
  st.line_chart(chart[chart_cols])
  st.write("**Drawdown history**")
  if "drawdown" in chart:
   st.line_chart(chart[["drawdown"]])
 st.write("**Recent simulated trades**")
 if paper.get("trades"):
  st.dataframe(paper["trades"][-20:][::-1], use_container_width=True, hide_index=True)
 else:
  st.info("No simulated trades yet.")
 st.write("**Risk rules**")
 st.json(paper.get("rules", {}))


st.divider()
st.header("ETF rotation discovery · experimental")
rotation = d.get("rotation", {})
rotation_wf = rotation.get("walk_forward", {})
if rotation_wf.get("status") != "complete":
 st.info(rotation_wf.get("message", "Rotation validation will appear after sufficient history is downloaded."))
else:
 roos = rotation_wf.get("out_of_sample", {})
 st.caption(rotation_wf.get("method", "Expanding-window ETF rotation validation"))
 rcols = st.columns(5)
 rcols[0].metric("OOS total return", f'{roos.get("total_return", 0):.1%}')
 rcols[1].metric("OOS annualized", f'{roos.get("annualized_return", 0):.1%}')
 rcols[2].metric("OOS Sharpe", f'{roos.get("sharpe", 0):.2f}')
 rcols[3].metric("OOS max drawdown", f'{roos.get("max_drawdown", 0):.1%}')
 rcols[4].metric("OOS excess vs SPY", f'{roos.get("excess_vs_spy", 0):+.1%}')
 st.caption(f'{rotation_wf.get("fold_count", 0)} held-out folds · {roos.get("observations", 0)} OOS daily observations · {rotation_wf.get("candidate_count", 0)} candidate configurations')
 if rotation_wf.get("folds"):
  st.dataframe(pd.DataFrame(rotation_wf["folds"]), use_container_width=True, hide_index=True)
 st.write("**Latest selected ETFs**")
 st.write(", ".join(rotation.get("latest_equity_signals", [])) or "No equity ETF entry signals")
st.caption("Experimental research only. Long historical simulations do not establish a persistent edge. Review fold-level results and forward paper performance; no live orders are enabled.")
