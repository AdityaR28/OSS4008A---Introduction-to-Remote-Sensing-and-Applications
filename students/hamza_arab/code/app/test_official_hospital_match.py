from official_hospital_match import rank_site_strict as rank_site, gpd, Point
from shapely.geometry import box, LineString
s=dict(site_key='test',latitude=45,longitude=-75,province='ON',names=['Example Hospital'])
p=gpd.GeoSeries([Point(-75,45)],crs=4326).to_crs(32618).iloc[0];x,y=p.x,p.y
b=lambda items:gpd.GeoDataFrame([dict(id=str(i),name=n,type=t,source='synthetic',geometry=g) for i,(n,t,g) in enumerate(items)],crs=32618).to_crs(4326)
r=lambda lines:gpd.GeoDataFrame({'ROADCLASS':['Local / Street']*len(lines),'NBRLANES':[2]*len(lines),'geometry':lines},crs=32618).to_crs(4326)
road=r([LineString([(x-100,y-30),(x+200,y-30)])])
main=box(x-20,y-20,x+30,y+30)
assert rank_site(s,b([('Example Hospital','Hospital',main),('','Residential',box(x+32,y-20,x+90,y+40))]),road)['selected']['building_id']=='0'
assert rank_site(s,b([('','Residential',main)]),road)['status']=='NO_PLAUSIBLE_CANDIDATE'
assert rank_site(s,b([('','Restaurant',main)]),road)['status']=='NO_PLAUSIBLE_CANDIDATE'
assert rank_site(s,None,road)['status']=='NO_BUILDINGS'
assert rank_site(s,b([('','',main)]),None)['status']=='NO_ROADS'
assert rank_site(s,b([('','',box(x-40,y-34,x+40,y-26))]),road)['status']=='NO_PLAUSIBLE_CANDIDATE'
assert rank_site(s,b([('','',box(x+300,y+20,x+400,y+100))]),road)['status']=='NO_PLAUSIBLE_CANDIDATE'
assert rank_site(s,b([('','',box(x+5,y+5,x+55,y+55)),('','',box(x-55,y+5,x-5,y+55))]),road)['status']=='AMBIGUOUS'
print('8 synthetic assertions passed')
from official_hospital_match import rank_site
assert rank_site(s,b([('','',box(x+174,y+20,x+274,y+220))]),road)['status']=='REVIEW_CANDIDATE'
assert rank_site(s,b([('Health Sciences Book Store','Retail',box(x+79,y+20,x+279,y+220))]),road)['selected']['metadata_conflict']
assert rank_site(s,b([('','Restaurant',box(x+79,y+20,x+279,y+220))]),road)['status']=='NO_PLAUSIBLE_CANDIDATE'
assert rank_site(s,b([('','Residential',box(x+79,y+20,x+279,y+220))]),road)['status']=='NO_PLAUSIBLE_CANDIDATE'
assert rank_site(s,b([('','',box(x+174,y+20,x+274,y+220)),('','',box(x-274,y+20,x-174,y+220))]),road)['status']=='NO_PLAUSIBLE_CANDIDATE'
print('5 review tier assertions passed')

# Mixed finite/NaN Z polygons must be flattened before reprojection.
from official_hospital_match import project_2d
import shapely as sh
mixed=sh.from_wkt('POLYGON Z ((-75.0001 44.9999 10, -74.9999 44.9999 NaN, -74.9999 45.0001 12, -75.0001 45.0001 NaN, -75.0001 44.9999 10))')
frame=gpd.GeoDataFrame({'id':['mixed'],'name':['Example Hospital'],'type':['Hospital'],'source':['synthetic'],'geometry':[mixed]},crs=4326)
projected=project_2d(frame,32618)
assert len(projected)==1 and projected.geometry.iloc[0].is_valid and not sh.has_z(projected.geometry.iloc[0])
assert sh.has_z(frame.geometry.iloc[0])
assert rank_site(s,frame,road)['status']=='CANDIDATE'
print('3 mixed-Z regression assertions passed')
