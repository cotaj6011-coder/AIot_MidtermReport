"""Measure a real local HTTP service and restart only the child process we own."""
import json
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]


def run():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0)); port=sock.getsockname()[1]
    url=f"http://127.0.0.1:{port}"
    def start():
        process=subprocess.Popen([sys.executable,"-m","uvicorn","web.backend.app:app","--host","127.0.0.1","--port",str(port),"--no-access-log"],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,
                                 creationflags=subprocess.CREATE_NO_WINDOW if sys.platform=='win32' else 0)
        for _ in range(100):
            if process.poll() is not None: raise RuntimeError(process.stderr.read().decode(errors='replace'))
            try:
                if httpx.get(url+"/api/health",timeout=2).status_code == 200: return process
            except httpx.HTTPError: pass
            time.sleep(.1)
        process.terminate();process.wait(timeout=10);raise RuntimeError("server startup timeout")
    process=start()
    report={"generated_at":datetime.now(timezone.utc).isoformat(),"transport":"real TCP HTTP, loopback", "sleep_resume":"NOT_RUN", "os_reboot":"NOT_RUN"}
    try:
        with httpx.Client(base_url=url,timeout=20) as client:
            before=client.get('/api/operations/status').json()
            payload={"destination":{"label":"city hall","lat":24.1618,"lng":120.6466},"replay_at_snapshot":True,"refresh_if_stale":False,"top_k":5}
            def request(_):
                start_time=time.perf_counter();response=client.post('/api/agent/query',json=payload)
                return {"seconds":time.perf_counter()-start_time,"http_status":response.status_code,"status":response.json().get("status")}
            with ThreadPoolExecutor(max_workers=4) as executor: samples=list(executor.map(request,range(40)))
            times=sorted(item['seconds'] for item in samples)
            report['query_performance']={"requests":len(samples),"concurrency":4,"success_http_200":sum(item['http_status']==200 for item in samples),
                "p50_seconds":times[len(times)//2],"p95_seconds":times[int(len(times)*.95)-1],"maximum_seconds":max(times),"scope":"warm persisted-snapshot query; excludes external capture/routing"}
            report['health']=client.get('/api/health').json()
        process.terminate();process.wait(timeout=10)
        restarted=time.perf_counter();process=start()
        after=httpx.get(url+'/api/operations/status').json()
        report['owned_service_restart']={"passed":True,"seconds":time.perf_counter()-restarted,
            "observations_preserved":all(before['sources'][s]['observations']==after['sources'][s]['observations'] for s in before['sources'])}
    finally:
        if process.poll() is None:process.terminate();process.wait(timeout=10)
    output=ROOT/'final/evidence/completion_operations.json'
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return report


if __name__=='__main__':run()
