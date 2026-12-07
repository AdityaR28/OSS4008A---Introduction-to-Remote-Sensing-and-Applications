"""Three preselected GEE pilot cases, run only in an authenticated environment.

The spread through the pilot list is fixed before viewing any output. These are
feasibility/error-analysis cases, not a labelled factory-accuracy benchmark.
"""
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def run(project='first-project-508720',indices=(0,10,20)):
    from factory_mapper.service import FactoryService
    from factory_mapper.detector import GroundedFactoryDetector
    from factory_mapper.final_workflow import analyze,save_evidence
    service=FactoryService(ROOT)
    detector=GroundedFactoryDetector()
    folder=ROOT/'results/final_live_cases';folder.mkdir(exist_ok=True)
    report={'run_at_utc':datetime.now(timezone.utc).isoformat(),'case_selection':'fixed pilot indices 0, 10, 20 before inference',
            'accuracy_measured':False,'fine_tuned_on_canada':False,'cases':[]}
    for index in indices:
        tile=service.tiles[index]
        # Every case includes zero outputs and poor-quality outputs, without cherry-picking.
        start=time.perf_counter()
        try:
            bundle=analyze(ROOT,tile['bbox_wgs84'],project,.25,detector)
            name='pilot_'+str(tile['facility_id'])
            save_evidence(bundle,folder/name)
            result=bundle['result'];p=service.by_id[str(tile['facility_id'])]['properties']
            case={'facility_id':tile['facility_id'],'company':p['company'],'city':p['city'],
                  'pilot_index':index,'threshold':.25,'status':'complete','proposal_count':result['total'],
                  'scene_spanning_boxes':sum('scene_spanning_box' in f['properties']['quality_flags'] for f in result['features']),
                  'provenance':result['provenance'],'folder':name,
                  'quality_warnings':result['quality_warnings']}
        except Exception as exc:
            case={'facility_id':tile['facility_id'],'pilot_index':index,'status':'failed',
                  'error_type':type(exc).__name__,'notice':'No prediction was substituted; inspect authentication, area and imagery availability.'}
        case['elapsed_seconds']=round(time.perf_counter()-start,3)
        report['cases'].append(case)
        (folder/'live_case_results.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps(case),flush=True)
    return report


if __name__=='__main__':run()
