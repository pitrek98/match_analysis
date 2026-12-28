# Match Analyst Hub

An interactive football analytics dashboard built with **Streamlit**, **StatsBomb Open Data**, **mplsoccer**, and **Google Gemini API**. 

The application demonstrates an end-to-end sports analytics workflow: extracting and filtering event-level match data, visualizing spatial and tactical patterns on the pitch, and combining deterministic Python aggregations with LLM-powered tactical summaries to eliminate manual reporting friction and hallucinations.

## Features

- **Broadcast-Style Scoreboard & Match Stats:** Displays final score, goal scorers with exact minutes (`(P)` / `(OG)`), and side-by-side team statistics (possession proxy, xG/npxG, shooting, passing, pressing, and discipline).
- **Shot Map:** Plots shot locations, xG-scaled markers, goals, and optional shot direction arrows.
- **Momentum (xG Flow & Action Dominance):** Combines cumulative Expected Goals step charts with 5-minute action advantage bar charts.
- **Player Heatmap:** Generates KDE heatmaps for individual players or full teams across all touches, passes, or defensive actions.
- **Pass Network:** Maps average player positions and frequent passing links up to the first substitution or across any custom minute range.
- **Shots Table:** Filterable tabular view of all shots with `MM:SS` timestamps, xG, outcomes, and shot types.
- **AI Briefing:** Computes exact match statistics in Python (including shot types, pitch flank shares, pressing volume, and red card timings) and sends the structured summary to Gemini to generate concise, objective tactical observations.

## Test it online:
The app runs at https://match-analysis.streamlit.app/. Test it anytime.

## Run locally:

### Create and activate a Python 3.12 virtual environment

**Windows (PowerShell):**

```powershell
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3.12 -m venv venv
source venv/bin/activate
```

### Install dependencies

```bash
pip install -r requirements.txt
```

### Configure the Gemini API key (optional for the AI Briefing tab)

Create a `.streamlit/secrets.toml` file in the project root:

```toml
GEMINI_API_KEY = "YOUR_GEMINI_API_KEY"
```

*(Alternatively, you can paste the key directly into the password input inside the **AI Briefing** tab at runtime.)*

### Run the application

```bash
streamlit run app.py
```

The app will open automatically in your browser at `http://localhost:8501`.

## Tech Stack

* **UI & Hosting:** Streamlit
* **Data:** StatsBomb Open Data (`statsbombpy`)
* **Data Processing:** Pandas, NumPy, SciPy
* **Visualization:** Matplotlib, mplsoccer
* **AI / LLM:** Google Gemini API (`google-genai`)