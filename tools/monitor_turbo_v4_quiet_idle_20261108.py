"""Monitor one already-submitted quiet-idle prompt; never submits work."""
import json
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path

import av
import psutil
import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/turbo-v4-quiet-idle-20261108"
JOB = OUT / "quiet-idle"
COMFY = "http://127.0.0.1:8189"
LOG = OUT / "monitor.log"
STDERR = ROOT / "logs/comfy.stderr.log"
PID = "5d252b92-1235-4ed3-9c27-f7bc7b15788d"


def log(message):
    line = f"{datetime.now().astimezone().isoformat(timespec='seconds')} {message}"
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line, flush=True)


def save_progress(obj):
    path = OUT / "progress.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def verify(path):
    with av.open(str(path)) as container:
        stream = container.streams.video[0]
        meta = {"width": stream.width, "height": stream.height,
                "fps": float(stream.average_rate), "frames": stream.frames}
    expected = {"width": 768, "height": 768, "fps": 24.0, "frames": 73}
    if meta != expected:
        raise RuntimeError(f"Unexpected video metadata: {meta}")
    return meta


def sampling_seconds(offset):
    with STDERR.open("rb") as f:
        f.seek(offset)
        segment = f.read().decode("utf-8", errors="replace").replace("\r", "\n")
    matches = re.findall(r"(?:100%\|[^\n]*?\|\s*)?8/8\s*\[([^\]]+)\]", segment)
    if not matches:
        return None
    match = re.match(r"\s*(?:(\d+):)?(\d+):(\d+(?:\.\d+)?)\s*<", matches[-1])
    if not match:
        return None
    return int(match.group(1) or 0) * 3600 + int(match.group(2)) * 60 + float(match.group(3))


def main():
    pending = json.loads((JOB / "pending.json").read_text(encoding="utf-8"))
    if pending["promptId"] != PID:
        raise RuntimeError("pending.json promptId does not match delegated prompt")
    state = json.loads((OUT / "monitor-state.json").read_text(encoding="utf-8"))
    offset = state["stderrOffsets"]["quiet-idle"]
    log(f"monitor started for {PID}")
    peak_gpu_mb = 0
    min_ram_gb = psutil.virtual_memory().available / 1024**3
    while True:
        ram_gb = psutil.virtual_memory().available / 1024**3
        min_ram_gb = min(min_ram_gb, ram_gb)
        try:
            nvidia = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=memory.used,utilization.gpu", "--format=csv,noheader,nounits"],
                text=True, timeout=5).strip().splitlines()[0].split(",")
            peak_gpu_mb = max(peak_gpu_mb, int(nvidia[0].strip()))
            gpu_util = int(nvidia[1].strip())
        except Exception:
            gpu_util = None
        try:
            history = requests.get(f"{COMFY}/history/{PID}", timeout=10).json()
            queue = requests.get(f"{COMFY}/queue", timeout=10).json()
        except Exception as exc:
            log(f"ComfyUI status unavailable: {exc}")
            time.sleep(10)
            continue
        entry = history.get(PID)
        running_or_pending = any(len(item) > 1 and item[1] == PID
                                 for item in queue.get("queue_running", []) + queue.get("queue_pending", []))
        if entry is None:
            if running_or_pending:
                log(f"quiet-idle still queued/running; RAM={ram_gb:.2f}GB GPU={gpu_util}%")
                time.sleep(10)
                continue
            save_progress({"phase": "error", "promptId": PID,
                           "message": "prompt absent from history and queue"})
            log("prompt absent from history and queue; stopping without retry")
            return
        status = entry.get("status", {})
        messages = status.get("messages", [])
        if any("execution_error" in str(message) for message in messages):
            save_progress({"phase": "error", "promptId": PID, "status": status,
                           "messages": messages})
            log("ComfyUI execution error; stopping without retry")
            return
        if not status.get("completed"):
            log(f"quiet-idle still running; RAM={ram_gb:.2f}GB GPU={gpu_util}%")
            time.sleep(10)
            continue
        if status.get("status_str") != "success":
            save_progress({"phase": "error", "promptId": PID, "status": status,
                           "messages": messages})
            log(f"prompt completed with non-success status {status.get('status_str')}; no retry")
            return
        source = Path(pending["output"])
        deadline = time.time() + 30
        while (not source.exists() or source.stat().st_size == 0) and time.time() < deadline:
            time.sleep(2)
        if not source.exists() or source.stat().st_size == 0:
            save_progress({"phase": "error", "promptId": PID, "message": "output file missing"})
            log(f"successful history but output file missing: {source}")
            return
        meta = verify(source)
        target = JOB / "raw.mp4"
        shutil.copy2(source, target)
        verify(target)
        completed = time.time()
        result = {
            "status": "complete", "id": "quiet-idle", "promptId": PID,
            "submittedEpoch": pending["submittedEpoch"], "completedEpoch": completed,
            "elapsedSeconds": completed - pending["submittedEpoch"],
            "samplingSeconds": sampling_seconds(offset),
            "samplingMeasurementSource": "ComfyUI tqdm final 8/8 elapsed duration from logs/comfy.stderr.log",
            "video": meta, "source": str(source),
            "memory": {"minAvailableGB": min_ram_gb, "peakGpuMemoryUsedMB": peak_gpu_mb},
            "historyStatus": status,
        }
        tmp = (JOB / "result.json").with_suffix(".tmp")
        tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(JOB / "result.json")
        save_progress({"phase": "complete", "completedJobs": 1, "id": "quiet-idle",
                       "elapsedSeconds": result["elapsedSeconds"]})
        log(f"quiet-idle complete: elapsed={result['elapsedSeconds']:.1f}s, sampling={result['samplingSeconds']}, video={meta}")
        # The parent requested a single final /free only after confirming queue-empty.
        for _ in range(30):
            final_queue = requests.get(f"{COMFY}/queue", timeout=10).json()
            if not final_queue.get("queue_running") and not final_queue.get("queue_pending"):
                log("prompt complete and ComfyUI queue empty; monitor exiting")
                return
            time.sleep(2)


if __name__ == "__main__":
    main()
