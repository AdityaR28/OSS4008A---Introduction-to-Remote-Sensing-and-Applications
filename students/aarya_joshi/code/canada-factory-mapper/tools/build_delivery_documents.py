"""Create the final report and landscape digital poster from actual project evidence.

Run using the bundled Python runtime with ReportLab and Pillow. No invented
accuracy, annotations or successful building boundaries are inserted.
"""
from pathlib import Path
import json
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle,getSampleStyleSheet
from reportlab.lib.enums import TA_LEFT
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,PageBreak,Table,TableStyle,Image,KeepTogether
from reportlab.pdfgen import canvas
from reportlab.graphics.shapes import Drawing,Rect,String,Line
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics import renderPDF
from reportlab.lib.utils import ImageReader
from PIL import Image as PILImage

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'delivery';OUT.mkdir(exist_ok=True)
SUMMARY=json.loads((ROOT/'results/summary.json').read_text())
CASES=json.loads((ROOT/'results/final_live_cases/live_case_results.json').read_text())
THRESHOLDS=json.loads((ROOT/'results/final_cases/case_results.json').read_text())
REPO='https://github.com/AdityaR28/OSS4008A---Introduction-to-Remote-Sensing-and-Applications/tree/main/students/aarya_joshi'
TEAL=colors.HexColor('#087F78');INK=colors.HexColor('#12332F');PALE=colors.HexColor('#EFF5F3')
ORANGE=colors.HexColor('#D96536');GRAY=colors.HexColor('#576864')
S=getSampleStyleSheet()
S.add(ParagraphStyle(name='ReportTitle',fontName='Times-Bold',fontSize=18,leading=21,spaceAfter=10))
S.add(ParagraphStyle(name='Main',fontName='Times-Roman',fontSize=12,leading=14,spaceAfter=7))
S.add(ParagraphStyle(name='Sub',fontName='Times-Bold',fontSize=14,leading=17,spaceBefore=8,spaceAfter=6,keepWithNext=True))
S.add(ParagraphStyle(name='SmallText',fontName='Times-Roman',fontSize=10,leading=12,spaceAfter=6))
S.add(ParagraphStyle(name='CellText',fontName='Times-Roman',fontSize=10,leading=12))


def p(text,style='Main'):
    return Paragraph(text,S[style])


def table(rows,widths,header=True):
    contents=[[p(str(v),'CellText') for v in row] for row in rows]
    t=Table(contents,colWidths=widths,hAlign='LEFT',repeatRows=1 if header else 0)
    commands=[('VALIGN',(0,0),(-1,-1),'TOP'),('GRID',(0,0),(-1,-1),.4,colors.HexColor('#D9D9D9')),
              ('LEFTPADDING',(0,0),(-1,-1),7),('RIGHTPADDING',(0,0),(-1,-1),7),
              ('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]
    if header:commands += [('BACKGROUND',(0,0),(-1,0),PALE)]
    t.setStyle(TableStyle(commands));return t


def image(path,width,height=None):
    size=PILImage.open(path).size
    return Image(str(path),width=width,height=height or width*size[1]/size[0])


def flow(labels,width=468,height=75):
    d=Drawing(width,height);gap=8;w=(width-gap*(len(labels)-1))/len(labels)
    for i,label in enumerate(labels):
        x=i*(w+gap);d.add(Rect(x,12,w,height-20,fillColor=PALE,strokeColor=TEAL,strokeWidth=.6))
        lines=label.split('\n')
        for j,line in enumerate(lines):d.add(String(x+w/2,height-30-j*13,line,textAnchor='middle',fontName='Times-Roman',fontSize=10,fillColor=INK))
        if i<len(labels)-1:d.add(Line(x+w,40,x+w+gap,40,strokeColor=TEAL))
    return d


def page_footer(c,doc):
    c.setFont('Times-Roman',9);c.setFillColor(GRAY)
    c.drawString(72,37,'Canada Factory Mapper - Final delivery, December 7, 2026')
    c.drawRightString(540,37,str(doc.page))


def build_report():
    story=[]
    def add(text,style='Main'):story.append(p(text,style))
    def title(text):add(text,'ReportTitle')
    def sub(text):add(text,'Sub')
    def new():story.append(PageBreak())
    title('Canada Factory Mapper: Final Report')
    add('Aarya Joshi<br/>OSS4008A - Introduction to Remote Sensing and Applications<br/>December 7, 2026')
    sub('Summary')
    add('I built a Python web tool that connects a Canadian manufacturing reference inventory, an interactive map, an explainable command assistant and real satellite-model inference. The fixed 2024 NPRI snapshot yields 2,333 manufacturing candidates and a 30-site Toronto-Hamilton pilot. The tool filters, inspects and exports records, retrieves Sentinel-2 imagery through Google Earth Engine (GEE), and maps pretrained Grounding DINO proposals. [1-3]')
    add('The software workflow works, but the image model is not a reliable factory localizer in the tested setting. All three preselected December 7 cases returned a box spanning most of the image. These failures are retained and flagged. No Canadian-factory fine-tuning, reviewed factory labels or independent detection accuracy is claimed.')
    shot=ROOT/'docs/final_screenshots/map_assistant.jpg'
    if shot.exists():story.extend([image(shot,468),p('Final Python interface during local browser verification: a drawn spatial filter, saved actual GEE imagery and a right-side assistant returning the same one-record selection. The large orange box is a flagged model proposal, not a factory boundary.','SmallText')])
    add('Delivery includes the final Colab notebook, source and external backend ZIP, class-repository README/history, case evidence, this report/user manual, maintenance map and landscape digital poster. The final website opens in its own browser tab. [5,6]','SmallText')
    new()

    title('0. Product evolution across four meetings')
    add('The product developed from a reproducible reference-data backend into a usable, integrated Python tool. Each iteration reduced a practical barrier: preparing trustworthy records, exploring them through a UI, connecting real satellite inference, then packaging a reproducible final workflow. The success story is stronger software integration and clearer evidence, while factory-localization quality remains an open research problem.')
    story.append(table([['Checkpoint','New capability / user value','Evidence at that stage'],
        ['Progress 1 / October 19','Clean inventory and repeatable preparation; a bounded pilot for later imagery work.','2,333 candidates; 30 pilot sites; 10 software tests; saved notebook outputs.'],
        ['Progress 2 / November 9 + follow-up','Map/table, filters, record details and downloads; subsequent map controls and command assistant.','22 software tests at initial checkpoint; archived prototype screenshot; Ontario/pilot/empty-query checks.'],
        ['Progress 3 / November 23','Actual GEE pixels and pretrained vision proposals connected to the map and exports.','44 software tests in Colab; live UI screenshot; one retained Hamilton case with a quality warning.'],
        ['Progress 4 / December 7','One Python-authored interface, separate-tab Colab launch, repeatable cases and complete handoff.','53 software tests in Colab; three actual satellite cases; manual, maintenance map, report and poster.']],[113,181,174]))
    sub('How to read the case-study sequence')
    add('Each following page states the task, what was added, the observed result and the next improvement. The counts remain comparable because the underlying reference inventory is the same fixed 2024 snapshot. Test-suite growth reflects broader software coverage, not a measured increase in detection accuracy or usability.')
    add('Screenshot provenance: the Progress 2 and 3 images are retained checkpoint artifacts; the Progress 2 image includes follow-up enhancements rather than certifying the exact meeting-day state. The final image is from December 7 verification. No original Progress 1 meeting-day screenshot is available; its saved output is reproduced verbatim instead. Dates are checkpoint labels, not claims of weekly pushes to the class repository. [5]','SmallText')
    new()

    title('0.1 Progress 1: establish the data foundation')
    add('<b>Case-study task:</b> turn the raw government facility inventory into a consistent manufacturing-candidate dataset and a manageable imagery pilot.')
    add('<b>What changed:</b> the backend added source/configuration provenance, completeness and coordinate checks, deduplication, sector screening, CSV/GeoJSON outputs, an HTML map and 30 planned image requests. This made later UI and imagery work use the same prepared records instead of ad hoc copies.')
    n=json.loads((ROOT/'notebooks/Progress_1.ipynb').read_text())
    saved_output=''.join(''.join(o.get('text',[])) for o in n['cells'][6].get('outputs',[]))
    sub('Figure P1. Saved notebook evidence')
    evidence=Paragraph(escape(saved_output).replace('\n','<br/>'),ParagraphStyle('NotebookOutput',fontName='Courier',fontSize=10,leading=15,textColor=INK))
    box=Table([[evidence]],colWidths=[468]);box.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),PALE),('BOX',(0,0),(-1,-1),.5,TEAL),('LEFTPADDING',(0,0),(-1,-1),14),('TOPPADDING',(0,0),(-1,-1),14),('BOTTOMPADDING',(0,0),(-1,-1),14)]));story.append(box)
    add('Verbatim output excerpt from the executed Progress_1.ipynb, typeset for this report. This is evidence from the saved notebook, not a screenshot captured at the October meeting.','SmallText')
    sub('Outcome and next iteration')
    add('The saved run completed eight code cells with live GEE disabled and passed 10 software tests. It reconciled 7,715 source records to 2,333 candidates and a 30-site pilot. The initial map was generated but not visually verified at that checkpoint. Live imagery, labels, training and detection accuracy were not established.')
    add('<b>Next need:</b> provide an interface so users could explore, filter and export the prepared dataset without reading Python outputs. Evidence: docs/VERIFICATION.md, Progress_1.ipynb and results/summary.json.','SmallText')
    new()

    title('0.2 Progress 2: make the inventory usable')
    add('<b>Case-study task:</b> find a relevant subset of facilities and inspect or export it through an interactive interface.')
    story.append(image(ROOT/'docs/dashboard-preview.jpg',380))
    add('Figure P2. Archived map-and-assistant prototype, retained with the November 9 checkpoint and its follow-up work. The image shows the 30-site pilot selection and right-side assistant. It is not the final Python interface.','SmallText')
    add('<b>Improvement:</b> a standalone map/table UI connected to the Python service added province/sector/search filters, facility details and downloads. In response to RA feedback, follow-up work added map buttons, spatial selection, a right-side intent assistant and external-ZIP Colab loading.')
    add('<b>Observed result:</b> browser checks returned 1,107 Ontario candidates, 30 pilot sites and a true empty result for an impossible search; Reset restored the dataset. The initial checkpoint passed 22 Python tests. <b>Remaining gap:</b> live satellite retrieval and image-model execution were not yet verified. Evidence: docs/VERIFICATION_PROGRESS_2.md.','SmallText')
    new()

    title('0.3 Progress 3: connect real satellite inference')
    add('<b>Case-study task:</b> inspect Hamilton pilot NPRI 109 using actual satellite pixels and display the model output in the working map.')
    story.append(image(ROOT/'docs/progress3-live-preview.png',315))
    add('Figure P3. Retained November 23 live UI screenshot: GEE raster, orange proposal, preview and assistant response. The scene-spanning box is a known localization failure.','SmallText')
    add('<b>Improvement:</b> authenticated GEE retrieval, pretrained Grounding DINO inference, georeferenced boxes and evidence exports completed the image-to-map connection. The actual Colab run passed 44 software tests. The 200 x 200 Hamilton image combined 9 Sentinel-2 scenes at native 10 m resolution.')
    add('<b>Observed result:</b> one proposal scored about 0.439 and covered nearly the whole scene. The system flagged it rather than treating it as a confirmed factory. <b>Next need:</b> strengthen reproducibility, test more fixed cases and simplify the final Python interface. Evidence: docs/PROGRESS_3_VERIFICATION.md and results/vision_demo/.','SmallText')
    new()

    title('0.4 Progress 4: integrate, verify and hand off')
    add('<b>Case-study task:</b> run one Colab workflow, explore inventory through simple controls, inspect model evidence and retain reproducible outputs.')
    story.append(image(ROOT/'docs/final_screenshots/map_assistant.jpg',468))
    add('Figure P4. December 7 Python UI verification: map controls and drawn selection, right-side assistant, actual saved satellite imagery and explicit model-quality warning. The image case shown here is labelled replay; separate live runs are documented in Section 4.','SmallText')
    add('<b>Improvement:</b> Streamlit/Folium consolidated the workflow into a Python-authored application opening in a separate tab. The external backend ZIP is hash-checked; inventory downloads, AI evidence and recovery guidance are available in the same workflow. The final brief names Windy.com as a reference for intuitive filters; province, sector, search, pilot and spatial controls serve this dataset. No formal usability study is claimed. [6]')
    add('<b>Observed result:</b> 53 tests passed in Colab and three fixed satellite cases ran. A final reported All Canada widget-state error was corrected with an on_click callback; a regression test and a live Ontario-to-All-Canada check verified the reset. The corrected backend and matching notebook were published together.')
    sub('What the iterations achieved')
    add('The user journey now connects a traceable dataset to filtering, map questions, bounded satellite inspection and exportable evidence. Repeated cases also exposed the detector\'s limits more clearly: all three final cases produced flagged oversized boxes. The product improved in usability, integration, reproducibility and handoff completeness; better factory-localization accuracy remains future work.')
    new()

    title('1. Data and reference pipeline')
    add('Facility records come from Environment and Climate Change Canada\'s 2024 National Pollutant Release Inventory (NPRI) facility layer. The saved source was retrieved October 19, 2026. It contains 7,715 reporting records; local sector screening retains 2,333 candidates, excludes 5,297 non-manufacturing records and provisionally excludes 85 petroleum/coal-manufacturing records. These counts reconcile to the saved source. [1]')
    story.append(flow(['Official NPRI\n2024 source','Validate /\nscreen locally','CSV / GeoJSON\n+ audit','30-site pilot\n+ tile requests']))
    add('The pipeline checks record completeness, coordinates and facility-ID duplicates, preserves source attributes, and records hashes of both source and configuration. Implausible source NAICS values are preserved and flagged rather than guessed; named sectors are used for screening. Petroleum exclusion is a configurable project choice, not a course rule.')
    story.append(table([['Output','Count / meaning'],['Manufacturing candidates','2,333 reference points, not image detections'],['Ontario candidates','1,107'],['Quebec candidates','557'],['Ontario chemical-sector selection','186'],['Toronto-Hamilton pilot','30 candidates selected across available sectors']],[205,263]))
    sub('Time and coverage')
    add('This application loads one reporting year, 2024. It has no imported multi-year inventory, year slider or live factory-monitoring feed. NPRI publishes historical annual data from 1993 onward, but those years are not part of this implementation. [7]')
    add('NPRI is a reporting inventory, not a complete factory census. A point does not establish a building boundary, current operation, or a quantitative size definition of a major factory. An absent annual report would not by itself prove closure. The pilot list is an acquisition sample, not training ground truth.')
    sub('Reproducibility and attribution')
    add('The raw JSON, source URL, retrieval timestamp, configuration, audit and derived CSV/GeoJSON are retained. Facility data are attributed under the Open Government Licence - Canada. Sentinel imagery follows Copernicus terms; basemap attribution names OpenStreetMap contributors. [1,2]')
    new()

    title('2. Python tool and explainable AI')
    add('The final entry point is final_app.py, authored in Python with Streamlit and Folium. Framework dependencies generate standard browser assets; the historical custom HTML/JavaScript dashboard is retained only for earlier progress checkpoints. Inventory queries use the same validated FactoryService as the earlier API. [4,5]')
    story.append(flow(['Colab +\nGoogle consent','GEE Sentinel-2\nRGB pixels','PyTorch model\nproposals','WGS84 boxes\n+ UI / export']))
    sub('Command assistant')
    add('A Python-trained TF-IDF nearest-centroid classifier recognizes eight intents from 67 example commands. It tokenizes a question, applies learned inverse-document-frequency weights, normalizes the vector and compares it with intent centroids using cosine similarity. Province/city/sector entities constrain an actual inventory query. Counts and summaries come from returned records, not generated text.')
    add('Supported tasks include filtering, counting, summarizing, selected-record details, help, reset and imagery/status guidance. An explicit bounded command routes image analysis to the separate vision pipeline. The assistant is not an LLM; unsupported questions receive a scope/help response. Similarity is not a calibrated probability.')
    sub('Imagery and vision model')
    story.append(table([['Setting','Implemented choice'],['Collection / period','COPERNICUS/S2_SR_HARMONIZED; June 1 to September 1, 2024 (exclusive end)'],['Image preparation','SCL cloud/shadow/snow masking; seasonal median; B4/B3/B2 RGB'],['Sampling / geometry','Native 10 m RGB; north-up EPSG:4326 raster with exact recorded bounds'],['Model','IDEA-Research/grounding-dino-tiny, pinned revision; safe-tensor weights'],['Prompt / threshold','a factory building. an industrial building.; score 0.25 by default'],['Area / quality guards','Maximum 5 km per side; reject >20% masked pixels; flag boxes covering >60% of raster']],[132,336]))
    add('Pixel edges are converted to longitude/latitude polygons using the recorded north-up extent. Duplicates are suppressed and boxes clipped to the raster. Inventory points never become guessed detection rectangles. No provider AI API key is needed; model weights download at runtime. [2,3]','SmallText')
    new()

    title('3. Software verification and user cases')
    add('The actual December 7 Colab run installed Streamlit 1.68.0, Folium 0.20.0, PyTorch 2.14.1+cpu and Transformers 4.57.6. GEE authentication and a real read request succeeded. The website opened through Colab\'s authenticated port proxy in a separate tab, without a public tunnel. Normal origin/XSRF protections were retained. [4,8]')
    add('<b>53 software tests passed in actual Colab.</b> They cover data integrity, validated filters, exports, ZIP loading, intent behavior, coordinate conversion, bounded vision jobs and error handling. Streamlit AppTest also exercises filtering, empty results and explicit recorded replay. Browser checks supplement these tests; fixtures do not establish detector accuracy. [4]')
    story.append(table([['Inventory case','Expected','Observed'],['National selection','2,333','2,333'],['Ontario','1,107','1,107'],['Ontario + Chemicals','186','186'],['Toronto-Hamilton pilot','30','30'],['Nonexistent facility search','0','0']],[310,79,79]))
    sub('Browser tasks exercised')
    add('The Python UI was used to filter Ontario, ask the assistant for pilot counts, draw/apply a small rectangle, summarize its one-record selection, export a one-row CSV containing NPRI 109, switch to the table, replay the Toronto case and inspect provenance/quality warnings. The Colab UI\'s live Analyze selected area action also completed actual GEE retrieval and PyTorch inference.')
    sub('Threshold sensitivity on saved actual pixels')
    story.append(table([['Hamilton raster, same pixels','Threshold','Proposals','Scene-spanning'],['Fresh local model execution','0.25','1','1'],['Fresh local model execution','0.50','0','0']],[228,70,75,95]))
    add('These two runs use the saved November 23 GEE image, whose SHA-256 matches its retained provenance. They are new inference on saved pixels, not fresh GEE acquisitions. Raising the threshold removes the proposal but does not show that the scene lacks a factory or that precision improved.')
    add('A branch-based ZIP download initially returned stale bytes and was rejected by the hash check. The notebook was corrected to an immutable commit URL. An embedded upload picker stalled under automation; the verified public download is the primary setup path, with manual ZIP upload available as a fallback.','SmallText')
    new()

    title('4. Three actual satellite case studies')
    add('Pilot indices 0, 10 and 20 were fixed before inference. On December 7 each case retrieved real summer-2024 GEE pixels and ran the same pretrained model at threshold 0.25. All outputs were retained, including poor results. These are feasibility/error-analysis cases, not a labelled accuracy benchmark.')
    story.append(table([['Pilot / city','Scenes','Raster / valid','Proposals','Flags'],*[ [str(c['facility_id'])+' / '+c['city'],c['provenance']['scene_count'],'200 x 200 / 100%',c['proposal_count'],c['scene_spanning_boxes']] for c in CASES['cases']]],[157,47,120,70,74]))
    story.append(Spacer(1,8))
    for case in CASES['cases']:
        folder=ROOT/'results/final_live_cases'/case['folder']
        result=json.loads((folder/'proposals.geojson').read_text())
        score=result['features'][0]['properties']['score'] if result['features'] else None
        fraction=result['features'][0]['properties']['image_fraction'] if result['features'] else 0
        row=Table([[image(folder/'source.png',110),image(folder/'annotated.png',110),p(f"<b>NPRI {case['facility_id']} - {case['city']}</b><br/>Source (left), model output (centre).<br/>Score: {score:.3f}; box covers {fraction:.1%} of raster.<br/>Execution: {case['elapsed_seconds']:.1f} s, including retrieval and any lazy model load.<br/><b>Outcome: scene-spanning localization failure.</b>",'SmallText')]],colWidths=[118,118,232])
        row.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),10)]));story.append(row)
    add('The boxes cover roads and multiple buildings rather than isolating a specific factory. All three exceed the 60% scene-spanning guard. This supports a conclusion of poor localization in these cases; it does not support factory precision/recall/AP, because independently reviewed reference boxes are absent. Source hashes, timestamps, bounds and raw proposal files are retained.','SmallText')
    new()

    title('5. User manual')
    steps=[('Start the tool','Open Final_Delivery.ipynb in Colab. Run sections in order: external ZIP, dependencies, pipeline/tests, Google consent, cases and website launch. Click the new-tab link and keep the runtime connected.'),
        ('Filter and inspect','Use province, sector, search and pilot controls or quick buttons. Filters combine. Clear all filters restores Canada. Map and Table show the same query; CSV and GeoJSON export the current selection.'),
        ('Choose an analysis target','Select a pilot facility, independently of inventory filters. Alternatively draw a rectangle and click Use drawn box. An applied box takes precedence and is limited to 5 km per side.'),
        ('Run and interpret AI','Click Analyze selected area. Review the actual source image, annotated image, model proposals, quality warnings and provenance. Adjust the score threshold before a new run; it is not an accuracy control.'),
        ('Use the assistant','Try Show factories in Ontario, How many pilot sites are there?, Summarize the current selection, Tell me about the selected facility, Clear all filters, or Analyze selected area.'),
        ('Retain evidence','Download filtered inventory and image-evidence ZIPs. The notebook also exports its three live cases. Runtime files disappear when Colab expires. Recorded replay is explicitly not new inference.')]
    for name,body in steps:add('<b>'+name+'.</b> '+body)
    sub('Recovery guide')
    story.append(table([['Symptom','Action'],['Old ZIP / hash mismatch','Use the matching notebook and immutable final-release ZIP. Retry download or upload the ZIP manually.'],['Google/project failure','Complete the notebook consent step and use an authorized, registered project. A project ID is not an API key.'],['Slow first analysis','Allow the pretrained-weight download and CPU execution to finish. Check the runtime and internet.'],['Zero or oversized proposals','Retain the result. Zero is valid; oversized boxes require review and are not confirmed factories.'],['Disconnected website','Reconnect Colab, initialize GEE and relaunch. The old proxy URL is temporary.']],[134,334]))
    add('Internet is needed for map tiles, initial dependency/weight downloads and GEE. If the basemap fails, the table/exports remain useful. No time slider is supplied because the implementation has no historical inventory series.','SmallText')
    new()

    title('6. Maintenance map and handoff')
    add('The project maintainer controls releases. The TA/instructor reviews target definitions and any future shared-dashboard integration. No automatic update schedule, external account access or maintenance commitment is configured.')
    story.append(flow(['Raw snapshot\n+ provenance','Pipeline /\nconfig','Tests + cases\n+ review','ZIP + pinned\nrelease / Colab']))
    story.append(table([['Component / trigger','Maintenance action and release check'],['Inventory: deliberate new year','Keep the old snapshot. Check field/schema changes, coordinates, duplicates, NAICS anomalies and exclusions. Reconcile audit counts; do not infer closures from missing reports.'],['Imagery: new area or period','Record collection, dates, CRS, bbox, dimensions, masks and hash. Inspect visibility at the chosen resolution. Resampling does not create building detail.'],['Assistant: new commands','Review examples, retrain the Python intent model and check a separate held-out command set, ambiguity and unknown requests.'],['Detector: new prompt/weights','Pin revision and review licence. Re-run all fixed cases. Obtain independent labels before claiming accuracy or fine-tuning. Keep sites geographically separated across splits.'],['Dependencies / UI changes','Use a fresh Colab runtime, run the full suite and browser tasks, and inspect drawing, exports, empty results and explicit live/replay labels.'],['Credentials / runtime','Authenticate per session. Keep tokens out of code and evidence. Bind the server to loopback and use the authenticated Colab proxy.']],[140,328]))
    sub('Release and rollback')
    add('Package with tools/package_backend.py. Upload the ZIP, record its immutable class-repository commit in colab/release.json, then build the notebook with tools/build_final_notebook.py. The notebook records the ZIP hash. Upload notebook, source, evidence and documents only within students/aarya_joshi/. Verify file hashes after upload.')
    add('If a release fails, use the prior known-good commit and its matching notebook/ZIP. Preserve failing evidence. Updating a ZIP requires a new pinned release; do not silently replace the bytes used by an existing notebook. The historical hosted snapshot does not run the final Python/GEE tool.')
    new()

    title('7. Limits, next research steps and references')
    add('The delivered application supports exploration and reproducible feasibility testing. It does not establish reliable automatic factory detection. All three new image cases fail the scene-spanning quality check. No image-label dataset, Canadian-factory fine-tuning, held-out detection accuracy or calibrated probability has been produced.')
    add('Further research should first agree on the definition of a major factory and whether a target is one building or a complex. Review imagery at suitable resolution; collect verified positive and negative annotations; separate physical sites geographically across training, validation and test sets; fine-tune; then evaluate precision, recall and AP on untouched labels. The 30-site acquisition pilot is not evidence of sufficient training sample size.')
    add('The class repository contains the submission. This is not a claim that a separate shared dashboard has been integrated. The primary deployed session is the Colab-launched Python website; its proxy expires with the runtime. The data are a fixed 2024 snapshot, not current-operation or historical-change evidence.')
    sub('References')
    refs=[('1','Environment and Climate Change Canada. Location of 2024 NPRI facilities. Saved source retrieved October 19, 2026.','https://maps-cartes.ec.gc.ca/arcgis/rest/services/STB_DGST/NPRI/MapServer/0'),
          ('2','Google Earth Engine Data Catalog. Harmonized Sentinel-2 MSI Level-2A surface reflectance; Copernicus/ESA.','https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED'),
          ('3','IDEA Research. Grounding DINO Tiny model card. Implementation pins revision a2bb814dd30d776dcf7e30523b00659f4f141c71.','https://huggingface.co/IDEA-Research/grounding-dino-tiny'),
          ('4','Streamlit. App testing and Python application documentation.','https://docs.streamlit.io/develop/api-reference/app-testing'),
          ('5','Aarya Joshi. Canada Factory Mapper source, notebooks, evidence and progress history.','https://github.com/AdityaR28/OSS4008A---Introduction-to-Remote-Sensing-and-Applications/tree/main/students/aarya_joshi'),
          ('6','Course TA. OSS4008A Final Delivery: December 7. Supplied two-page brief; read together with the original Projects and Presentations course brief.',''),
          ('7','ECCC. Bulk NPRI data files for all years, including facility locations. Historical source availability is not historical coverage in this app.','https://open.canada.ca/data/dataset/40e01423-7728-429c-ac9d-2954385ccdfb'),
          ('8','Google Earth Engine. Authentication and initialization in Python/Colab.','https://developers.google.com/earth-engine/guides/auth')]
    for number,text,url in refs:
        add(f'[{number}] '+escape(text)+(f' <link href="{url}" color="#087F78">Source</link>.' if url else ''),'SmallText')
    add('Prepared with AI assistance. Software tests and illustrative cases are described at their actual scope; no earlier progress dates, annotations or performance results are invented.','SmallText')
    SimpleDocTemplate(str(OUT/'Final_Report.pdf'),pagesize=letter,leftMargin=72,rightMargin=72,topMargin=54,bottomMargin=58,
                      title='Canada Factory Mapper - Final Report',author='Aarya Joshi').build(story,onFirstPage=page_footer,onLaterPages=page_footer)


def poster_text(c,text,x,y,w,size=17,color=INK,bold=False,leading=None):
    style=ParagraphStyle('Poster',fontName='Helvetica-Bold' if bold else 'Helvetica',fontSize=size,
                         leading=leading or size*1.25,textColor=color,spaceAfter=0)
    para=Paragraph(text,style);_,h=para.wrap(w,1000);para.drawOn(c,x,y-h);return y-h


def build_poster():
    W,H=1440,810
    c=canvas.Canvas(str(OUT/'Digital_Poster.pdf'),pagesize=(W,H))
    c.setTitle('Canada Factory Mapper - Digital Poster');c.setAuthor('Aarya Joshi')
    c.setFillColor(colors.white);c.rect(0,0,W,H,fill=1,stroke=0)
    c.setFillColor(INK);c.rect(0,H-142,W,142,fill=1,stroke=0)
    poster_text(c,'CANADA FACTORY MAPPER',38,H-24,1340,43,colors.white,True)
    poster_text(c,'From facility records to satellite-model proposals',40,H-79,1320,24,colors.HexColor('#BFE8DF'))
    poster_text(c,'Aarya Joshi  /  OSS4008A  /  Final delivery  /  December 7, 2026',40,H-115,1320,15,colors.white)
    left,mid,right=38,358,1088
    # Left column: research question, data and reproducible pipeline.
    y=H-164
    y=poster_text(c,'QUESTION & DATA',left,y,290,19,TEAL,True)-12
    y=poster_text(c,'Where are manufacturing candidates, and can a pretrained model localize factories in Sentinel-2 imagery?',left,y,285,18)-20
    for value,label in [('2,333','NPRI 2024 candidates'),('30','Toronto-Hamilton pilot sites'),('53','Software tests passed in Colab')]:
        y=poster_text(c,value,left,y,285,34,INK,True)
        y=poster_text(c,label,left,y-4,285,16,GRAY)-17
    y=poster_text(c,'PYTHON WORKFLOW',left,y,285,17,TEAL,True)-10
    y=poster_text(c,'NPRI snapshot<br/>Validate and screen<br/>Map, filters and exports<br/>GEE Sentinel-2 pixels<br/>PyTorch proposals and review',left,y,285,17,leading=25)-12
    poster_text(c,'Fixed 2024 inventory. No imported history or live factory monitoring.',left,y,285,14,GRAY)
    # Centre: real application screenshot and the principal result.
    y=H-164
    y=poster_text(c,'ONE PYTHON WEB TOOL',mid,y,690,19,TEAL,True)-12
    shot=ROOT/'docs/final_screenshots/map_assistant.jpg'
    if shot.exists():
        iw,ih=PILImage.open(shot).size;h=690*ih/iw
        c.drawImage(str(shot),mid,y-h,width=690,height=h,preserveAspectRatio=True,mask='auto');y-=h+9
    # The result panel provides the interpretation without a crowded figure caption.
    c.setFillColor(PALE);c.roundRect(mid,62,690,148,9,fill=1,stroke=0)
    poster_text(c,'RESULT',mid+17,193,650,16,TEAL,True)
    poster_text(c,'Working software pipeline.<br/>Unreliable zero-shot factory localization.',mid+17,168,650,24,INK,True)
    poster_text(c,'All 3 new cases returned scene-spanning boxes. They are retained as failures, not presented as detected factories.',mid+17,104,650,16,GRAY)
    # Right: case image, controls and clear limitations.
    y=H-164
    y=poster_text(c,'ACTUAL IMAGE CASES',right,y,312,19,TEAL,True)-12
    for case in CASES['cases']:
        path=ROOT/'results/final_live_cases'/case['folder']/'annotated.png'
        c.drawImage(str(path),right,y-100,width=100,height=100,mask='auto')
        poster_text(c,case['city'],right+113,y-3,194,18,INK,True)
        poster_text(c,f"NPRI {case['facility_id']}<br/>{case['provenance']['scene_count']} scenes; 10 m RGB<br/>1 proposal; 1 quality flag",right+113,y-30,194,14,GRAY)
        y-=119
    y=poster_text(c,'WHAT USERS CAN DO',right,y-2,312,16,TEAL,True)-9
    y=poster_text(c,'Filter, inspect and export records.<br/>Ask supported map questions.<br/>Run bounded image analysis.<br/>Download provenance and proposals.',right,y,312,15)-13
    poster_text(c,'No reviewed factory labels, fine-tuning or independent detection accuracy. Scores are not probabilities.',right,y,312,14,GRAY)
    # Footer: data attribution and a usable source QR code.
    c.setStrokeColor(colors.HexColor('#D6E4DE'));c.line(38,43,1402,43)
    poster_text(c,'Sources: ECCC NPRI 2024; Copernicus Sentinel-2 via GEE; IDEA-Research Grounding DINO. Basemap: OpenStreetMap.',38,30,1260,10,GRAY)
    qr=QrCodeWidget(REPO);bounds=qr.getBounds();d=Drawing(50,50,transform=[50/(bounds[2]-bounds[0]),0,0,50/(bounds[3]-bounds[1]),0,0]);d.add(qr)
    renderPDF.draw(d,c,1350,48)
    c.linkURL(REPO,(1346,45,1405,105),relative=0,thickness=0)
    c.showPage();c.save()


def build_presentation_notes():
    story=[p('Canada Factory Mapper: Presentation Notes','ReportTitle'),
           p('Aarya Joshi - December 7, 2026','SmallText')]
    notes=[('Opening, 30 seconds','I built a Python web tool for exploring manufacturing candidates in Canada and assessing satellite-model proposals. The final interface runs from Colab in its own browser tab.'),
           ('Data and filters, 90 seconds','Show All Canada: 2,333 candidates; Ontario: 1,107; Ontario Chemicals: 186; pilot: 30. The data come from ECCC NPRI 2024. These are reference points, not factories found by AI. Show table and an export.'),
           ('Assistant, 45 seconds','Ask Show factories in Ontario or Summarize the current selection. Explain TF-IDF nearest-centroid intent classification in Python: match a supported task, extract a place/sector, query real records. It is not an LLM.'),
           ('Satellite workflow, 2 minutes','Select a pilot or draw/apply a small box; run Analyze selected area. GEE supplies Sentinel-2 RGB pixels; PyTorch Grounding DINO proposes image boxes; the app converts them to geographic polygons. Show provenance, source image, warning and evidence download.'),
           ('Case studies and tests, 1 minute','53 software tests passed in Colab. Three fixed new image cases all ran but returned scene-spanning boxes. Use report page 5 or the saved-case selector to show all three. These are localization failures, not verified factory detections.'),
           ('Close, 30 seconds','The tool, source, notebook, case evidence, manual, maintenance map, report and digital poster are delivered. Next scientific steps are reviewed labels, suitable imagery, fine-tuning and independent evaluation. Leave time for questions.')]
    for title,body in notes:story.append(p('<b>'+title+'.</b> '+body))
    story.append(p('Answers to keep ready','Sub'))
    story.append(p('Why no time slider? The app contains one reporting-year snapshot, not a historical series. Did you train the vision model? No; the integrated weights are pretrained. Is 0.44 a 44% chance of a factory? No; it is an uncalibrated model score. Where is GEE? It supplies the analysis imagery; the background map is OpenStreetMap. What is the project key? A Cloud project ID, not an API key.','SmallText'))
    story.append(p('Keep Colab connected. Use the already-open final website. Recorded cases are explicitly replay, not fresh inference. Do not rerun every cell immediately before presenting unless the runtime has disconnected.','SmallText'))
    SimpleDocTemplate(str(OUT/'Presentation_Notes.pdf'),pagesize=letter,leftMargin=72,rightMargin=72,topMargin=54,bottomMargin=58,
                      title='Canada Factory Mapper - Presentation Notes',author='Aarya Joshi').build(story,onFirstPage=page_footer,onLaterPages=page_footer)


if __name__=='__main__':
    build_report();build_poster();build_presentation_notes()
    print(OUT/'Final_Report.pdf');print(OUT/'Digital_Poster.pdf')
