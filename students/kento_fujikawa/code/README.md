# Canada Flood Dashboard

Streamlit dashboard for historical flood records in Canada (1980–2025): province map, period controls,
flood-likelihood estimate, and a chat assistant.

- Entry point: `code/app.py`
- Data: place `historical_flood_event_en.gpkg` in `data/`
- Secrets (private host settings only): `OPENROUTER_API_KEY`, `EE_PROJECT`, `EE_SERVICE_ACCOUNT_JSON`
  (see `.streamlit/secrets.toml.example`). Never put credentials in GitHub, notebooks, URLs or chat.
- Chat uses `openrouter/free`. Records, the likelihood estimate and CSV export keep working if the provider is busy.
- The free host may need waking after inactivity.

## Run locally
    pip install -r requirements.txt
    streamlit run code/app.py

## Notes
The likelihood is a Poisson estimate from recorded events (recent years weighted more), not a hydrological forecast.
Third-party data and software retain their own terms and attribution. The instructor retains the final licence decision.
