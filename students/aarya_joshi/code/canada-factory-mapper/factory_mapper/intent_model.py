"""Small, explainable AI model for the map chatbot; not an image detector.

Training: tokenize example requests, learn TF-IDF weights, and average normalized
vectors for each intent. Inference: choose the nearest intent centroid by cosine
similarity. Entity extraction and dataset counts are handled separately.
"""

from collections import Counter
import math
import re

from .pipeline import ROOT, read_json, write_json
from .service import folded

STOPWORDS = "a an the in of for me my to and please can you do with on are is what this that these there it us i would like could".split()
TRAINING = {
    "filter": ["show factories in Ontario", "display chemical facilities", "find manufacturing sites in Quebec",
               "filter the map by steel", "only show the pilot locations", "locate factories near Hamilton",
               "switch to Alberta industries", "show factories inside this area", "map industrial facilities in BC",
               "display facilities within this box", "restrict the map to paper manufacturing", "find factories in Toronto"],
    "count": ["how many factories are there", "count the selected facilities", "number of factories in Ontario",
              "how many pilot sites", "total number of chemical plants", "count sites inside this area",
              "how many factories in Hamilton", "give me the facility count", "how many results match the filters"],
    "summary": ["summarize the current selection", "give me an overview of these facilities", "break down the data by sector",
                "compare manufacturing sectors", "report on the selected area", "which sector has the most sites",
                "analyze the current map data", "show sector statistics", "compare province counts", "summarise the inventory"],
    "selected": ["tell me about the selected facility", "explain this factory record", "what is the selected company",
                 "details for the clicked marker", "describe the selected site", "what are the coordinates of this facility",
                 "show information about this location", "tell me about this selected factory"],
    "imagery": ["load satellite imagery", "show Sentinel imagery", "open the Earth Engine layer",
                "show a satellite image for this factory", "get GEE imagery", "view satellite data", "display RGB satellite tiles"],
    "status": ["is the image detector trained", "what can this project do", "what is the current project status",
               "has factory detection been completed", "are these AI detections", "is the data live", "is the model ready"],
    "reset": ["clear all filters", "reset the map", "remove the selection", "show all factories in Canada",
              "go back to all Canada", "start over with every facility", "clear my search and filters"],
    "help": ["help me use this map", "what can I ask you", "show example questions", "how do the buttons work",
             "give me instructions", "what commands are available", "how can I filter facilities"],
}


def tokens(text):
    return [t for t in re.findall(r"[a-z0-9]+", folded(text)) if t not in STOPWORDS]


def normalize(vector):
    length = math.sqrt(sum(v * v for v in vector.values()))
    return {k: v / length for k, v in vector.items()} if length else {}


def vectorize(text, idf):
    counts = Counter(tokens(text))
    return normalize({t: (1 + math.log(count)) * idf[t] for t, count in counts.items() if t in idf})


def train():
    documents = [phrase for phrases in TRAINING.values() for phrase in phrases]
    frequency = Counter(t for phrase in documents for t in set(tokens(phrase)))
    idf = {t: math.log((1 + len(documents)) / (1 + count)) + 1 for t, count in sorted(frequency.items())}
    centroids = {}
    for intent, phrases in TRAINING.items():
        summed = Counter()
        for phrase in phrases:
            summed.update(vectorize(phrase, idf))
        centroids[intent] = normalize(dict(summed))
    return {"name": "factory-map-intent-v1", "algorithm": "TF-IDF nearest-centroid intent classifier",
            "kind": "map_language_intent_classifier", "general_purpose_llm": False,
            "satellite_image_detector": False, "training_examples": len(documents),
            "stopwords": STOPWORDS, "idf": idf, "centroids": centroids,
            "similarity_threshold": 0.15,
            "score_notice": "Cosine similarity is not a calibrated probability or detection accuracy."}


def predict(text, model):
    vector = vectorize(text, model["idf"])
    scores = {intent: sum(value * centroid.get(token, 0) for token, value in vector.items())
              for intent, centroid in model["centroids"].items()}
    intent = max(scores, key=scores.get)
    return {"intent": intent if scores[intent] >= model["similarity_threshold"] else "unknown",
            "similarity": scores[intent]}


def load_model(root=ROOT):
    return read_json(root / "models/map_assistant.json")


if __name__ == "__main__":
    model = train()
    write_json(ROOT / "models/map_assistant.json", model)
    print(f"Trained {model['algorithm']} on {model['training_examples']} map requests.")
