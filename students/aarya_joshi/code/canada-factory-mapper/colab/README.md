# Colab releases

For the final delivery, open `notebooks/Final_Delivery.ipynb` in Google Colab and run top to bottom. It downloads the external backend ZIP from the immutable commit in `release.json` and verifies its SHA-256. No GitHub token is needed.

Alternatively, upload `canada-factory-mapper-backend.zip` using Colab's left Files pane before running section 1. The normal ZIP picker is a fallback. Upload the ZIP intact; do not upload individual backend files.

Authenticate Earth Engine with your own authorized Google account/project when prompted. `first-project-508720` is a project ID, not an API key. The Python website opens in a separate tab and requires the Colab runtime to remain connected.

Progress_2.ipynb and Progress_3.ipynb are historical checkpoints. Use Final_Delivery.ipynb for the current interface and verification.

The archive contains source, reference data, tests and recorded case evidence. It excludes notebooks, Google credentials and downloaded model weights. Rebuild using `python tools/package_backend.py`, publish the ZIP, update `release.json` to its commit, then regenerate the final notebook. Do not overwrite an immutable release URL.
