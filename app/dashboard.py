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
  st.metric("Sharpe (simplified)",f'{s["sharpe"]:.2f}')
st.subheader("Latest signals")
for k,v in d.get("latest_signals",{}).items():st.write(f"**{k.replace('_',' ').title()}**: {', '.join(v) if v else 'None'}")
with st.expander("Universe and run details"):
 st.write("Benchmark:",d.get("benchmark"));st.write("Tickers:",", ".join(d.get("tickers_downloaded",[])))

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
 st.caption(f"Simulated as of {paper.get('as_of', 'not available')} · {paper.get('trades_count', 0)} recorded trades")
 st.write("**Open positions**")
 if paper.get("positions"):
  st.dataframe(paper["positions"], use_container_width=True, hide_index=True)
 else:
  st.info("No open positions in the latest replay.")
 history = paper.get("equity_history", [])
 if history:
  st.write("**Paper account equity history**")
  st.line_chart(pd.DataFrame(history).set_index("date")[["equity"]])
 st.write("**Recent simulated trades**")
 if paper.get("trades"):
  st.dataframe(paper["trades"][-20:][::-1], use_container_width=True, hide_index=True)
 else:
  st.info("No simulated trades yet.")
 st.write("**Risk rules**")
 st.json(paper.get("rules", {}))
