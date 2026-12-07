"""Reproducible inventory tasks and real-model sensitivity on the saved GEE image.

The retained satellite raster was retrieved November 23. Re-inference today is
fresh model execution on those saved pixels, not a fresh GEE request or accuracy
evaluation. Set --inventory-only for a small, authentication-free check.
"""
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from factory_mapper.service import FactoryService
from factory_mapper.final_workflow import query,respond


def run(include_vision=True):
    service=FactoryService(ROOT)
    destination=ROOT/'results/final_cases'
    destination.mkdir(exist_ok=True)
    report={'run_at_utc':datetime.now(timezone.utc).isoformat(),
            'inventory_source_year':2024,'detector_accuracy_measured':False,
            'inventory_cases':[],'vision_cases':[]}
    # These are demonstrable user tasks with previously established reference counts.
    for name,filters,expected in [('National inventory',{},2333),('Ontario',{'province':'ON'},1107),
            ('Ontario chemicals',{'province':'ON','sector':'Chemicals'},186),
            ('Toronto–Hamilton pilot',{'pilot':'1'},30),
            ('No matching facility',{'q':'definitely-nonexistent-facility-928374'},0)]:
        start=time.perf_counter();result=query(service,filters)
        assert result['total']==expected,(name,result['total'],expected)
        report['inventory_cases'].append({'name':name,'filters':filters,'expected':expected,
            'actual':result['total'],'passed':True,'elapsed_seconds':round(time.perf_counter()-start,4)})
    chat=respond(service,'Show factories in Ontario')
    assert chat['count']==1107 and chat['apply']
    report['chat_case']={'question':'Show factories in Ontario','answer':chat,'passed':True}
    if include_vision:
        from PIL import Image
        from factory_mapper.detector import GroundedFactoryDetector,feature_collection,draw_proposals
        original=json.loads((ROOT/'results/vision_demo/proposals.geojson').read_text())
        source_path=ROOT/'results/vision_demo/source.png'
        raw=source_path.read_bytes()
        assert hashlib.sha256(raw).hexdigest()==original['provenance']['sha256']
        image=Image.open(source_path).convert('RGB')
        detector=GroundedFactoryDetector()
        for threshold in [.25,.50]:
            start=time.perf_counter();proposals=detector.predict(image,threshold=threshold)
            result=feature_collection(proposals,image.size,original['bbox'],original['provenance'])
            key=f'pilot109_threshold_{threshold:.2f}'
            (destination/(key+'.geojson')).write_text(json.dumps(result,indent=2)+'\n')
            draw_proposals(image,proposals).save(destination/(key+'.png'))
            report['vision_cases'].append({'case_id':key,'threshold':threshold,'proposal_count':len(proposals),
                'scene_spanning_boxes':sum('scene_spanning_box' in f['properties']['quality_flags'] for f in result['features']),
                'elapsed_seconds_including_lazy_load':round(time.perf_counter()-start,3),
                'source_image_sha256':hashlib.sha256(raw).hexdigest(),
                'source_retrieved_at_utc':original['provenance']['retrieved_at_utc'],
                'source_mode':'saved_actual_GEE_image_new_model_inference',
                'outcome':'Unreviewed proposals; localization failure if scene-spanning. Zero proposals is valid.'})
    filename='case_results.json' if include_vision else 'inventory_case_results.json'
    (destination/filename).write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--inventory-only',action='store_true')
    run(not parser.parse_args().inventory_only)
