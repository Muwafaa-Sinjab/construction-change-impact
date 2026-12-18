# construction-change-impact
Construction project management &amp; change impact analysis system – SENG 330 (Prime Software)
## How to run

```bash
pip install -r requirements.txt
python -m streamlit run app.py
```

The app opens in the browser at http://localhost:8501.

The AI suggestion is optional: without a `.env` file, the app works normally and you select activities manually. To turn it on, copy `.env.example` to `.env` and fill in `AI_API_KEY` and `AI_MODEL`. Never commit the `.env` file.

To start from a clean sample project, delete the database first: `rm -f data/app.db`
