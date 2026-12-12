# DyeScan

**DyeScan reads U.S. drug labels and reports how many name a synthetic dye, which dyes, and where natural colorants could take their place.**

It is a data project built for a Build assignment: a Python pipeline over the FDA's public openFDA drug label service, with an interactive dashboard.

## Run it (Windows)

1. Unzip the folder.
2. Double-click **START.bat**.
3. The first time, choose a download size. Standard is a random sample (recommended first). **Everything** reads every label from the FDA's bulk files (`fetch_bulk.py`) and shows exact shares, but takes longer and was only tested on mock data. When it finishes, the dashboard opens in your browser.

Next time, double-click START.bat again and choose 1 to open the dashboard, or 2 to download fresh data.

Prefer a terminal? `pip install -r requirements.txt`, then `python fetch_labels.py`, `python analyze.py`, `python -m streamlit run app.py`.

## What it does

| Tab | What you get |
|---|---|
| Overview | Estimated share of labels naming each dye, with 95% confidence whiskers; prevalence by product type; natural colorants |
| Trends and patterns | Share by year with confidence band; dye by dosage form heatmap; dyes that appear together; whether the same medicine is sold without a dye |
| Find a medicine | Type a medicine name, see which labels name a dye and which do not, with links to the official labels |
| Replacement guide | Pick a dye: usage in the labels, natural candidates for that shade with stability notes from published reviews, a downloadable laboratory brief |
| Explore labels | Every label with the dyes found, a quote from the label as evidence, and a link to the official label |
| Check the detection | Judge a random set of labels yourself; the app reports how accurate the text matching is |
| Method and limitations | How it works, in plain language |

## Why the numbers can be trusted

- **Random, stratified sample.** `fetch_labels.py` splits the database into calendar quarters, asks the FDA each quarter's true size, and reads random pages of 10 labels from each. Every row records its quarter, that size and its page.
- **Weighted estimate and honest interval.** `stats_utils.py` weights quarters by size and computes a confidence interval that accounts for the stratification and for labels being drawn in pages (stratified ratio estimator, linearised variance).
- **Simulation test.** `tests/simulate_coverage.py` builds a fake database with known answers and repeats the sampling plan 1,000 times. The weighted 95% interval contained the truth 95.0% of the time; a simple interval that ignores the design contained it 70.1% of the time.
- **Accuracy of the text matching** is measured by you in the Check the detection tab.
- **Unit tests:** `python -m unittest discover tests -v`

## Limitations

- Estimates describe labels in the openFDA drug label service with product data and an effective date from 2019 on. They are not a count of every medicine sold.
- Dyes are found by matching names in label text. "None detected" is not proof of absence.
- Presence, not amount. Nothing here assesses safety and it is not medical advice.
- The Replacement guide uses two food-science reviews. They do not show that any colorant is approved for, or stable in, a medicine.
- Dosage form is estimated from keywords. Many labels have no product type recorded.
- Order of labels within a quarter is not documented by the FDA.

## Credit

Data: openFDA drug label service, U.S. Food and Drug Administration (https://open.fda.gov/apis/drug/label/). Official labels: DailyMed, National Library of Medicine.

Inspired by Thilakaratne R, et al. (2022), *Exposures to FD&C synthetic color additives from over-the-counter medications and vitamins in United States children and pregnant women* (https://pmc.ncbi.nlm.nih.gov/articles/PMC10541320/), a laboratory study of 25 over-the-counter products. DyeScan is a separate survey of label text and is not a replication of that study.

Natural colorant properties: Divya et al. (2025), *Foods* 14(18):3187; Molina et al. (2023), *Molecules* 28(3):1200.
