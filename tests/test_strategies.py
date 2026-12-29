import pandas as pd
from ai_quant_lab.strategies import rsi,build_signals,stats

def test_rsi_length():
 x=pd.Series(range(1,50),dtype=float)
 assert len(rsi(x))==len(x)

def test_signal_shapes():
 idx=pd.date_range("2022-01-01",periods=260)
 x=pd.DataFrame({"SPY":range(100,360),"XYZ":range(80,340)},index=idx,dtype=float)
 z=build_signals(x)
 assert z["momentum"].shape==x.shape

def test_stats_empty():
 assert stats(pd.Series(dtype=float))["total_return"]==0

def test_stats_positive():
 assert stats(pd.Series([.001]*252))["total_return"]>0
