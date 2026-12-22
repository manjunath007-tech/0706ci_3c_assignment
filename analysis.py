"""Google Play snapshot study. Run with Python 3.12 from any directory."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
OUT.mkdir(exist_ok=True)
report = []


def record(title, value):
    report.append(f"\n## {title}\n{value}\n")


# 1. Inspect the original before changing any values.
raw = pd.read_csv(ROOT / "googleplaystore.csv")
record("Raw shape and deep memory in bytes", (raw.shape, raw.memory_usage(deep=True).sum().item()))
record("First five rows", raw.head().to_string())
record("Raw schema", pd.DataFrame({
    "dtype": raw.dtypes, "missing": raw.isna().sum(),
    "missing_pct": raw.isna().mean().mul(100).round(3), "distinct": raw.nunique()}))
record("Raw type labels", raw.Type.value_counts(dropna=False))
record("Raw audience labels", raw["Content Rating"].value_counts(dropna=False))

# 2. Remove exact repeats, then quarantine records with shifted columns.
d = raw.drop_duplicates().copy()
record("Exact copies removed", len(raw) - len(d))
for col in d.select_dtypes(include="object"):
    d[col] = d[col].str.strip().replace("", np.nan)
d.Category = d.Category.str.upper()
d.Type = d.Type.str.title()
bad = (~d.Category.str.fullmatch("[A-Z_]+", na=False)
       | ~d.Installs.str.fullmatch(r"[0-9,]+\+?", na=False)
       | (d.Rating.notna() & ~d.Rating.between(1, 5)))
record("Rejected records", d[bad].to_string())
d = d[~bad].copy()
d.Reviews = pd.to_numeric(d.Reviews).astype("int64")
d.Installs = d.Installs.str.replace(r"[, +]", "", regex=True).astype("int64")
d.Price = d.Price.str.removeprefix("$").astype(float)
d["Last Updated"] = pd.to_datetime(d["Last Updated"], format="%B %d, %Y")
d.loc[d.Type.isna() & d.Price.eq(0), "Type"] = "Free"
variable = "Varies with device"
# Use decimal MB. Leave variable sizes unknown.
size = d.Size.mask(d.Size.eq(variable))
assert size.dropna().str.fullmatch(r"[0-9.]+[Mk]").all()
d["size_mb"] = size.str[:-1].astype(float) / np.where(size.str.endswith("k", na=False), 1000, 1)
d.drop(columns="Size", inplace=True)
assert d.Type.isin(["Free", "Paid"]).all() and d.Type.eq("Paid").equals(d.Price.gt(0))
assert d[["Price", "Reviews", "Installs"]].ge(0).all().all()
assert d.size_mb.dropna().gt(0).all() and d["Last Updated"].notna().all()
record("Category counts before title consolidation", d.Category.value_counts())
record("Titles in multiple categories", d.groupby("App").Category.nunique().gt(1).sum())
record("Median reviews before consolidation", d.Reviews.median())
# Prefer the latest update, then the most reviewed listing. Source order breaks ties.
d = (d.sort_values(["Last Updated", "Reviews"], ascending=False)
     .drop_duplicates("App").sort_index().reset_index(drop=True))
assert d.App.is_unique and d.App.notna().all() and not d.duplicated().any()
record("Clean shape", d.shape)
record("Numeric summary", d.describe().T.to_string())
record("Categorical summary", d.describe(include="object").T.to_string())

# 3. Explore distributions, including extremes that may be legitimate.
for name, values in {"Reviews": d.Reviews, "Paid price": d.Price[d.Price.gt(0)],
                     "Rating": d.Rating.dropna(), "Size MB": d.size_mb.dropna()}.items():
    q1, q3 = values.quantile([.25, .75])
    margin = 1.5 * (q3 - q1)
    record(name + " IQR fences and count outside",
           (float(q1-margin), float(q3+margin), int((~values.between(q1-margin, q3+margin)).sum())))
record("Largest prices", d.nlargest(5, "Price")[["App", "Price"]])
record("By payment model", d.groupby("Type").agg(
    apps=("App","size"), rated=("Rating","count"), mean_rating=("Rating","mean"),
    median_reviews=("Reviews","median"), median_floor=("Installs","median"),
    median_usd=("Price","median")).to_string())
record("Monotonic associations (pairwise Spearman)", d[["Reviews","Installs","Rating","Price","size_mb"]].corr(method="spearman"))
record("Perfect scores by review count", d.loc[d.Rating.eq(5), "Reviews"].describe())
record("Overall", d[["Rating","Reviews","Installs","size_mb"]].describe())
record("Audience", d["Content Rating"].value_counts())

# 4. Derive interpretable segments and within-category comparisons.
base = list(d.columns)
anchor = d["Last Updated"].max()
record("Latest update", anchor)
d["days_since_update"] = (anchor - d["Last Updated"]).dt.days
d["weekend_update"] = d["Last Updated"].dt.dayofweek.ge(5)
d["title_length"] = d.App.str.len()
d["multiple_genres"] = d.Genres.str.contains(";", regex=False)
d["min_android_major"] = d["Android Ver"].str.extract(r"^(\d+)", expand=False).astype("Int64")
d["variable_size"] = d.size_mb.isna()
d["rating_missing"] = d.Rating.isna()
d["log_reviews"] = np.log1p(d.Reviews)
d["price_band"] = pd.cut(d.Price, [-1, 0, 2, 5, np.inf],
                         labels=["Free", "Up to $2", "Over $2 to $5", "Over $5"])
d["reach_band"] = pd.cut(d.Installs, [0, 1000, 100000, 1000000, np.inf],
                         right=False, labels=["<1k", "1k–<100k", "100k–<1M", "1M+"])
d["review_percentile"] = d.groupby("Category").Reviews.rank(pct=True, method="average")
features = d.columns.difference(base, sort=False)
schema = pd.DataFrame({"dtype": d.dtypes, "missing": d.isna().sum(), "unique": d.nunique()})
record("Final validation", schema)
assert d[features.drop("min_android_major")].notna().all().all()
assert d.min_android_major.isna().equals(d["Android Ver"].isna() | d["Android Ver"].eq(variable))
assert d.min_android_major.dropna().between(1, 8).all()
assert d.days_since_update.ge(0).all() and d.title_length.gt(0).all()
assert d.review_percentile.between(0, 1).all() and np.allclose(np.expm1(d.log_reviews), d.Reviews)
assert d.price_band.eq("Free").equals(d.Price.eq(0))
assert d.reach_band.eq("1M+").equals(d.Installs.ge(1000000))
assert all(str(d[c].dtype) == "bool" for c in
           ["variable_size", "rating_missing", "multiple_genres", "weekend_update"])
reach = d.groupby("reach_band", observed=True).agg(
    apps=("App","size"), missing_pct=("rating_missing","mean"), median_reviews=("Reviews","median"))
reach.missing_pct *= 100
record("Rating coverage by install floor", reach)
segments = d.groupby(["reach_band","Type"], observed=True).Rating.agg(["count","mean"])
record("Rated titles by reach and payment", segments)
record("Price distribution", d.price_band.value_counts())
record("Variable size share by reach", d.groupby("reach_band", observed=True).variable_size.mean())
record("Category sizes", d.Category.value_counts())
record("Final shape", d.shape)
(OUT / "audit.txt").write_text("\n".join(report), encoding="utf-8")
d.to_csv(ROOT / "playstore_processed.csv", index=False)
print(d.shape)

# 5. Publish figures. Counts weight each retained title equally.
navy, teal, orange = "#193655", "#087F79", "#C45228"
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#adbcca", "text.color": navy,
                     "axes.labelcolor": navy, "axes.titleweight": "bold",
                     "axes.titlepad": 12, "font.size": 10})


def panels():
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), layout="constrained")
    fig.get_layout_engine().set(w_pad=.18, h_pad=.18)
    return fig, axes.flat


def save(fig, name):
    fig.savefig(OUT / name, dpi=150)
    plt.close(fig)


fig, (a, b, c, e) = panels()
cats = d.Category.value_counts().head(6).sort_values()
a.bar_label(a.barh(cats.index.str.title(), cats, color=teal), padding=4)
a.set(title="Largest categories by title count", xlim=(0, 2150))
b.hist(d.Rating.dropna(), bins=np.arange(.95, 5.1, .1), color=teal)
b.axvline(d.Rating.median(), color=navy, linestyle="--", label="Median 4.3")
b.set(title="Ratings cluster near four stars", xlabel="Stars", ylabel="Rated titles")
b.legend(frameon=False)
c.hist(d.log_reviews / np.log(10), bins=32, color=navy)
c.set(title="Review volume spans several orders of magnitude",
      xlabel="Reviews + 1 (log scale)", ylabel="Titles")
c.set_xticks(range(0, 9, 2), ["1", "100", "10k", "1M", "100M"])
e.boxplot(d.loc[d.Price.gt(0), "Price"], vert=False, widths=.4,
          flierprops={"marker": "o", "markersize": 4, "markeredgecolor": orange})
e.set(xscale="log", title="Paid titles have a long upper price tail",
      xlabel="Listed price in USD (log scale)", yticks=[])
e.set_xticks([1, 3, 10, 30, 100, 400], ["1","3","10","30","100","400"])
save(fig, "distributions.png")

fig, (a, b, c, e) = panels()
for axis, values, title in [
    (a, reach.missing_pct, "Missing ratings by install band"),
    (b, d.groupby("reach_band", observed=True).variable_size.mean()*100,
     "Device-dependent sizes by install band")]:
    axis.bar_label(axis.bar(values.index.astype(str), values, color=teal),
                   labels=[f"{v:.2f}%" for v in values], padding=4)
    axis.set(title=title, ylim=(0, values.max()*1.2), xlabel="Reported install floor")
    axis.yaxis.set_major_formatter(PercentFormatter(100))
for kind, color in [("Free", teal), ("Paid", orange)]:
    group = segments.xs(kind, level="Type")
    c.scatter(group.index.astype(str), group["mean"], color=color, s=70, label=kind)
c.set(title="Mean stars among rated titles", ylabel="Stars", xlabel="Reported install floor", ylim=(3.9,4.6))
c.legend(ncol=2, frameon=False, loc="lower right")
metrics = ["Reviews", "Installs", "Rating", "Price", "size_mb"]
corr = d[metrics].corr(method="spearman")
e.imshow(corr, vmin=-1, vmax=1, cmap="BrBG", aspect="auto")
for (i, j), v in np.ndenumerate(corr.values):
    e.text(j, i, f"{v:.2f}", ha="center", va="center", color="white" if abs(v)>.6 else navy)
e.set_xticks(range(5), metrics)
e.set_yticks(range(5), metrics)
e.set_title("Spearman rank correlations")
save(fig, "relationships.png")

