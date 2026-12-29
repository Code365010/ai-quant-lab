import numpy as np
import pandas as pd

def rsi(close: pd.Series, period: int = 2) -> pd.Series:
    d=close.diff()
    up=d.clip(lower=0).ewm(alpha=1/period,adjust=False).mean()
    down=(-d.clip(upper=0)).ewm(alpha=1/period,adjust=False).mean()
    rs=up/down.replace(0,np.nan)
    return 100-100/(1+rs)

def build_signals(close: pd.DataFrame, benchmark: str="SPY"):
    ret=close.pct_change(20)
    bench=ret[benchmark] if benchmark in ret else ret.mean(axis=1)
    sma50=close.rolling(50).mean()
    sma200=close.rolling(200).mean()
    sma5=close.rolling(5).mean()
    mid=close.rolling(20).mean()
    lower=mid-2*close.rolling(20).std()
    rsi2=close.apply(rsi,period=2)
    mom=close.gt(sma50)&ret.gt(0)&ret.gt(bench,axis=0)
    mr=close.lt(lower)&rsi2.lt(10)&close.gt(sma200)
    return {"momentum":mom.fillna(False),"mean_reversion":mr.fillna(False),
            "momentum_exit":close.lt(sma50).fillna(False),
            "mean_reversion_exit":close.gt(sma5).fillna(False)}

def stats(returns: pd.Series):
    r=returns.dropna()
    if r.empty:return {"total_return":0.0,"annualized_return":0.0,"volatility":0.0,"sharpe":0.0,"max_drawdown":0.0}
    eq=(1+r).cumprod(); years=len(r)/252
    vol=float(r.std()*np.sqrt(252)) if len(r)>1 else 0.0
    return {"total_return":float(eq.iloc[-1]-1),
      "annualized_return":float(eq.iloc[-1]**(1/years)-1) if eq.iloc[-1]>0 else -1.0,
      "volatility":vol,"sharpe":float(r.mean()/r.std()*np.sqrt(252)) if len(r)>1 and r.std()>0 else 0.0,
      "max_drawdown":float((eq/eq.cummax()-1).min())}
