"""Reproduce the delivery evidence and generate the report in Google Colab.

Existing labels and archived predictions are read-only inputs. No pending review
or external integration is silently converted into a passed requirement.
"""
import csv
import hashlib
import io
import json
import math
import platform
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

APP_URL = 'https://canada-ships-ports.streamlit.app/'
STUDENT = 'Oritse-Tsegbemi Eyito'
CHECKPOINT_SHA = 'aa57b80886d48b592209a09e65cbd6b1b657585add4d7dd11f76867268201721'


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def audit_archive(project, stem):
    """Check export agreement, grid geometry, scores and acquisition provenance."""
    from PIL import Image
    root = Path(project) / 'results'
    meta = read_json(root / (stem + '.json'))
    collection = read_json(root / (stem + '.geojson'))
    features = collection['features']
    with (root / (stem + '.csv')).open(encoding='utf-8', newline='') as handle:
        table = list(csv.DictReader(handle))
    assert collection['type'] == 'FeatureCollection'
    assert len(features) == len(table) == meta['detection_count'], 'Export counts disagree'
    width, height = Image.open(root / (stem + '.png')).size
    assert (width, height) == (meta['raster_width'], meta['raster_height'])
    assert len(meta['raster_transform']) == 6 and meta['pixel_size_m'] == 10
    datetime.fromisoformat(meta['acquired_utc'])
    assert meta['collection'] == 'COPERNICUS/S2_HARMONIZED'
    for feature, row in zip(features, table):
        props = feature['properties']
        assert props['image_id'] == row['image_id'] == meta['image_id']
        assert props['acquired_utc'] == row['acquired_utc'] == meta['acquired_utc']
        score = float(props['confidence'])
        assert math.isfinite(score) and meta['threshold'] <= score <= 1
        assert abs(score - float(row['confidence'])) < 1e-8
        ring = feature['geometry']['coordinates'][0]
        assert ring[0] == ring[-1] and len(ring) == 5
        assert all(-180 <= x <= 180 and -90 <= y <= 90 for x, y in ring)
        x1, y1, x2, y2 = props['pixel_box_xyxy']
        assert 0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height
        assert abs(sum(p[0] for p in ring[:-1]) / 4 - float(row['longitude'])) < 1e-8
        assert abs(sum(p[1] for p in ring[:-1]) / 4 - float(row['latitude'])) < 1e-8
    return dict(stem=stem, predictions=len(features), acquired_utc=meta['acquired_utc'],
                threshold=meta['threshold'], source_scene=meta['image_id'],
                clear_pixel_fraction=meta.get('clear_pixel_fraction'),
                status='four archived export types agree', accuracy_measured=False)


def reproduce_pilot(project, model, device):
    """Rerun the existing pilot without revising labels, model or threshold."""
    import numpy as np
    from PIL import Image
    from canadian_pilot import score_boxes
    from ship_map import detect_raster
    root = Path(project)
    folder = root / 'data/canadian_pilot'
    scene = read_json(folder / 'english_bay_pilot_scene.json')
    original = read_json(root / 'results/english_bay_pilot_metrics.json')
    image = folder / 'english_bay_pilot.png'
    annotation = folder / 'english_bay_pilot.json'
    before = digest(annotation)
    assert digest(image) == original['image_sha256']
    assert before == original['labels_sha256']
    label = read_json(annotation)
    rgb = np.array(Image.open(image).convert('RGB'))
    valid = np.array(Image.open(folder / 'english_bay_pilot_mask.png').convert('L')) > 0
    boxes, scores = detect_raster(model, device, rgb, valid, original['score_threshold'])
    targets = [shape['points'][0] + shape['points'][1] for shape in label['shapes']]
    outcome = score_boxes(boxes.tolist(), scores.tolist(), targets, original['iou_threshold'])
    assert digest(annotation) == before
    for key in ['true_positives', 'false_positives', 'false_negatives']:
        assert outcome[key] == original[key], f'Pilot reproduction changed: {key}'
    return dict(**outcome, scene=scene['image_id'], reference_boxes=len(targets),
                score_threshold=original['score_threshold'], iou_threshold=original['iou_threshold'],
                labels_sha256=before, image_sha256=digest(image),
                scope='Reproduction of one exploratory visual-reference scene; independent review pending',
                independent_accuracy=False)


def run_checks(project):
    import importlib
    root = Path(project)
    sys.path.insert(0, str(root / 'code'))
    suite = unittest.TestSuite()
    for module in ['test_canada_dashboard', 'test_public_dashboard', 'test_delivery_assessment']:
        loaded=importlib.import_module(module)
        loaded=importlib.reload(loaded)
        suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(loaded))
    log = io.StringIO()
    result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    (root / 'results/delivery_test_log.txt').write_text(log.getvalue(), encoding='utf-8')
    print(log.getvalue())
    if not result.wasSuccessful():
        raise RuntimeError('Delivery checks failed. Read results/delivery_test_log.txt.')
    return dict(run=result.testsRun, failures=len(result.failures), errors=len(result.errors),
                environment='Google Colab', generated_utc=datetime.now(timezone.utc).isoformat())


def generate_report(project, evidence):
    """Generate a readable report, poster and blind review packet from evidence."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.pagesizes import A4, A3, landscape
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Image,
                                   PageBreak, Table, TableStyle, KeepTogether)
    from PIL import Image as PILImage
    root = Path(project)
    output = root / 'results'
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='Lead', parent=styles['Normal'], fontSize=12, leading=17,
                              textColor=colors.HexColor('#254c5c'), spaceAfter=12))
    styles['Normal'].fontSize = 10
    styles['Normal'].leading = 14
    styles['Normal'].spaceAfter = 8
    styles['Heading1'].textColor = colors.HexColor('#126d79')
    def p(text, style='Normal'):
        return Paragraph(text, styles[style])
    def img(relative, max_width=460, max_height=300):
        path = root / relative
        width, height = PILImage.open(path).size
        factor = min(max_width / width, max_height / height)
        return Image(str(path), width * factor, height * factor)
    def table(rows, widths=None):
        item = Table([[x if hasattr(x,'wrap') else p(str(x)) for x in row] for row in rows], colWidths=widths, hAlign='LEFT')
        item.setStyle(TableStyle([('BACKGROUND', (0,0), (-1,0), colors.HexColor('#e1eff0')),
                                  ('VALIGN',(0,0),(-1,-1),'TOP'),
                                  ('LINEBELOW',(0,0),(-1,0),.7,colors.HexColor('#126d79')),
                                  ('BOTTOMPADDING',(0,0),(-1,-1),7)]))
        return item
    def footer(canvas, document):
        canvas.setFont('Helvetica',8)
        canvas.setFillColor(colors.HexColor('#52717c'))
        canvas.drawString(42,25,'OSS4008A | Ships and Ports | '+STUDENT)
        canvas.drawRightString(document.pagesize[0]-42,25,str(document.page))
    benchmark = evidence['source_benchmark']
    pilot = evidence['english_bay_reproduction']
    stories = []
    stories += [p('Ships and Ports in Canada','Title'),p('Delivery assessment - December 7, 2026','Lead'),
        p(STUDENT+' | OSS4008A'),p('Evidence prepared '+evidence['generated_utc'][:10]+'.'),
        p('A reproducible Python research prototype connects a trained vessel detector to Sentinel-2 imagery, national facility references, an interactive map, and a free-model assistant. The public application runs without visitor credentials or notebook execution.','Lead'),
        p('<link href="'+APP_URL+'">Open the public dashboard</link>'),
        table([['Product','Established result'],['Public application','Saved examples, national filters, map selection, downloads, and AI assistance.'],
               ['Hosted live tests','Halifax: 6 predictions. Vancouver: 20 predictions. Verified November 29.'],
               ['Accuracy evidence','Held-out source benchmark plus one exploratory Canadian visual-reference pilot.'],
               ['Outstanding decisions','Independent Canadian review and the shared class host connection.']],[130,340]),
        p('Research scope','Heading1'),p('Ship boxes are model predictions. Port and marina markers are published facility records, not detected port boundaries. This project does not identify vessel names, ownership, speed, or operational status. Its national reference layer is not an exhaustive vessel inventory.'),PageBreak()]
    stories += [p('1. Data, model and reproducibility','Heading1'),
        p('Training uses the SEN2MS Vessel Bounding Boxes dataset (Earle and Seto, DOI 10.5281/zenodo.15571607; CC BY 4.0). The prepared source split contains 1,430 training, 544 validation, and 399 test images, with 935, 320, and 89 ship boxes respectively. Source MGRS tiles are grouped before splitting; exact RGB duplicates are removed. These source data are separate from Canadian transfer checks.'),
        p('A Faster R-CNN detector uses a ResNet18 feature pyramid with small-object anchors. It was trained for twenty epochs; validation AP50 selected the preserved checkpoint. Balancing selected 1,028 training images from the prepared training partition. The subsequent four-epoch hard-negative experiment did not improve validation performance, so the preserved checkpoint remains deployed. The deployment threshold of 0.55 is an interactive demonstration choice, not a threshold optimized on an independent Canadian test set.'),
        p('The checkpoint is downloaded only when needed and verified by SHA-256: '+CHECKPOINT_SHA+'. The assessment reads its embedded metrics. Source benchmark scores below are preserved measurements, not a new test-set rerun.'),
        p('Imagery and facility references','Heading2'),
        p('Earth Engine COPERNICUS/S2_HARMONIZED provides Level-1C RGB at 10 m to match the training domain. The pipeline uses one dated observation, not a multi-date composite; it screens scene coverage, matching pixel-cloud probability, and clear-pixel fraction. Bounds are limited to 16 square kilometres and 6 km per side. The geographic envelope includes border waters and is not an exact political-boundary test.'),
        p('Statistics Canada ODI v2 provides 1,395 facility records; a separately sourced Yukon park dock yields 1,396 references across 13 provinces and territories. Derived map points are display anchors, not port boundaries. Both government sources retain their own attribution and coverage limitations.'),
        p('Reproduce in Colab','Heading2'),
        p('Run code/05_delivery_assessment.ipynb. It downloads a pinned, verified snapshot, runs regression and export checks, loads the checkpoint, reproduces the existing pilot, and rebuilds these delivery outputs. It requires no API key for saved evidence. Notebook 02 retains training; Notebook 03 retains the original Colab map; Notebook 04 develops the public app.'),PageBreak()]
    metric_rows=[['Held-out source benchmark','Value'],['Test images / ship boxes',f"{benchmark['images']} / {benchmark['ground_truth_boxes']}"],
        ['AP50',f"{benchmark['ap_50']:.4f}"],['AP50:95',f"{benchmark['ap_50_95']:.4f}"],
        ['Precision / recall at score 0.30',f"{benchmark['precision_at_threshold']:.4f} / {benchmark['recall_at_threshold']:.4f}"],
        ['TP / FP / FN',f"{benchmark['true_positives']} / {benchmark['false_positives']} / {benchmark['false_negatives']}"]]
    stories += [p('2. Accuracy and interpretation','Heading1'),table(metric_rows,[290,180]),Spacer(1,12),
        p('The source benchmark shows modest detection quality. AP50 is an average-precision metric, not an overall percentage of correct ships. Small objects, sparse positives, false alarms on port structures, geographic transfer and radiometric differences remain important limitations. A model confidence of 0.90 is not established as a calibrated 90% probability.'),
        p('English Bay exploratory pilot','Heading2'),
        p(f"The fixed scene has {pilot['reference_boxes']} visual reference boxes. Reproduction at score 0.55 and IoU 0.50 yielded {pilot['true_positives']} matches, {pilot['false_positives']} unmatched predictions, and {pilot['false_negatives']} missed reference boxes: precision {pilot['precision']:.2f}, recall {pilot['recall']:.2f}, F1 {2*pilot['precision']*pilot['recall']/(pilot['precision']+pilot['recall']):.2f}. The labels were produced by a single assistant visual review and have not received an independent human check or AIS corroboration. This is exploratory evidence, not national accuracy."),
        img('results/english_bay_pilot_comparison.png',max_height=245),
        p('Figure 1. Preserved English Bay comparison. Refer to the original pilot metadata for scene, label, image and model hashes.'),PageBreak()]
    stories += [p('3. Canadian case studies','Heading1')]
    for title,stem,description in [
        ('Halifax Harbour - Atlantic','ships_2025-07-26_ccc66456ac88','The July 26, 2025 observation produced six predictions at score 0.55. The hosted request retrieved a native 280 by 281 pixel grid, with nearly all pixels passing the configured cloud screen. The November 29 live run recorded 5.36 seconds for imagery retrieval and 0.96 seconds for inference. These are one-run stage timings, not an end-to-end latency guarantee.'),
        ('Vancouver Harbour - Pacific','ships_2025-08-12_f33c2c479429','The August 12, 2025 observation produced twenty predictions at score 0.55. The previous Colab rehearsal rejected an earlier candidate because it covered less than 98% of the requested area, then selected a usable observation. Both the Colab rehearsal and the November 29 hosted run produced twenty predictions. Port structures and docked vessels need visual inspection; the count has no independently checked reference total.')]:
        stories += [p(title,'Heading2'),p(description),img('results/'+stem+'.png',max_height=190),
                    p('Acquisition is the satellite observation date; a later runtime date records processing. PNG, CSV, GeoJSON and JSON exports agree on the displayed run.')]
    stories += [PageBreak(),p('4. Review case and failure analysis','Heading1'),
        p('Saint John - frozen review scene','Heading2'),
        p('A July 26, 2025 scene was frozen before model inference, with image and valid-mask hashes. The current LabelMe file has zero boxes and remains UNANNOTATED. Empty annotations are never treated as a confirmed negative. Bright clipped waterfront pixels make some objects difficult to interpret at 10 m. This assessment preserves the blind review scene and creates a separate coordinate review packet; it does not invent ground truth or score this case.'),
        img('data/canadian_pilot/saint_john_pilot.png',max_height=220),
        table([['Failure or uncertainty','Response'],['Small or ambiguous vessels','Exclude uncertain objects from claimed ground truth; use a documented review rule and independent check.'],
               ['Cloud / missing coverage','Reject unsuitable candidates and report why; adjust dates or area.'],
               ['False positives on land or docks','Inspect predicted boxes; retain confidence, source scene and limitations.'],
               ['Provider outage / quota','Keep saved examples and downloads available; do not substitute paid AI routes.'],
               ['Different requested and displayed settings','Exports retain the displayed acquisition and threshold; changing a selection does not retroactively rerun imagery.']],[160,310]),PageBreak()]
    stories += [p('5. Testing, UI and deployment','Heading1'),
        p(f"The fresh Colab assessment ran {evidence['checks']['run']} checks with zero failures and zero errors. Checks cover scene fallback, request constraints, review eligibility, provider errors, allowed chat actions, session isolation, export consistency and evaluation edge cases. The separate November 29 browser evidence verified hosted Halifax and Vancouver live runs and a live metadata download."),
        img('results/shared_dashboard_preview.jpg',max_height=260),
        p('The assistant uses only openrouter/free with the host key stored privately. Questions and the current result summary are sent to the provider; images are not sent. Allowed map actions are limited to saved-example selection and facility filtering. Visitors do not supply credentials. Free quotas can interrupt answers; Streamlit can sleep after inactivity and display a wake button.'),
        p('Shared class UI handoff','Heading2'),
        p('The course repository contains no supplied central host, and the student confirmed that no host URL or interface was provided. code/course_integration.json supplies the public entry URL, map-reload behavior and Python adapter contract. A host can open the project URL or call dashboard_adapter.create_project_view in its own Colab widget environment. Actual installation into the class host cannot be verified until its maintainer provides the interface.'),PageBreak()]
    stories += [p('User manual and AI explanation','Heading1'),
        p('Open and explore','Heading2'),
        p('Open the public dashboard in a browser tab. In Analyse, select Halifax or Vancouver to inspect a saved scene. Red boxes are ship candidates, and blue markers are published facility references. Read the acquisition date and confidence threshold with every result. Ports filters by province, facility type and name.'),
        p('Select dates and analyse','Heading2'),
        p('Select a small Canadian area using a preset, a facility or a drawn rectangle. Move both handles of the Acquisition date range slider; both dates are included. Set confidence and cloud limits and press Detect ships. This selects one usable observation in that interval. It does not track individual vessels through time. A successful request updates the map and exports together.'),
        p('Download and recover','Heading2'),
        p('Downloads provides the displayed PNG, CSV, GeoJSON and run JSON. If imagery or AI services fail, retain the saved scene and continue with its exports. The user manual gives coordinate limits and troubleshooting instructions.'),
        p('Explain the AI in plain language','Heading2'),
        p('The detector learned from satellite images containing labelled ship rectangles. A ResNet18 feature pyramid extracts image patterns at several scales. Faster R-CNN proposes candidate regions, then predicts a ship score and refines each rectangle. A confidence threshold controls which candidates are displayed. It can mistake docks, wakes or bright land objects for ships and miss small vessels.'),
        p('The chat assistant is a separate model. It receives the question and a summary of the displayed run. Its allowed map actions select a saved example or filter facility references. It does not examine satellite pixels.'),
        PageBreak()]
    stories += [p('6. Delivery, maintenance and next evaluation','Heading1'),
        p('Demonstration sequence','Heading2'),p('Open the public link; wake it if necessary. Show Halifax, then Vancouver. Inspect a red box and its acquisition date. Filter the national references to Yukon and explain the single supplementary dock. Ask the assistant for the displayed count and date. Run a small live request, then export its table and metadata. If a provider is unavailable, use the archived examples and explain the recorded live evidence. Detailed timing and fallback steps are in code/demo_runbook.md.'),
        p('Maintenance plan','Heading2'),p('Before demonstrations, check the public link and saved exports. Review free provider limits and rotate host secrets when necessary. Never commit secrets. Update source data only with provenance and schema checks; retain snapshot hashes. Test dependency or model changes in Colab before copying reviewed app changes into the deployment repository. Keep the existing checkpoint until a validation-selected replacement is demonstrably better. Record changes weekly in the assigned README. The separate maintenance roadmap provides the improvement sequence.'),
        p('Remaining evaluation and external dependencies','Heading2'),p('Obtain an independent review of English Bay and Saint John using the blind packet, preserve the review history, and acquire additional regions and seasons before claiming Canadian generalization. Freeze geography and scene groups before training; use validation to choose thresholds and reserve untouched test scenes. Aerial imagery needs a separate compatible model. Ask the instructor whether reference-based port mapping satisfies the port scope and where the project button belongs in the class host. No supplied template or central-host connection has been assumed.'),
        p('Licence notice','Heading2'),p('The instructor retains the final project-licence decision. Training data, government records, satellite imagery, basemaps and software retain their respective source terms and attribution. code/license_notice.md records those sources; this report does not assign a new project-wide licence.'),
        p('References','Heading2')]
    for line in ['Course project brief, Projects and Presentations, phases I-IV and delivery milestone.',
        'Earle and Seto, SEN2MS Vessel Bounding Boxes: https://doi.org/10.5281/zenodo.15571607',
        'Sentinel-2 L1C: https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_HARMONIZED',
        'Cloud probability: https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_CLOUD_PROBABILITY',
        'Statistics Canada ODI v2: https://www150.statcan.gc.ca/n1/pub/34-26-0003/342600032023001-eng.htm',
        'Yukon dock source: https://yukon.ca/en/outdoor-recreation-and-wildlife/camping/site/herschel-island-qikiqtaruk-territorial-park-campground',
        'OpenRouter free route: https://openrouter.ai/docs/guides/routing/routers/free-router',
        'Streamlit Community Cloud: https://docs.streamlit.io/deploy/streamlit-community-cloud']:
        stories.append(p(escape(line)))
    SimpleDocTemplate(str(output/'delivery_report.pdf'),pagesize=A4,rightMargin=42,leftMargin=42,
                      topMargin=36,bottomMargin=42,title='Ships and Ports - Delivery Assessment',author=STUDENT).build(stories,onFirstPage=footer,onLaterPages=footer)
    from reportlab.pdfgen import canvas
    poster=canvas.Canvas(str(output/'delivery_poster.pdf'),pagesize=landscape(A3))
    pw,ph=landscape(A3)
    poster.setTitle('Ships and Ports - Research Poster')
    poster.setAuthor(STUDENT)
    poster.setFillColor(colors.HexColor('#17323f'))
    poster.setFont('Helvetica-Bold',38)
    poster.drawString(42,ph-65,'Ships and Ports in Canada')
    poster.setFont('Helvetica',16)
    poster.drawString(44,ph-95,STUDENT+' | OSS4008A | December 7, 2026')
    poster.setStrokeColor(colors.HexColor('#126d79'))
    poster.line(42,ph-115,pw-42,ph-115)
    poster_body=ParagraphStyle('PosterBody',fontName='Helvetica',fontSize=15,leading=20,textColor=colors.HexColor('#17323f'))
    poster_heading=ParagraphStyle('PosterHeading',parent=poster_body,fontName='Helvetica-Bold',fontSize=22,leading=27,textColor=colors.HexColor('#126d79'))
    def block(text,x,top,width,style=poster_body):
        item=Paragraph(text,style)
        _,h=item.wrap(width,ph)
        item.drawOn(poster,x,top-h)
        return top-h-14
    gap=27
    cw=(pw-84-2*gap)/3
    xs=[42,42+cw+gap,42+2*(cw+gap)]
    top=ph-145
    y=block('Data and method',xs[0],top,cw,poster_heading)
    y=block('2,373 source images and 1,344 ship boxes. Geographic source splits; Faster R-CNN with a ResNet18 feature pyramid.',xs[0],y,cw)
    y=block('10 m Sentinel-2 imagery from Earth Engine. Select a small area and date range; inspect dated predictions.',xs[0],y,cw)
    y=block('1,396 published facility references across 13 provinces and territories. These markers are separate from ship detections.',xs[0],y,cw)
    y=block('Accuracy evidence',xs[0],y-8,cw,poster_heading)
    y=block(f"Source test AP50: <b>{benchmark['ap_50']:.4f}</b><br/>399 test images / 89 reference boxes.",xs[0],y,cw)
    y=block('English Bay exploratory pilot:<br/><b>6 matches / 4 unmatched predictions / 0 missed labels.</b><br/>Independent review pending.',xs[0],y,cw)
    for x,title,relative,caption in [
        (xs[1],'Halifax Harbour','results/ships_2025-07-26_ccc66456ac88.png','July 26, 2025<br/><b>6 predictions</b> at score 0.55'),
        (xs[2],'Vancouver Harbour','results/ships_2025-08-12_f33c2c479429.png','August 12, 2025<br/><b>20 predictions</b> at score 0.55')]:
        image_top=block(title,x,top,cw,poster_heading)
        figure=img(relative,max_width=cw,max_height=300)
        figure.drawOn(poster,x,image_top-figure.drawHeight)
        next_y=block(caption,x,image_top-figure.drawHeight-16,cw)
        block('Live hosted retrieval and inference verified November 29, 2026. Counts are model outputs, not checked vessel totals.',x,next_y,cw)
    baseline=165
    block('Public map + free-model assistant + PNG, CSV, GeoJSON and JSON exports',42,baseline,pw-84,poster_heading)
    block(APP_URL,42,baseline-42,pw-84)
    block('Limits: small objects, clouds, port structures and geographic transfer. No national accuracy claim. Next: independent labels and the supplied class-host connection.',42,baseline-76,pw-84)
    poster.setFont('Helvetica',9)
    poster.drawString(42,30,'Sources: Earle and Seto (10.5281/zenodo.15571607); Copernicus Sentinel-2; Statistics Canada ODI v2; Government of Yukon.')
    poster.drawString(42,16,'Source attribution retained. The instructor retains the final project-licence decision.')
    poster.save()
    roadmap=canvas.Canvas(str(output/'maintenance_roadmap.pdf'),pagesize=landscape(A4))
    rw,rh=landscape(A4)
    roadmap.setTitle('Ships and Ports - Maintenance Roadmap')
    roadmap.setAuthor(STUDENT)
    roadmap.setFillColor(colors.HexColor('#17323f'))
    roadmap.setFont('Helvetica-Bold',24)
    roadmap.drawString(32,rh-45,'Maintenance and improvement roadmap')
    roadmap_style=ParagraphStyle('Roadmap',fontName='Helvetica',fontSize=11,leading=15,textColor=colors.HexColor('#17323f'))
    lanes=[('Before each demo',['Wake app and check saved examples','Check imagery, free chat and exports','Use saved evidence when a provider fails']),
           ('Every reviewed change',['Reproduce the issue in Colab','Run Notebook 05 and inspect results','Publish reviewed files; update weekly log']),
           ('Next research and integration',['Independently review Canadian labels','Freeze new scenes and evaluation splits','Evaluate by region before model replacement','Connect the supplied class host; confirm licence'])]
    column=(rw-96)/3
    for index,(heading,nodes) in enumerate(lanes):
        x=32+index*(column+16)
        roadmap.setFillColor(colors.HexColor('#126d79'))
        roadmap.setFont('Helvetica-Bold',14)
        roadmap.drawString(x,rh-88,heading)
        for j,text in enumerate(nodes):
            y=rh-145-j*94
            roadmap.setFillColor(colors.HexColor('#e8f1f2'))
            roadmap.setStrokeColor(colors.HexColor('#126d79'))
            roadmap.roundRect(x,y-24,column,67,7,stroke=1,fill=1)
            paragraph=Paragraph(text,roadmap_style)
            _,h=paragraph.wrap(column-24,60)
            paragraph.drawOn(roadmap,x+12,y+24-h)
            if j<len(nodes)-1:
                middle=x+column/2
                roadmap.line(middle,y-24,middle,y-49)
                roadmap.line(middle,y-49,middle-4,y-43)
                roadmap.line(middle,y-49,middle+4,y-43)
    roadmap.setFont('Helvetica',9)
    roadmap.setFillColor(colors.HexColor('#52717c'))
    roadmap.drawString(32,25,'Editable source: code/maintenance_roadmap.mmd | Complete external checks before marking integration or independent validation done.')
    roadmap.save()
    review=[p('Saint John - blind annotation review','Title'),
            p('Use the clean frozen image before opening model predictions. Acquisition: July 26, 2025. Original grid: 326 by 323 pixels; coordinates start at the upper-left. Draw tight axis-aligned boxes around clearly resolvable hulls. Exclude docks, wakes, land and uncertain bright structures. Record ambiguities. This sheet is not a completed annotation.'),
            img('data/canadian_pilot/saint_john_pilot.png',max_width=490,max_height=490),
            p('Image SHA-256: '+digest(root/'data/canadian_pilot/saint_john_pilot.png')),
            p('Reviewer name: ____________________  Date: ____________________'),
            p('Candidate boxes (x1, y1, x2, y2) and notes: __________________________________________'),
            p('After review, enter boxes using the independent review controls in Notebook 05. A zero-box scene requires an explicit negative confirmation. Do not certify absence when the imagery is too ambiguous. Save checked labels before first inference; preserve the original and review history.'),
            PageBreak(),p('English Bay - independent visual review','Title'),
            p('Use this clean image without opening the existing pilot predictions or reference boxes. Acquisition: August 10, 2025. Original grid: 373 by 346 pixels. Review all visible hulls, including clipped edge objects, and record ambiguous objects separately. This sheet supplies no model-generated boxes.'),
            img('data/canadian_pilot/english_bay_pilot.png',max_width=490,max_height=490),
            p('Image SHA-256: '+digest(root/'data/canadian_pilot/english_bay_pilot.png')),
            p('Reviewer name: ____________________  Date: ____________________'),
            p('Candidate boxes (x1, y1, x2, y2) and notes: __________________________________________'),
            p('Notebook 05 saves this review into a separate blank copy. It does not overwrite the earlier exploratory labels. Check the blind-review confirmation only if it accurately describes the review. Scoring is disabled until checked labels have been saved.')]
    SimpleDocTemplate(str(output/'annotation_review_packet.pdf'),pagesize=A4,rightMargin=42,leftMargin=42,
                      topMargin=36,bottomMargin=42,title='Saint John - Annotation Review',author=STUDENT).build(review,onFirstPage=footer,onLaterPages=footer)


def build_delivery(project):
    import importlib.metadata
    import torch
    from public_backend import load_model, EXAMPLES
    from ship_backend import load_detector
    root = Path(project)
    (root/'results').mkdir(parents=True, exist_ok=True)
    before = {p: digest(p) for p in (root/'data/canadian_pilot').glob('*') if p.is_file()}
    checks = run_checks(root)
    model, device = load_model(root)
    checkpoint = root/'results/models/vessel_detector.pt'
    assert digest(checkpoint) == CHECKPOINT_SHA
    saved = torch.load(checkpoint, map_location='cpu', weights_only=True)
    pilot = reproduce_pilot(root, model, device)
    archive = {location:audit_archive(root, stem) for location,stem in EXAMPLES.items()}
    assert all(digest(p)==value for p,value in before.items()), 'A frozen review input changed'
    evidence = dict(generated_utc=datetime.now(timezone.utc).isoformat(),runtime='Google Colab',
                    python=platform.python_version(),checks=checks,source_benchmark=saved['metrics'],
                    checkpoint_sha256=CHECKPOINT_SHA,english_bay_reproduction=pilot,
                    archive_checks=archive,canadian_national_accuracy_measured=False,
                    independent_annotation_review='pending',class_host_integration='handoff prepared; external host not supplied',
                    packages={name:importlib.metadata.version(name) for name in ['torch','torchvision','streamlit','earthengine-api','rasterio','reportlab']})
    (root/'results/delivery_assessment.json').write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf-8')
    generate_report(root,evidence)
    return evidence


if __name__ == '__main__':
    project = Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]
    result = build_delivery(project)
    print('DELIVERY_ASSESSMENT_COMPLETE',json.dumps({'checks':result['checks'],'pilot':result['english_bay_reproduction'],'outputs':['delivery_report.pdf','delivery_poster.pdf','annotation_review_packet.pdf']}))
