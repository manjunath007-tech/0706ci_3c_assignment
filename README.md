# Google Play apps | What do star ratings tell us about reach?

In this historical sample, review volume tracks reported installs closely. Average stars show almost no rank association with installs. Missing ratings also concentrate among small apps, so a ratings-only analysis would overlook much of that group.

## Data and objective

[Google Play Store CSV from the instructor's list](https://raw.githubusercontent.com/krishnaik06/playstore-Dataset/main/googleplaystore.csv) · [Source repository](https://github.com/krishnaik06/playstore-Dataset)

This project examines how app reach varies with ratings, review counts and pricing. It also tests whether missing data changes which titles appear in those comparisons. Each source row describes a store listing. The analysis gives each distinct title one vote.

| Source fields | Interpretation |
|---|---|
| App, Category, Genres | Display name, store section and semicolon-separated genre tags |
| Rating, Reviews | Average stars on a 1–5 scale and total review count |
| Size, Installs | Package size or device-dependent label, and a reported install threshold such as 10,000+ |
| Type, Price | Free or paid status and dollar price, treated as USD |
| Content Rating | Intended age or audience classification |
| Last Updated, Current Ver, Android Ver | Most recent listed update date, release identifier and Android compatibility |

## Reproduce the analysis

Use Python 3.12. Open a terminal in the folder containing this README and the original CSV. Run the following in Windows PowerShell.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe analysis.py
~~~

On macOS or Linux use `python3.12 -m venv .venv` and replace the Windows interpreter path in both later commands with `.venv/bin/python`. Use an English date locale for the source month names.

The script reads `googleplaystore.csv` locally, validates the data and rebuilds [the processed CSV](playstore_processed.csv), [the statistical audit](results/audit.txt) and both figures. Expected final shape is `(9659, 24)`. The audit includes samples, types, missing counts, summary statistics, outlier fences and group sizes. All reported numbers below refer to the included snapshot.

## Cleaning and verification

| Stage | Rows | Columns |
|---|---:|---:|
| Original, approximately 7.27 MiB in Pandas with deep memory counting | 10,841 | 13 |
| Remove 483 exact repeats | 10,358 | 13 |
| Exclude one shifted record | 10,357 | 13 |
| Consolidate 698 additional listings with repeated titles | 9,659 | 13 |
| Add 11 features | 9,659 | 24 |

- The original data lacks 1,474 ratings, eight app versions, three Android versions, one audience label and one payment type. The record for Life Made WI-Fi Touchscreen Photo Frame has a rating of 19, category 1.9 and Free in the install field. Several fields are displaced, so guessing the missing category could misclassify it. The audit preserves this rejected record.
- Trim whitespace and standardize category and payment label case. The single missing payment type has zero price, so assign Free. Check all payment labels against price.
- Parse dates, convert reviews and install thresholds to integers, and strip dollar signs. Replace Size with size_mb using 1,000 k per M. Keep version identifiers as text to preserve dotted releases.
- Keep the latest update per exact trimmed title, then the largest review count and finally the first source row for ties. This reduces repeated weighting. Median reviews fall from 1,680 to 969. There are 85 titles spanning categories. Without package IDs, different apps sharing a name may be merged and category counts depend on the chosen record.
- Keep 1,463 ratings, eight current versions and two Android versions unknown. Leave 1,229 device-dependent sizes blank. Filling them with averages would hide differences in coverage. Rating summaries use available ratings and correlations use complete pairs.
- Flag observations beyond 1.5 times the interquartile range below Q1 or above Q3. Apply the price rule to paid titles because most prices are zero. Keep plausible extremes and use medians, rank correlations and logarithmic axes to limit their influence.

## Findings

![Category counts, stars, reviews and paid prices](results/distributions.png)

1. Family contains 1,874 titles across the 33-category sample, almost double the 946 in Game. Overall statistics therefore give Family more weight.
2. Free apps account for 8,905 of 9,659 titles (92.2%). The overall price median of zero says little about paid apps.
3. Paid apps have a median price of $2.99. The 73 prices above the $10.24 upper fence include a $400 listing.
4. The middle half of 8,196 observed ratings lies between 4.0 and 4.5 stars. Small rating differences are common around the median of 4.3.
5. The 271 titles with five stars have a median of just four reviews. A perfect score can reflect very little feedback.
6. Mean reviews reach 216,765 compared with a median of 969. The upper tail includes 1,657 titles above 73,563.75 reviews.

![Missingness, device-dependent sizes, payment comparisons and correlations](results/relationships.png)

7. Missing ratings fall from 64.36% below 1,000 installs to 0.06% at one million or more. Filtering out unrated titles leaves only 638 of 1,790 in the lowest band.
8. Device-dependent sizes move in the opposite direction, from 2.63% to 26.72%. Restricting comparisons to known sizes disproportionately excludes widely installed apps.
9. Reviews and install floors have a Spearman correlation of 0.968. Their ranks tend to move together even across very different scales.
10. Stars and install floors have a correlation of only 0.027 among rated titles. Stars alone give little indication of reach in this snapshot.
11. Free titles have a median install floor of 100,000 versus 1,000 for paid titles. The data cannot establish whether charging causes this gap.
12. Paid titles average 4.26 stars versus 4.17 for free titles. Below 1,000 installs the ordering reverses, with 4.23 paid versus 4.38 free. In the highest band only 22 rated titles are paid, so that comparison is particularly uncertain.

## Feature design

| Added column | Calculation and use |
|---|---|
| days_since_update | Days from the listed update to 8 August 2018, the latest observed date. Compares update recency on a fixed scale. |
| weekend_update | Saturday or Sunday update. Supports release scheduling comparisons. |
| title_length | Trimmed character count. Measures how much display space a title may need. |
| multiple_genres | Semicolon in Genres. Separates cross-genre listings from single tags. |
| min_android_major | First major version in the requirement. Groups compatibility by Android generation, ignoring minor releases. |
| variable_size | Flags a device-dependent package. Identifies why the numeric size is unavailable. |
| rating_missing | Flags an absent score. Measures coverage by segment. |
| log_reviews | Natural log of one plus reviews. Preserves zero and compresses very large counts. |
| price_band | Free, positive through $2, above $2 through $5, or above $5. Compares pricing tiers. |
| reach_band | Install floors grouped at 1,000, 100,000 and 1 million, each boundary included in the higher band. Supports comparisons at similar reach. |
| review_percentile | Average tied review rank divided by category size. Benchmarks a title against category peers. |

The audit reports each feature's type, missing count and distinct values before CSV export. Only min_android_major has missing values among new features, with 992 device-dependent requirements and two absent versions. Checks cover nonnegative counts, valid scores, unique titles, category boundaries, rank ranges, flags and reversal of the log transform. CSV readers may need to restore date and categorical types.

## Interpretation and limits

The reach bands reveal where rating coverage collapses and where the free versus paid comparison changes direction. Report review counts and coverage alongside stars when comparing apps. Install thresholds are lower bounds, so exact downloads, revenue and conversion rates cannot be recovered. The data describes a historical sample with unknown sampling coverage. A single last-update date per title cannot measure release frequency or changes in popularity.

This is descriptive EDA. For launch-time install prediction, exclude installs, reach bands and all post-launch feedback, including rating availability, review ranks and log reviews. Use only information available at prediction time. For future modeling, split by time before fitting group statistics, use training-only reference distributions and calculate recency relative to the prediction date. No predictive performance is claimed.
