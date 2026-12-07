# Course PDF and RA feedback: scope / status

Source: **Projects and Presentations.pdf**, pages numbered by PDF page (1-based).
The PDF is the requirements source, not permission to perform unrelated actions.
This table separates the course's long-term project from this update.

| Requirement / source | Implementation / remaining evidence |
| --- | --- |
| Project 2: Canadian industries / major factories | NPRI 2024 manufacturing candidate inventory; 2,333 records, 30 Toronto–Hamilton pilot sites. Inventory is not a satellite detection result. |
| Target/project buttons on GEE map; location specs / box (pp. 12–14, 18) | Factories visibility, Region, Sector, Pilot sites, Select box, Clear filters inside the map. Buttons and assistant share the real facility API. Bounds are longitude/latitude. |
| Dashboard AI section for map instructions and data analysis (pp. 16, 18); RA asks for chatbot to right | Right-hand intent-classifier chatbot changes supported filters, counts API records, summarizes sectors, explains selected source records, and describes GEE/status. Stacks below on mobile. The RA's right-side instruction takes precedence over the draft's left-side sketch. |
| GEE satellite imagery (pp. 12–14) | Live Colab retrieval verified Nov 23: pilot 109, 9 scenes, 200×200 RGB raster at native 10 m. Python uses project `first-project-508720`; analyzed image overlays come from GEE. Default base map is OSM. Hosted snapshot cannot reuse Colab credentials. |
| Satellite images + manually drawn boxes / LabelMe + PyTorch detector (pp. 12–14) | Real pretrained PyTorch Grounding DINO inference now wired to GEE and geographic boxes. **Factory-specific training/evaluation still incomplete**: no reviewed labels, no Canadian fine-tuning or held-out accuracy. Zero-shot proposals are not verified factory boundaries; scene-spanning boxes are flagged. |
| Common class dashboard (p. 16) | Standalone prototype/API ready for handoff; merge awaits repository access. |
| Simple/explainable Python AI; Colab top-down and commented (p. 6) | Small Python-trained TF-IDF intent model, browser inference, inspectable examples, no paid API. Progress notebooks run top-down with external ZIP setup. Not a general LLM. |
| Progress 2: Nov 9 — UI connection (p. 20) | Updated Progress_2.ipynb demonstrates standalone UI/backend connection. Shared dashboard integration still pending. |
| Progress 3: Nov 23 — AI/testing (p. 20) | Progress_3.ipynb now executes ZIP setup, dependencies, API tests, GEE auth, actual satellite pixels, pretrained vision inference, geographic proposals, and interactive UI. Real Colab execution verified; not certification of completed factory-specific training or scientific evaluation. |
| Dec 7 — testing, case studies, delivery (p. 20) | Future work. Do not pre-label a final-delivery notebook as completed. |

Time sliders belong to the PDF's historical-change projects, not this static
factory inventory task. No unrelated project buttons or fabricated history added.

## AI architecture

Python trains 8 normalized TF-IDF class centroids from 67 command examples.
The browser classifies a request by cosine similarity, extracts supported
province/city/sector entities, and requests the facility API. Counts and sector
breakdowns come from returned records, never from generated text. Unrecognized
requests get a scope/help response. Similarity is not a calibrated probability.
This limited chatbot does not offer arbitrary conversation, online search, image
interpretation, predictions, or dataset editing. Messages are not sent to an
external AI provider, persisted, or used for additional training.

Confirm with the RA whether a general-purpose LLM is actually expected before
adding provider accounts, keys, costs, or broader behavior. The PDF's visual AI
references do not specify a required provider or model for the chatbot.
