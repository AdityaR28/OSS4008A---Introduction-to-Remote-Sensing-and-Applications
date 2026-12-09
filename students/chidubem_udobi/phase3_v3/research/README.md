# Reproduce the December 9 experiments

Run from the app folder on branch `chidubem-scientific-validation`. Keep the new research outputs separate from the baseline and archive directories.

```sh
python -m pip install -r requirements.txt
export PYTHONPATH=.
python research/batch.py output/detection
python research/reference.py output/detection output/osm-reference
python research/sentinel.py output/detection output/sentinel
python research/landcover.py output/sentinel
python research/figures.py output
for site in kanata-core toronto north-gower muskoka; do
  python research/proximity_layers.py "$site" "output/sentinel/$site" output/detection
done
```

Public COG downloads use verified TLS and HTTP byte ranges. This batch requires no Earth Engine sign-in. The dashboard’s live Earth Engine controls still require an authorized project. Fixed date ranges and a pinned model are recorded. Live aerial mosaics, OSM and STAC catalogs can change. Copy the run directories and recording date if rerunning. The assessment uses CPU. For a single test experiment, pass `--only kanata-core--baseline`. Use `--site` with the Sentinel runner to restrict the vegetation sites.

Result structure is described in [results/dec09](../results/dec09/README.md). [Annotation and training](TRAINING.md) uses a different, reviewed holdout. Do not infer accuracy from the public map reference alone.
