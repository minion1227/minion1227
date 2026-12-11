<p align="center">
  <img src="assets/hero.svg" width="100%" alt="minion1227: data scientist and data engineer. An animated forecast fan whose realised outcome lands inside the 80% band." />
</p>

<p align="center">
  <a href="https://minion1227.github.io/alphacast/"><img src="https://img.shields.io/badge/live-alphacast%20forecast%20dashboard-22d3ee?style=for-the-badge&labelColor=0a0f1e" alt="alphacast live dashboard" /></a>
  <a href="https://minion1227.github.io/customer-churn-retention-lab/"><img src="https://img.shields.io/badge/live-churn%20retention%20lab-818cf8?style=for-the-badge&labelColor=0a0f1e" alt="churn retention lab live demo" /></a>
  <a href="https://minion1227.github.io/alphacast/#/track"><img src="https://img.shields.io/badge/ledger-frozen%20spec%2C%20scored%20nightly-34d399?style=for-the-badge&labelColor=0a0f1e" alt="public forecast ledger" /></a>
</p>

<img src="assets/divider.svg" width="100%" alt="" />

### `$ python -m whoami`

```python
class DataScientist(DataEngineer):
    focus      = ["probabilistic forecasting", "causal & experimental evaluation", "data pipelines"]
    principle  = "if it isn't out-of-sample, it didn't happen"
    reports    = "intervals, not point estimates, and the results that failed too"
    stack      = {"core": ["Python", "SQL", "R"], "store": ["Parquet", "DuckDB", "PostgreSQL", "Spark"],
                  "model": ["XGBoost", "LightGBM", "statsmodels", "PyTorch"], "ship": ["FastAPI", "Docker", "Actions"]}
    currently  = "running a frozen-spec forecast ledger for a Bittensor SN61 subnet token"
```

<img src="assets/divider.svg" width="100%" alt="" />

### How I work

<p align="center">
  <img src="assets/pipeline.svg" width="100%" alt="Six pipeline stages: sources, ingest, transform, model, evaluate, serve, with a quality gate between each stage." />
</p>

<img src="assets/divider.svg" width="100%" alt="" />

### Lab notebook

Each project is written up as an experiment: one question, a method fixed in advance, and the result, including what did not work.

<a href="https://minion1227.github.io/alphacast/">
  <img src="assets/generated/alphacast.svg" width="100%" alt="EXP-01 alphacast: live forecast card, refreshed nightly from the dashboard's published data." />
</a>

<a href="https://minion1227.github.io/customer-churn-retention-lab/">
  <img src="assets/churn.svg" width="100%" alt="EXP-02 customer churn retention lab: a model-ranked call list finds about twice the churners of the current rule." />
</a>

<img src="assets/divider.svg" width="100%" alt="" />

### Live from the pipeline

<img src="assets/generated/activity.svg" width="100%" alt="Cumulative GitHub contributions with daily counts, project milestones and weekday totals, re-rendered nightly." />

<sub>Both cards above are re-drawn every night by <a href=".github/workflows/profile.yml">a GitHub Action</a> running <a href="scripts/render.py">one standard-library Python script</a>: no third-party stats widgets.</sub>

<img src="assets/divider.svg" width="100%" alt="" />

### Toolchain

| | |
|:--|:--|
| **Languages** | ![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white) ![SQL](https://img.shields.io/badge/SQL-336791?style=flat-square&logo=postgresql&logoColor=white) ![R](https://img.shields.io/badge/R-276DC3?style=flat-square&logo=r&logoColor=white) ![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?style=flat-square&logo=javascript&logoColor=black) ![Bash](https://img.shields.io/badge/Bash-4EAA25?style=flat-square&logo=gnubash&logoColor=white) |
| **Data engineering** | ![Apache Spark](https://img.shields.io/badge/PySpark-E25A1C?style=flat-square&logo=apachespark&logoColor=white) ![Apache Airflow](https://img.shields.io/badge/Airflow-017CEE?style=flat-square&logo=apacheairflow&logoColor=white) ![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?style=flat-square&logo=duckdb&logoColor=black) ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white) ![Apache Parquet](https://img.shields.io/badge/Parquet-50ABF1?style=flat-square&logo=apacheparquet&logoColor=white) ![pandas](https://img.shields.io/badge/pandas-150458?style=flat-square&logo=pandas&logoColor=white) ![Snowflake](https://img.shields.io/badge/Snowflake-29B5E8?style=flat-square&logo=snowflake&logoColor=white) ![BigQuery](https://img.shields.io/badge/BigQuery-669DF6?style=flat-square&logo=googlebigquery&logoColor=white) ![Databricks](https://img.shields.io/badge/Databricks-FF3621?style=flat-square&logo=databricks&logoColor=white) |
| **Statistics & forecasting** | ![statsmodels](https://img.shields.io/badge/statsmodels-3B5998?style=flat-square&logo=python&logoColor=white) ![SciPy](https://img.shields.io/badge/SciPy-8CAAE6?style=flat-square&logo=scipy&logoColor=white) ![GARCH](https://img.shields.io/badge/arch%20(GARCH)-555555?style=flat-square) ![Quantile regression](https://img.shields.io/badge/quantile%20regression-555555?style=flat-square) ![A/B testing](https://img.shields.io/badge/experiments%20%26%20A%2FB-555555?style=flat-square) |
| **Machine learning** | ![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?style=flat-square&logo=scikitlearn&logoColor=white) ![XGBoost](https://img.shields.io/badge/XGBoost-189FDD?style=flat-square) ![LightGBM](https://img.shields.io/badge/LightGBM-9ACD32?style=flat-square) ![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?style=flat-square&logo=pytorch&logoColor=white) ![TensorFlow](https://img.shields.io/badge/TensorFlow-FF6F00?style=flat-square&logo=tensorflow&logoColor=white) ![SHAP](https://img.shields.io/badge/SHAP-555555?style=flat-square) |
| **LLM & RAG** | ![LangChain](https://img.shields.io/badge/LangChain-1C3C3C?style=flat-square&logo=langchain&logoColor=white) ![OpenAI](https://img.shields.io/badge/OpenAI%20API-412991?style=flat-square&logo=openai&logoColor=white) ![FAISS](https://img.shields.io/badge/FAISS-555555?style=flat-square) ![Chroma](https://img.shields.io/badge/Chroma-555555?style=flat-square) |
| **Serving & MLOps** | ![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white) ![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white) ![Kubernetes](https://img.shields.io/badge/Kubernetes-326CE5?style=flat-square&logo=kubernetes&logoColor=white) ![GitHub Actions](https://img.shields.io/badge/GitHub%20Actions-2088FF?style=flat-square&logo=githubactions&logoColor=white) ![Redis](https://img.shields.io/badge/Redis-DC382D?style=flat-square&logo=redis&logoColor=white) ![MongoDB](https://img.shields.io/badge/MongoDB-47A248?style=flat-square&logo=mongodb&logoColor=white) ![AWS S3](https://img.shields.io/badge/AWS%20S3-569A31?style=flat-square&logo=amazons3&logoColor=white) |
| **Visualization** | ![Plotly](https://img.shields.io/badge/Plotly-3F4F75?style=flat-square&logo=plotly&logoColor=white) ![Matplotlib](https://img.shields.io/badge/Matplotlib-11557C?style=flat-square) ![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=flat-square&logo=streamlit&logoColor=white) ![SVG](https://img.shields.io/badge/hand--built%20SVG%20%2F%20JS-FFB13B?style=flat-square&logo=svg&logoColor=black) |

<img src="assets/divider.svg" width="100%" alt="" />

### Lab rules

1. **Split by time, never at random.** Every score here comes from walk-forward folds that only see the past.
2. **Beat a baseline that tries.** Models are compared against tuned rules and adaptive random walks, not straw men.
3. **Report the interval.** A skill score without a confidence interval is a rumour; overlapping zero means "not shown".
4. **Publish the misses.** Results that failed stay in the write-up, next to the ones that worked.
5. **Freeze the spec, then keep score.** Forecasts are logged before the outcome and scored by an append-only ledger.
6. **Pipelines over notebooks.** If it can't run unattended at 03:00 with its checks passing, it isn't finished.

<p align="center">
  <img src="assets/footer.svg" width="100%" alt="A hypothesis test: z = 3.1 lands in the rejection region, so the null hypothesis that this is just another GitHub profile is rejected." />
</p>
