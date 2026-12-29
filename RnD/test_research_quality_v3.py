"""Independent research quality checks; no production changes."""
import json
from pathlib import Path
import numpy as np
from RnD.research_quality_v3 import deduplicate, equity_stats, nonoverlap_indices

def main():
    a=np.array([0,1,0,1,0,0],dtype=bool)
    b=np.array([0,1,0,1,1,0],dtype=bool)
    z=np.zeros(6,dtype=bool)
    kept, aliases=deduplicate({"structure":("Structure",a,z),"smc":("SMC",b,z)},4)
    assert ("smc","BUY") in aliases and not kept["smc"][1].any()
    assert equity_stats([10,-10])["max_drawdown_pct"] > 9.99
    assert nonoverlap_indices([1,2,4,5,8],3).tolist()==[1,5]
    result={"checks":"passed","scope":"synthetic only","aliases":[{"signal":k[0],"side":k[1],"canonical":v} for k,v in aliases.items()],"equity":equity_stats([10,-10]),"limitations":["Not integrated into existing sweep","No market data or pattern validation","Equity is sequential, not a portfolio simulation"]}
    p=Path("data/research/audit"); p.mkdir(parents=True,exist_ok=True)
    (p/"quality_v3.json").write_text(json.dumps(result,indent=2))
    print(json.dumps(result))
if __name__=="__main__": main()
