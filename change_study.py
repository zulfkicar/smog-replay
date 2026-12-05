"""Local CPU experiment. Historical end-of-day replay, not the 23:15 live cutoff."""
from pathlib import Path
import gzip, json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

BASE = Path(__file__).resolve().parent
OUT = BASE / "docs/research"
PUBLIC = BASE / "public"
KEY = ["site", "day"]
MODELS = ["p", "temp", "evening"]


def daily(h):
    """Index is the local start of the represented hour for both providers."""
    h = h.dropna().sort_index().asfreq("h")
    h = h.where(np.isfinite(h) & (h >= 0))
    avg = h.resample("D").mean().where(h.resample("D").count() >= 18)
    tail = h.where(h.index.hour >= 18)
    e = tail.resample("D").mean().where(tail.resample("D").count() >= 3)
    # Shift on a complete daily calendar, not to the next available row.
    return pd.DataFrame({"y": avg, "p": avg.shift(), "tilt": (e-avg).shift(),
                         "gap": avg.shift()-avg.shift(2)})


def train():
    records = []
    for city in ["lahore", "karachi", "islamabad", "peshawar"]:
        h = pd.read_csv(BASE.parents[2]/f"Research/pm25-conformal/data/raw/openaq_pm25_{city}.csv")
        h.index = pd.to_datetime(h.time_utc, utc=True).dt.tz_convert("Asia/Karachi").dt.tz_localize(None)
        d = daily(h.pm25)
        records.append(d[(d.index < "2025-12-01") & d.index.month.isin([12,1,2])].dropna())
    d = pd.concat(records)
    model = make_pipeline(StandardScaler(), Ridge(alpha=10))
    model.fit(d[["p","gap","tilt"]], d.y-d.p)
    return model, len(d), str(d.index.max().date())


def score():
    z = pd.read_csv(OUT/"challenger-pairs.csv", parse_dates=["day"])
    assert len(z)==616 and not z.duplicated(KEY).any()
    sites = set(z.site)
    parts = []
    for f in sorted((BASE/"winter-cache").glob("hist-*.json.gz")):
        with gzip.open(f) as fp:
            r = json.load(fp)
        for row in r["rows"]:
            if row["station_id"] in sites and row["qc_state"].lower() in ("raw","ok"):
                parts.append((row["station_id"], row["timestamp_utc"], row["pm25"]))
    h = pd.DataFrame(parts, columns=["site","utc","pm"]).dropna().drop_duplicates()
    assert not h.duplicated(["site","utc"]).any()
    # Hawanama labels the hour END; OpenAQ input above uses interval starts.
    h.index = pd.to_datetime(h.utc,utc=True).dt.tz_convert("Asia/Karachi").dt.tz_localize(None)-pd.Timedelta(hours=1)
    feats = pd.concat([daily(g.pm).assign(site=k) for k,g in h.groupby("site")]).rename_axis("day").reset_index()
    z = z.merge(feats,on=KEY,how="left",validate="one_to_one",suffixes=("","_raw"))
    assert np.allclose(z.y,z.y_raw) and np.allclose(z.p,z.p_raw)
    model, n, last = train()
    good = z[["p","gap","tilt"]].notna().all(axis=1)
    z["evening"] = z.temp.copy()  # predetermined fallback, keep all 616 rows
    z.loc[good,"evening"] = np.maximum(0,z.loc[good,"p"]+model.predict(z.loc[good,["p","gap","tilt"]]))
    z["fallback"] = ~good
    z[KEY+["city","winter","y",*MODELS,"tilt","fallback"]].to_csv(OUT/"change-pairs.csv",index=False)
    scores = []
    for city,g in [("Pooled",z),*z.groupby("city")]:
        actual = g.y-g.p
        for tag,mask in [("All",actual.notna()),("Rise",actual>=25),("Fall",actual<=-25)]:
            for k in MODELS:
                err = g.loc[mask,k]-g.loc[mask,"y"]
                alerts = g[k]-g.p >= 25 if tag=="Rise" else g[k]-g.p <= -25
                scores.append(dict(city=city,slice=tag,model=k,n=len(err),mae=abs(err).mean(),
                    hits=int((mask&alerts).sum()) if tag!="All" else None,
                    alerts=int(alerts.sum()) if tag!="All" else None))
    s = pd.DataFrame(scores)
    s.to_csv(OUT/"change-scores.csv",index=False)
    # Resample whole calendar weeks within winter, keeping stations paired.
    rng = np.random.default_rng(51)
    total = 0
    for winter,g in z.groupby("winter"):
        gain = (g.temp-g.y).abs()-(g.evening-g.y).abs()
        weeks = ((g.day-pd.Timestamp(f"{winter}-12-01")).dt.days//7)
        blocks = gain.groupby(weeks).agg(["sum","count"]).to_numpy()
        total += blocks[rng.integers(len(blocks),size=(10000,len(blocks)))].sum(axis=1)
    ci = np.percentile(total[:,0]/total[:,1],[2.5,97.5]).round(2).tolist()
    (PUBLIC/"change-study.json").write_text(json.dumps(dict(scores=json.loads(s.to_json(orient="records")),
        training=n,last_train=last,fallback=int(sum(~good)),gain_ci=ci),allow_nan=False))
    print("Paired weekly bootstrap interval:",ci)
    print("Train:",n,"through",last,"fallback:",sum(~good))
    print(s[s.city=="Pooled"].to_string(index=False))
    print(s[s.slice=="All"].pivot(index="city",columns="model",values="mae"))
    return z


def plot(z):
    fig, axes = plt.subplots(2,1,figsize=(10,5.6),sharex=True,sharey=True,layout="constrained")
    for ax,city in zip(axes,["Karachi","Rawalpindi"]):
        g=z[(z.city==city)&(z.winter==2025)].copy()
        for k in ["y","temp","evening"]: g[k] -= g.p
        d=g.groupby("day")[["y","temp","evening"]].mean().asfreq("D")
        ax.axhline(0,color="#8b6746",ls=":",label="Persistence (zero)")
        for k,label,color,ls in [("y","Measured","#172d41","-"),("temp","Frozen temperature","#008477","--"),("evening","Evening challenger","#99517a","-.")]:
            ax.plot(d.index,d[k],color=color,ls=ls,lw=1.5,label=label)
        ax.set(title=city,ylabel="Change (µg/m³)")
        ax.spines[["right","top"]].set_visible(False)
    axes[0].legend(ncol=2,fontsize=8)
    axes[-1].set_xlabel("Target day · Pakistan time")
    fig.suptitle("Did the forecast anticipate the change from yesterday?",weight="bold")
    fig.savefig(PUBLIC/"change-panel.png",dpi=150)
    plt.close(fig)


if __name__=="__main__":
    plot(score())
