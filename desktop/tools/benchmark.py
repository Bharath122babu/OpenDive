"""Reproducible microbenchmarks, not remote model or real task latency."""
import json, time, statistics, io, platform
from PIL import Image, ImageDraw
from opendive.core import Frame, local

def bench(fn,n):
    vals=[]
    for _ in range(n):
        start=time.perf_counter_ns(); fn(); vals.append((time.perf_counter_ns()-start)/1e6)
    vals.sort(); return {'samples':n,'p50_ms':round(statistics.median(vals),5),'p95_ms':round(vals[int(.95*(n-1))],5)}
im=Image.new('RGB',(1920,1080),'white'); d=ImageDraw.Draw(im)
for i in range(40): d.rectangle((20,20+i*25,1900,35+i*25),fill=(i*5,100,180)); d.text((25,20+i*25),'Sample desktop row '+str(i),fill='white')
b=io.BytesIO(); im.save(b,'PNG'); f=Frame.make(im)
print(json.dumps({'python':platform.python_version(),'local_open_parser':bench(lambda:local('open calculator'),5000),'fast_jpeg':bench(lambda:Frame.make(im,profile='fast'),40),'fast_jpeg_bytes':len(Frame.make(im,profile='fast').payload),'local_parser':bench(lambda:local('scroll down'),5000),'hash_resize_encode':bench(lambda:Frame.make(im),40),'hash_only_recheck':bench(lambda:Frame.make(im,encode=False),40),'source_png_bytes':len(b.getvalue()),'compressed_bytes':len(f.payload),'selected_mime':f.mime,'raw_rgb_bytes':1920*1080*3,'note':'synthetic frame; PNG can be smaller than JPEG for flat UI; image byte savings do not establish token or latency savings'},indent=2))
