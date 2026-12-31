# Alerte Compresseur: detecting an air leak in real time

[![Tests](https://github.com/Imranch4/metro-compressor-monitoring/actions/workflows/tests.yml/badge.svg)](https://github.com/Imranch4/metro-compressor-monitoring/actions/workflows/tests.yml) · [Version française](README.md) · [**90-second video**](demo/video/alerte_compresseur_90s.mp4) (French captions)

**Does an AI method detect failures earlier than a simple rule, and with how many false alarms per week?**

A metro train makes its own compressed air. When air leaks, the compressor keeps pumping without a break. The goal is to warn the maintenance team before the train can no longer run. This project compares four methods on seven months of real measurements, then runs them in real time.

![Dashboard during the failure of 5 June 2020](figures/11_tableau_grafana.png)

*The failure of 5 June 2020, replayed through the system. Red lines are alerts. The grey area is the failure reported by maintenance.*

## The answer

**No, not clearly earlier. All four methods find the 4 failures, but all of them raise too many false alarms. None is recommended as it stands.**

| | Simple rule | EWMA chart | Isolation Forest | Autoencoder |
|---|---|---|---|---|
| Failure 1, 18 April | **1 h 24 after** | 2 h 00 after | 2 h 00 after | 2 h 00 after |
| Failure 2, 29 May | 45 min after | 1 h 30 after | **30 min after** | **30 min after** |
| Failure 3, 5 June | **49 min after** | 2 h 00 after | 1 h 00 after | 1 h 00 after |
| Failure 4, 15 July | **15 h 14 before** | 11 h 30 before | 13 h 30 before | 13 h 30 before |
| False alarms, 6 allowed | **12** | 14 | 25 | 15 |
| False alarms per week, 0.5 allowed | **0.90** | 1.05 | 1.87 | 1.12 |

Times are relative to the start reported by maintenance. An alert raised during a failure is a **detection**. Only failure 4 was **predicted**.

- **The simple rule** raises an alert when one filling phase lasts over an hour, or when the last five rest periods are all very short.
- **The EWMA chart** (exponentially weighted moving average) tracks the share of time spent pumping, and raises an alert when it drifts too far from the usual level.
- **The Isolation Forest and the autoencoder** learn normal operation, then flag unusual hours.

A team willing to accept about one false alarm per week should use the simple rule: it raises the fewest, and AI only gains 15 minutes, on a single failure.

## Objectives

They were [set before any method was built](docs/03_cahier_des_charges.md) (in French).

| Objective | Limit | Result | |
|---|---|---|---|
| Failures with a useful alert (at least 2 h before the end) | at least 3 of 4 | 4 of 4, for every method | ✅ Met |
| False alarms during the test | at most 0.5 per week | 0.90 to 1.87 per week | ❌ **Missed** |
| Time from a measurement to its alert on screen | under 10 s | 0.7 to 4.1 s | ✅ Met |
| Measurements lost or counted twice, despite 5 outages | 0 | 0 out of 242,779 | ✅ Met |
| Gap between the live score and the offline score | under 10⁻⁹ | 4 × 10⁻¹⁵ | ✅ Met |

## What we learned

![Alerts from the four methods during the test period](figures/08_evaluation.png)

*Blue: useful alerts. Orange: false alarms. Grey bands: reported failures. Bottom: false alarms per method, with the limit of 6.*

- **The tuning period was too short.** Each method raised only one false alarm in it, but it lasted three and a half weeks. The test lasted thirteen.
- **False alarms happen at the same moments.** The 66 alarms fall into 19 moments. In the [analysis](docs/08_fausses_alertes.md), 40 of them look like real leaks. No maintenance report confirms this, so they still count as false.
- **A sign worth checking.** During failures 1 to 3, the purge pressure stays near 2 bar instead of 0. This sign was picked after seeing the test period: it is a lead for other data, not a result.

## How it works

```mermaid
flowchart LR
  R["Replay<br/>sends measurements"] --> K["Kafka<br/>transports"] --> S["FastAPI service<br/>scores each one"]
  S --> B[("TimescaleDB<br/>stores")] --> G["Grafana<br/>displays"]
  B -. "bookmark" .-> S
```

1. **Data is split by date.** Training from February to mid-March 2020, tuning until 17 April, then testing. The test period was opened only once, with a program [committed beforehand](https://github.com/Imranch4/metro-compressor-monitoring/commit/4807dc3).
2. **The same code runs offline and live.** All 1,516,948 measurements were replayed: the alerts are [identical](docs/09_temps_reel.md).
3. **Nothing gets lost.** Measurements, alerts and the bookmark are written together, or not at all. A [reliability test](docs/10_fiabilite.md) kills Kafka, the database and the service mid-stream, and GitHub Actions runs it again on every change.
4. **Every alert is explained.** It is stored with the measurements responsible for it and their usual values.

**Tools:** Python, SciPy, scikit-learn, PyTorch, MLflow, Kafka, TimescaleDB, FastAPI, Grafana, Streamlit, Docker Compose, pytest, GitHub Actions.

## Run it

**The full system, in one command.** You need [Python 3.13](https://www.python.org/downloads/), Docker running and 20 GB of disk space.

```powershell
git clone https://github.com/Imranch4/metro-compressor-monitoring
cd metro-compressor-monitoring
py -3.13 demarrer.py
```

On Linux or macOS: `python3.13 demarrer.py`.

The program installs the libraries, downloads the data (208 MB), trains the models, starts the services, then replays the failure of 5 June in Grafana. No account is needed. On a laptop, it takes about 8 minutes the first time, not counting the Docker image downloads, then 3 minutes.

**The web demo alone**, with no Docker and no data to download:

```powershell
py -3.13 -m pip install -r demo/requirements.txt
py -3.13 -m streamlit run demo/app.py
```

The code, the interfaces and the detailed documentation are in French.

## Limits

- **Four failures, one compressor.** That is too few to give a percentage, or to say which method would be best elsewhere.
- **All four failures are air leaks.** The project says nothing about other failures or about the compressor's remaining life.
- **Dates come from maintenance reports.** A leak may have started before its reported start.
- **The data is replayed**, it does not come from a running train. Everything runs on one PC, with a single copy of the messages.
- **The test period cannot be used again.** Any new version must be judged on other data.

## Use of AI

This project was built with an AI coding assistant.

- **The assistant** wrote the code, the tests and the texts. At the author's request, it also wrote the simple rule, chose the thresholds and analysed the false alarms.
- **The author** chose the topic, the question, the data, the tools and the evaluation rules, including the false alarm limit and the cost of a missed failure. They decided when to open the test period.

The [detailed log](docs/usage-ia.md) (in French) says who did what, step by step.

## Data and licence

[MetroPT-3](https://doi.org/10.24432/C5VW3R), by N. Davari, B. Veloso, R. Ribeiro and J. Gama, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) licence. Details in [data/README.md](data/README.md).

Personal project, with no official link to the data producers. Code under the [MIT licence](LICENSE).
