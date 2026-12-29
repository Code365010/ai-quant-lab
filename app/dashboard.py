import json
from pathlib import Path
import streamlit as st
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
