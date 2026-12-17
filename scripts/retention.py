"""Compare matched, cumulative survivor counts, not replay-inclusive chart values."""
import csv,sys
from pathlib import Path

def summarize(path):
    with Path(path).open(encoding="utf-8-sig",newline="") as f:
        rows=list(csv.DictReader(f))
    result={}
    for x in rows:
        k=(x["pair"],x["variant"])
        t=int(x["second"])
        n=int(x["remaining"])
        d=result.setdefault(k,{})
        if t in d or t<0 or n<0 or k[1] not in ("A","B"):
            raise ValueError(f"检查组名、重复秒或负数 {k} {t}")
        d[t]=n
    return result

def compare(data, cuts):
    if not data or not cuts:
        raise ValueError("需要成对的 A/B 和转场秒")
    for pair in sorted(set(k[0] for k in data)):
        a,b=(data.get((pair,v),{}) for v in "AB")
        if set(a)!=set(b) or not {0,5}.issubset(a) or max(a)<=5:
            raise ValueError("两版请提供相同时间点，含0秒、5秒与片尾")
        def rates(d):
            ns=[d[t] for t in sorted(d)]
            if any(x<y for x,y in zip(ns,ns[1:])) or d[5]<=0:
                raise ValueError("仅支持持续观看人数，不能使用含重播的热度曲线")
            if any(t<1 or t-1 not in d or t+2 not in d or not d[t-1] for t in cuts):
                raise ValueError("转场需要前1秒及后2秒数据，分母必须大于0")
            return [ns[-1]/d[0],ns[-1]/d[5]]+[d[t+2]/d[t-1] for t in cuts]
        ra,rb=rates(a),rates(b)
        print(pair,"A/B 起始人数",a[0],b[0],"片尾秒",max(a))
        for name,x,y in zip(["完播","5 秒后看到结尾"]+[f"{t} 秒转场" for t in cuts],ra,rb):
            print(f"{name}  A {x:.2%}  B {y:.2%}  相差 {(x-y)*100:+.2f} 个百分点")

if __name__=="__main__":
    compare(summarize(sys.argv[1]),[int(x) for x in sys.argv[2:]])
