"""Real pretrained PyTorch vision inference, separate from the command chatbot.

Grounding DINO supplies zero-shot proposals, NOT a fine-tuned Canadian-factory
detector. All output preserves that distinction and needs independent review.
Model weights use safetensors, a fixed revision, and no remote Python code.
"""
import math
from pathlib import Path

MODEL_ID = 'IDEA-Research/grounding-dino-tiny'
MODEL_REVISION = 'a2bb814dd30d776dcf7e30523b00659f4f141c71'
PROMPT = 'a factory building. an industrial building.'


def validate_bbox(bbox, bounded=True):
    if (not isinstance(bbox, (list, tuple)) or len(bbox) != 4
            or not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                       and math.isfinite(v) for v in bbox)):
        raise ValueError('Bounds must be four finite numbers: west, south, east, north.')
    west, south, east, north = bbox
    if not (-180 <= west < east <= 180 and -85 <= south < north <= 85):
        raise ValueError('Use ordered WGS84 bounds without crossing the antimeridian.')
    width = (east-west)*111.32*math.cos(math.radians((north+south)/2))
    height = (north-south)*111.32
    if bounded and (width > 5 or height > 5):
        raise ValueError('Zoom in or draw a smaller box: maximum 5 km in either direction.')
    return [float(v) for v in bbox]


def pixel_box_to_geo(box, width, height, bbox):
    """North-up EPSG:4326 raster pixel edges -> closed WGS84 polygon."""
    west, south, east, north = validate_bbox(bbox, bounded=False)
    if width <= 0 or height <= 0 or len(box) != 4 or not all(math.isfinite(v) for v in box):
        raise ValueError('Invalid raster size or model box.')
    x1, y1, x2, y2 = box
    if not (0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height):
        raise ValueError('Model box falls outside the raster.')
    lon1, lon2 = [west+x/width*(east-west) for x in [x1,x2]]
    lat1, lat2 = [north-y/height*(north-south) for y in [y1,y2]]
    return {'type':'Polygon','coordinates':[[[lon1,lat1],[lon1,lat2],[lon2,lat2],[lon2,lat1],[lon1,lat1]]]}


def iou(a, b):
    intersection=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    union=(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-intersection
    return intersection/union if union else 0


def suppress_duplicates(proposals, threshold=.5):
    kept=[]
    for proposal in sorted(proposals,key=lambda p:p['score'],reverse=True):
        if all(iou(proposal['box'],other['box'])<threshold for other in kept):
            kept.append(proposal)
    return kept[:100]


class GroundedFactoryDetector:
    def __init__(self, device=None):
        self.processor=None
        self.model=None
        self.requested_device=device

    @property
    def ready(self):
        return self.model is not None

    def load(self):
        if self.ready:
            return self
        import torch
        from transformers import AutoProcessor, AutoModelForZeroShotObjectDetection
        self.device=self.requested_device or ('cuda' if torch.cuda.is_available() else 'cpu')
        if self.device == 'cpu':
            torch.set_num_threads(min(4,torch.get_num_threads()))
        processor=AutoProcessor.from_pretrained(MODEL_ID,revision=MODEL_REVISION,trust_remote_code=False,token=False)
        model=AutoModelForZeroShotObjectDetection.from_pretrained(
            MODEL_ID,revision=MODEL_REVISION,use_safetensors=True,trust_remote_code=False,token=False).to(self.device).eval()
        self.processor,self.model=processor,model
        return self

    def predict(self, image, threshold=.25, prompt=PROMPT):
        if isinstance(threshold,bool) or not isinstance(threshold,(float,int)) or not .05 <= threshold <= .9:
            raise ValueError('Score threshold must be between 0.05 and 0.90.')
        import torch
        from PIL import Image
        if isinstance(image,(str,Path)):
            with Image.open(image) as source:
                image=source.convert('RGB')
        image=image.convert('RGB')
        if image.width > 1024 or image.height > 1024 or min(image.size)<32:
            raise ValueError('Use a 32–1024 pixel raster in each dimension.')
        self.load()
        inputs=self.processor(images=image,text=prompt,return_tensors='pt',
                              size={'shortest_edge':512,'longest_edge':768}).to(self.device)
        with torch.inference_mode():
            outputs=self.model(**inputs)
        result=self.processor.post_process_grounded_object_detection(
            outputs,inputs.input_ids,threshold=threshold,text_threshold=.20,
            target_sizes=[(image.height,image.width)])[0]
        labels=result.get('text_labels',result.get('labels',[]))
        proposals=[]
        for box,score,label in zip(result['boxes'].cpu().tolist(),result['scores'].cpu().tolist(),labels):
            x1,y1,x2,y2=box
            box=[max(0,min(image.width,x1)),max(0,min(image.height,y1)),
                 max(0,min(image.width,x2)),max(0,min(image.height,y2))]
            if box[2]>box[0] and box[3]>box[1] and math.isfinite(score):
                proposals.append({'box':box,'score':score,'label':str(label)})
        return suppress_duplicates(proposals)


def feature_collection(proposals, image_size, bbox, provenance):
    width,height=image_size
    features=[]
    for i,p in enumerate(proposals):
        fraction=(p['box'][2]-p['box'][0])*(p['box'][3]-p['box'][1])/(width*height)
        features.append({'type':'Feature','id':i,'geometry':pixel_box_to_geo(p['box'],width,height,bbox),
                         'properties':{'proposal_id':i,'label':p['label'],'score':round(p['score'],6),
                          'pixel_box':p['box'],'review_status':'unreviewed_model_proposal',
                          'image_fraction':round(fraction,6),
                          'quality_flags':['scene_spanning_box'] if fraction>.6 else [],
                          'model_id':MODEL_ID,'model_revision':MODEL_REVISION,'fine_tuned_on_canada':False}})
    warnings=[]
    if any(f['properties']['quality_flags'] for f in features):
        warnings.append('At least one proposal covers most of the image. It may describe the scene rather than a building; do not treat it as a factory boundary.')
    return {'type':'FeatureCollection','features':features,'total':len(features),'bbox':bbox,
            'ai_generated':True,'verified_factory_detections':False,'provenance':provenance,
            'quality_warnings':warnings,
            'notice':'Pretrained zero-shot proposals. Not verified factory boundaries or calibrated probabilities.'}


def draw_proposals(image, proposals):
    from PIL import ImageDraw
    result=image.convert('RGB').copy()
    draw=ImageDraw.Draw(result)
    for p in proposals:
        draw.rectangle(p['box'],outline='#e65932',width=2)
        x,y=p['box'][:2]
        draw.text((x+3,y+3),f"proposal {p['score']:.2f}",fill='#ffdf8a',stroke_width=1,stroke_fill='black')
    return result
