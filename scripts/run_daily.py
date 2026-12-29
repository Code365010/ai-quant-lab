import json
from datetime import datetime,timezone
from pathlib import Path
import pandas as pd
import yfinance as yf
from ai_quant_lab.strategies import build_signals,stats

ROOT=Path(__file__).resolve().parents[1]
def main():
    tickers=[x.strip() for x in (ROOT/"config/universe.txt").read_text().splitlines() if x.strip()]
    data=yf.download(tickers,period="2y",interval="1d",auto_adjust=True,group_by="column",progress=False,threads=True)
    if data.empty or not isinstance(data.columns,pd.MultiIndex):raise RuntimeError("Market data unavailable or unexpected format")
    close=data["Close"].dropna(axis=1,how="all"); op=data["Open"].reindex(columns=close.columns)
    sig=build_signals(close)
    output={"generated_at":datetime.now(timezone.utc).isoformat(),"mode":"research_only","benchmark":"SPY","strategies":{},"latest_signals":{}}
    for name,exit_name,hold in [("momentum","momentum_exit",20),("mean_reversion","mean_reversion_exit",5)]:
        s=sig[name]; ex=sig[exit_name]; held={}; daily=[]
        for i in range(len(close.index)-1):
            d,n=close.index[i],close.index[i+1]
            rets=[op.at[n,t]/op.at[d,t]-1 for t in held if pd.notna(op.at[d,t]) and pd.notna(op.at[n,t]) and op.at[d,t]>0]
            day=float(sum(rets)/len(rets)) if rets else 0.0
            sells=[t for t,a in held.items() if bool(ex.at[d,t]) or a>=hold]
            buys=[t for t in close.columns if bool(s.at[d,t]) and t not in held]
            for t in sells:held.pop(t,None)
            for t in buys[:max(0,5-len(held))]:held[t]=0
            for t in list(held):held[t]+=1
            day-=((len(sells)+min(len(buys),max(0,5-len(held))))*0.20)*0.0006
            daily.append(day)
        output["strategies"][name]=stats(pd.Series(daily))
        output["latest_signals"][name]=[t for t in close.columns if bool(s.iloc[-1][t])]
    output["tickers_downloaded"]=list(close.columns)
    p=ROOT/"reports/latest.json";p.parent.mkdir(exist_ok=True);p.write_text(json.dumps(output,indent=2))
    print(json.dumps(output,indent=2))
if __name__=="__main__":main()
