"""Python dashboard and JSON API. Run: python -m factory_mapper.server

Local/Colab demonstration server, bound to loopback by default. No uploads,
authentication tokens, arbitrary paths, or dataset mutations are exposed.
"""

import argparse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import secrets
from pathlib import Path
import threading
from urllib.parse import parse_qs, urlsplit

from .pipeline import ROOT
from .service import FactoryService, QueryError


def start_server(port=8765, root=ROOT, host="127.0.0.1", enable_earth_engine=False,
                 project="first-project-508720", enable_vision=False,
                 raster_provider=None, detector=None):
    service = FactoryService(root)
    imagery_cache = {}
    ee_lock = threading.Lock()
    if enable_earth_engine:
        service.imagery_checked = True
        try:
            from .earth_engine import initialize
            initialize(project, authenticate=False)
            service.imagery_ready = True
            service.imagery_state = "initialized_live_requests_not_yet_verified"
        except Exception:
            # Do not echo Google credential or project error payloads into the UI.
            service.imagery_state = "authentication_or_project_access_required"

    from .vision_jobs import VisionJobs, VisionUnavailable, JobBusy
    vision=VisionJobs(service,enabled=enable_vision,raster_provider=raster_provider,detector=detector)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            # Tile URLs and OAuth-related responses must not enter access logs.
            pass

        def send_body(self, body, status=200, content_type="application/json; charset=utf-8", headers=None):
            raw = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for key, value in (headers or {}).items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(raw)

        def send_json(self, body, status=200):
            self.send_body(json.dumps(body, ensure_ascii=False), status)

        def do_GET(self):
            parsed = urlsplit(self.path)
            path, params = parsed.path, parse_qs(parsed.query, keep_blank_values=True)
            try:
                if path in {"/", "/index.html"}:
                    return self.send_body((Path(root) / "dashboard/index.html").read_bytes(), content_type="text/html; charset=utf-8")
                assets = {"/app.js": "application/javascript; charset=utf-8", "/styles.css": "text/css; charset=utf-8", "/assistant.css": "text/css; charset=utf-8",
                          "/assistant-engine.mjs": "application/javascript; charset=utf-8",
                          "/vision-ui.mjs": "application/javascript; charset=utf-8", "/vision.css":"text/css; charset=utf-8"}
                if path in assets:
                    return self.send_body((Path(root) / "dashboard" / path[1:]).read_bytes(), content_type=assets[path])
                if path == "/api/health":
                    return self.send_json({"ok": True, "api_version": "1"})
                if path == "/api/status":
                    return self.send_json({**service.status(),'vision':vision.status()})
                if path == "/api/vision/status":
                    return self.send_json(vision.status())
                if path == "/api/vision/session":
                    return self.send_json({'token':vision.session_token})
                if path == '/api/vision/demo':
                    demo=service.recorded_vision_case()
                    return self.send_json(demo if demo else {'error':'Recorded case not included.'},200 if demo else 404)
                if path in {'/api/vision/demo/source.png','/api/vision/demo/annotated.png','/api/vision/demo/proposals.geojson'}:
                    filename=path.rsplit('/',1)[-1]
                    target=Path(root)/'results/vision_demo'/filename
                    if not target.is_file():
                        return self.send_json({'error':'Recorded asset not found.'},404)
                    mime='image/png' if filename.endswith('.png') else 'application/geo+json'
                    return self.send_body(target.read_bytes(),content_type=mime)
                match=re.fullmatch(r'/api/vision/jobs/([0-9a-f]{24})(?:/(source\.png|annotated\.png|predictions\.geojson))?',path)
                if match:
                    identity,filename=match.groups()
                    job=vision.get(identity)
                    if job is None:
                        return self.send_json({'error':'Job expired or not found.'},404)
                    if filename == 'predictions.geojson':
                        if job['state']!='complete':
                            return self.send_json({'error':'No completed prediction result.'},409)
                        return self.send_body(json.dumps(job['result']),content_type='application/geo+json',
                            headers={'Content-Disposition':'attachment; filename="factory_proposals.geojson"'})
                    if filename:
                        data=vision.asset(identity,filename)
                        return self.send_body(data,content_type='image/png') if data else self.send_json({'error':'Image not available.'},404)
                    return self.send_json(job)
                if path == "/api/summary":
                    return self.send_json(service.metadata())
                if path == "/api/assistant":
                    return self.send_json(service.assistant_metadata())
                if path == "/api/facilities":
                    result = service.query(params)
                    if params.get("format") == ["csv"]:
                        return self.send_body(service.csv_export(result), content_type="text/csv; charset=utf-8",
                                              headers={"Content-Disposition": 'attachment; filename="factory_candidates.csv"'})
                    return self.send_json(result)
                if path.startswith("/api/facilities/"):
                    identity = path.rsplit("/", 1)[-1]
                    feature = service.by_id.get(identity)
                    return self.send_json(feature if feature else {"error": "Facility not found"}, 200 if feature else 404)
                if path == "/api/tiles":
                    return self.send_json({"requests": service.tiles})
                if path == "/api/imagery":
                    identity = params.get("facility_id", [""])[0]
                    tile = next((t for t in service.tiles if str(t["facility_id"]) == identity), None)
                    if tile is None:
                        return self.send_json({"error": "Select one of the 30 pilot sites for a bounded imagery request."}, 400)
                    if not service.imagery_ready:
                        return self.send_json({"error": "Authenticate in Colab and restart the server with enable_earth_engine=True.",
                                               "code": "EARTH_ENGINE_NOT_READY"}, 503)
                    with ee_lock:
                        # Bound the work to a preconfigured pilot tile, not an arbitrary Canada-wide request.
                        if identity not in imagery_cache:
                            from .earth_engine import composite
                            image, region, count = composite(service.config, tile["bbox_wgs84"])
                            url = image.getMapId({"bands": ["B4", "B3", "B2"], "min": 0, "max": 0.3})["tile_fetcher"].url_format
                            imagery_cache[identity] = {"tile_url": url, "scene_count": count,
                                                      "bbox": tile["bbox_wgs84"], "facility_id": identity,
                                                      "attribution": "Contains modified Copernicus Sentinel data (2024)"}
                            service.imagery_state = "live_composite_verified_in_this_session"
                    return self.send_json(imagery_cache[identity])
                return self.send_json({"error": "Route not found"}, 404)
            except QueryError as exc:
                return self.send_json({"error": str(exc), "code": "INVALID_QUERY"}, 400)
            except Exception:
                return self.send_json({"error": "Request failed. Check local server setup or Earth Engine access.",
                                       "code": "BACKEND_ERROR"}, 502)

        def do_POST(self):
            if urlsplit(self.path).path!='/api/vision/jobs':
                return self.send_json({'error':'Route not found'},404)
            # Same-origin clients obtain a session token. No permissive CORS or public tunnel.
            if not secrets.compare_digest(self.headers.get('X-Factory-Session',''),vision.session_token):
                return self.send_json({'error':'Missing or invalid session token.'},403)
            if self.headers.get('Content-Type','').split(';')[0]!='application/json':
                return self.send_json({'error':'Use application/json.'},415)
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=4096:
                    return self.send_json({'error':'Request must be 1–4096 bytes.'},413)
                request=json.loads(self.rfile.read(size))
                return self.send_json(vision.submit(request),202)
            except (ValueError,TypeError,UnicodeError):
                return self.send_json({'error':'Invalid request. Use a pilot facility or a valid box of at most 5 km per side, and threshold 0.05–0.90.'},400)
            except VisionUnavailable as exc:
                return self.send_json({'error':str(exc),'code':'VISION_NOT_READY'},503)
            except JobBusy as exc:
                return self.send_json({'error':str(exc)},409)

    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    server.factory_service = service
    server.vision_jobs = vision
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--enable-earth-engine", action="store_true")
    parser.add_argument("--enable-vision", action="store_true")
    parser.add_argument("--project", default="first-project-508720")
    args = parser.parse_args()
    server = start_server(args.port, enable_earth_engine=args.enable_earth_engine, project=args.project, enable_vision=args.enable_vision)
    print(f"Dashboard: http://127.0.0.1:{server.server_port}/", flush=True)
    print("Read-only inventory prototype. Shared course UI and AI training remain pending.", flush=True)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
