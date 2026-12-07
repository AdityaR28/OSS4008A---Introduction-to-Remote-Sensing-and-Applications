# History of Wildfires in Canada
Project #23 | OSS4008A - Introduction to Remote Sensing and Applications

## What it is
A web tool that shows where wildfires burned in Canada from 2001 to 2023. It has an
interactive map, filters (region, season, selected year or cumulative), a time slider with
play, a yearly chart, and an AI assistant you can ask questions in plain English.

## How to run it
1. Open code/OSS4008A_wildfire_tool.ipynb in Google Colab.
2. Run Cell 1 (connects to Google Earth Engine; needs a free Earth Engine account and your own project ID).
3. Run Cell 2 (starts the tool). Click the link it prints to open the tool in a new tab.

## Data
MODIS MCD64A1 burned area (500 m, monthly) from Google Earth Engine, with province
boundaries. Figures are estimates because the data is coarse.

## The AI assistant
It turns your question into a small plan (what, where, when), then runs that plan on the real data.
Without an API key it uses keyword rules; with one it uses an LLM. It is not a trained detection model.

## Folders
- code/ : Colab notebooks
- data/ : data notes
- results/ : screenshots and report

## Progress log
(keep your existing entries below)

## Progress log
### Nov 9-12, 2026
- Set up GitHub and Colab push workflow
- Connected Google Earth Engine
- Built 2023 burned-area map of Canada
- Built yearly burned-area chart (2001-2023)
- Built a Wildfires button and year slider (UI prototype)
- Next: annotation or existing burn-scar dataset, model training, connect to dashboard


### Nov 23, 2026 (Progress 3)
- Built the full dashboard: AI assistant panel (left), interactive map with Wildfires button and year slider (right)
- Assistant answers prompts such as "show wildfires in 2015", "which year had the most burned area?", "compare 2023 and 2015" and "show the trend", and drives the map and charts
- Fixed Earth Engine timeouts (simplified border, parallel requests, 1 km sampling) and blocked map tiles (satellite basemap)
- Next: train a burned-area detection model on annotated images, then connect to the shared dashboard
