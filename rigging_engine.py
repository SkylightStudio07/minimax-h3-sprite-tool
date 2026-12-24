"""See-through layer separation and Anime2.5DRig packaging for the team server."""

from __future__ import annotations

import base64
import io
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import time
import threading

from PIL import Image
import requests

import rigging_gemini


ROOT = Path(__file__).resolve().parent


def _default_home() -> Path:
    configured = os.environ.get("RIGGING_HOME")
    if configured:
        return Path(configured).resolve()
    for candidate in (ROOT.parent, ROOT.parent / "111"):
        if (candidate / "runtime" / "ComfyUI" / "main.py").is_file():
            return candidate.resolve()
    return (ROOT.parent / "111").resolve()


RIGGING_HOME = _default_home()
COMFY_ROOT = RIGGING_HOME / "runtime" / "ComfyUI"
PYTHON = RIGGING_HOME / "runtime" / ".venv" / "Scripts" / "python.exe"
MODEL_ROOT = RIGGING_HOME / "models"
INPUT_ROOT = RIGGING_HOME / "input"
COMFY_OUTPUT = RIGGING_HOME / "outputs" / "comfy"
USER_ROOT = RIGGING_HOME / "runtime" / "comfy-user"
RESULT_ROOT = ROOT / "outputs" / "rigging"
PACKAGER = ROOT / "tools" / "build_rig_package.py"
COMFY_URL = os.environ.get("RIGGING_COMFY_URL", "http://127.0.0.1:8190")
LAYER_MODEL = "layerdifforg/seethroughv0.0.2_layerdiff3d"
DEPTH_MODEL = "layerdifforg/seethroughv0.0.1_marigold"
QWEN_UNET = "qwen_image_2.1_int8_convrot.safetensors"
QWEN_CLIP = "qwen3vl_8b_int8_convrot.safetensors"
QWEN_VAE = "qwen_image_2.1_vae_bf16.safetensors"
QWEN_MODEL_PATHS = (
    MODEL_ROOT / "diffusion_models" / QWEN_UNET,
    MODEL_ROOT / "text_encoders" / QWEN_CLIP,
    MODEL_ROOT / "vae" / QWEN_VAE,
)
QWEN_PRESERVE_PROMPT = (
    "Keep <image1> as the exact same complete 2D character illustration. Preserve every visible "
    "detail of the face, eyes, eyebrows, mouth, hair, hood, hat, headwear, glasses, weapons, "
    "clothing, coat, skirt, legs, footwear and accessories. Preserve the silhouette, pose, "
    "proportions, line art, colors, shading, canvas and composition. Remove only the background "
    "and return the complete character on transparent alpha. Do not add, remove, redesign, "
    "simplify, rotate, crop or reinterpret any character part."
)
_START_LOCK = threading.Lock()


def _model_path(repo_id: str) -> Path:
    return MODEL_ROOT / "SeeThrough" / Path(repo_id)


def comfy_ready() -> bool:
    try:
        return requests.get(f"{COMFY_URL}/system_stats", timeout=2).ok
    except requests.RequestException:
        return False


def status_payload() -> dict:
    files_ready = all(
        (
            PYTHON.is_file(),
            (COMFY_ROOT / "main.py").is_file(),
            _model_path(LAYER_MODEL).is_dir(),
            _model_path(DEPTH_MODEL).is_dir(),
            PACKAGER.is_file(),
            (ROOT / "vendor" / "Anime2.5DRig" / "lib" / "rigger.js").is_file(),
        )
    )
    qwen_files = [path for path in QWEN_MODEL_PATHS if path.is_file()]
    return {
        "comfy": comfy_ready(),
        "modelsReady": files_ready,
        "qwen21Ready": len(qwen_files) == len(QWEN_MODEL_PATHS),
        "qwen21InstalledBytes": sum(path.stat().st_size for path in qwen_files),
        "port": 8190,
    }


def start_comfy() -> subprocess.Popen | None:
    # Startup can be requested by the site boot thread and the queued-job worker.
    # Only one caller launches; later callers recheck readiness under the lock.
    with _START_LOCK:
        return _start_comfy()


def _start_comfy() -> subprocess.Popen | None:
    if comfy_ready():
        return None
    missing = [
        path
        for path in (PYTHON, COMFY_ROOT / "main.py", _model_path(LAYER_MODEL), _model_path(DEPTH_MODEL))
        if not path.exists()
    ]
    if missing:
        raise RuntimeError("리깅 런타임 파일이 없습니다: " + ", ".join(map(str, missing)))
    INPUT_ROOT.mkdir(parents=True, exist_ok=True)
    COMFY_OUTPUT.mkdir(parents=True, exist_ok=True)
    USER_ROOT.mkdir(parents=True, exist_ok=True)
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    process = subprocess.Popen(
        [
            str(PYTHON),
            str(COMFY_ROOT / "main.py"),
            "--listen",
            "127.0.0.1",
            "--port",
            "8190",
            "--disable-auto-launch",
            "--models-directory",
            str(MODEL_ROOT),
            "--input-directory",
            str(INPUT_ROOT),
            "--output-directory",
            str(COMFY_OUTPUT),
            "--user-directory",
            str(USER_ROOT),
        ],
        cwd=COMFY_ROOT,
        creationflags=creationflags,
    )
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        if comfy_ready():
            return process
        if process.poll() is not None:
            raise RuntimeError("리깅 ComfyUI가 시작 중 종료되었습니다.")
        time.sleep(1)
    process.terminate()
    raise TimeoutError("리깅 ComfyUI 시작 시간이 초과되었습니다.")


def workflow(image_name: str, prefix: str, resolution: int, steps: int, seed: int) -> dict:
    return {
        "1": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "2": {
            "class_type": "SeeThrough_LoadLayerDiffModel",
            "inputs": {
                "model": LAYER_MODEL,
                "vae_ckpt": "",
                "unet_ckpt": "",
                "quant_mode": "none",
                "cache_tag_embeds": True,
                "group_offload": False,
                "auto_download": False,
            },
        },
        "3": {
            "class_type": "SeeThrough_GenerateLayers",
            "inputs": {
                "image": ["1", 0],
                "layerdiff_model": ["2", 0],
                "seed": seed,
                "resolution": resolution,
                "num_inference_steps": steps,
            },
        },
        "4": {
            "class_type": "SeeThrough_LoadDepthModel",
            "inputs": {
                "model": DEPTH_MODEL,
                "quant_mode": "none",
                "cache_tag_embeds": True,
                "group_offload": False,
                "auto_download": False,
            },
        },
        "5": {
            "class_type": "SeeThrough_GenerateDepth",
            "inputs": {
                "layers": ["3", 0],
                "depth_model": ["4", 0],
                "seed": seed,
                "resolution_depth": 720,
            },
        },
        "6": {
            "class_type": "SeeThrough_PostProcess",
            "inputs": {"layers_depth": ["5", 0], "tblr_split": True, "use_lama": False},
        },
        "7": {
            "class_type": "SeeThrough_SavePSD",
            "inputs": {"parts": ["6", 0], "filename_prefix": prefix},
        },
        "8": {
            "class_type": "SaveImage",
            "inputs": {"images": ["6", 1], "filename_prefix": prefix + "_preview"},
        },
    }


def qwen21_workflow(image_name: str, prefix: str, resolution: int, steps: int, seed: int) -> dict:
    """Official ComfyUI Qwen Image 2.1 edit path, reduced to one source image."""
    return {
        "1": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "2": {
            "class_type": "UNETLoader",
            "inputs": {"unet_name": QWEN_UNET, "weight_dtype": "default"},
        },
        "3": {
            "class_type": "CLIPLoader",
            "inputs": {"clip_name": QWEN_CLIP, "type": "qwen_image", "device": "default"},
        },
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": QWEN_VAE}},
        "5": {
            "class_type": "TextEncodeQwenImage21",
            "inputs": {
                "clip": ["3", 0],
                "images.image_1": ["1", 0],
                "vae": ["4", 0],
                "prompt": QWEN_PRESERVE_PROMPT,
                "negative_prompt": "",
                "resolution": resolution,
            },
        },
        "6": {
            "class_type": "QwenImage21Cache",
            "inputs": {"model": ["2", 0], "device": "auto", "dtype": "default"},
        },
        "7": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["6", 0],
                "positive": ["5", 0],
                "negative": ["5", 1],
                "latent_image": ["5", 2],
                "seed": seed,
                "steps": steps,
                "cfg": 1.0,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1.0,
            },
        },
        "8": {
            "class_type": "VAEDecode",
            "inputs": {"samples": ["7", 0], "vae": ["4", 0]},
        },
        "9": {
            "class_type": "SaveImage",
            "inputs": {"images": ["8", 0], "filename_prefix": prefix},
        },
    }


def _saved_image(record: dict, node_id: str) -> Path:
    images = record.get("outputs", {}).get(node_id, {}).get("images", [])
    if not images:
        raise RuntimeError("Qwen 2.1 전처리 이미지를 찾을 수 없습니다.")
    item = images[-1]
    folder = COMFY_OUTPUT / item.get("subfolder", "")
    path = (folder / item["filename"]).resolve()
    if not path.is_relative_to(COMFY_OUTPUT.resolve()) or not path.is_file():
        raise RuntimeError("Qwen 2.1 전처리 출력 경로가 올바르지 않습니다.")
    return path


def _run_qwen21(source: Path, job_id: str, resolution: int, steps: int, seed: int) -> Path:
    if not all(path.is_file() for path in QWEN_MODEL_PATHS):
        raise RuntimeError("Qwen 2.1 실험 모델이 아직 설치되지 않았습니다.")
    prefix = f"qwen21_rigging_{job_id}"
    response = requests.post(
        f"{COMFY_URL}/prompt",
        json={"prompt": qwen21_workflow(source.name, prefix, resolution, steps, seed)},
        timeout=60,
    )
    if not response.ok:
        raise RuntimeError("Qwen 2.1 워크플로를 실행할 수 없습니다: " + response.text[:1000])
    record = _wait_for_prompt(response.json()["prompt_id"])
    return _saved_image(record, "9")


def _write_input(job_id: str, image_data: str) -> Path:
    try:
        raw = base64.b64decode(image_data.split(",")[-1], validate=True)
        with Image.open(io.BytesIO(raw)) as opened:
            opened.load()
            image = opened.convert("RGBA")
    except Exception as error:
        raise ValueError("리깅 입력 이미지를 읽을 수 없습니다.") from error
    if image.width * image.height > 24_000_000:
        raise ValueError("리깅 입력은 24MP 이하여야 합니다.")
    INPUT_ROOT.mkdir(parents=True, exist_ok=True)
    path = INPUT_ROOT / f"rigging_{job_id}.png"
    image.save(path)
    return path


def _write_mask(job_id: str, name: str, image_data: str) -> Path:
    try:
        raw = base64.b64decode(image_data.split(",")[-1], validate=True)
        with Image.open(io.BytesIO(raw)) as opened:
            opened.load()
            mask = opened.convert("RGBA")
    except Exception as error:
        raise ValueError(name + " 마스크를 읽을 수 없습니다.") from error
    path = INPUT_ROOT / f"rigging_{job_id}_{name}.png"
    mask.save(path)
    return path


def _wait_for_prompt(prompt_id: str, timeout: int = 3600) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = requests.get(f"{COMFY_URL}/history/{prompt_id}", timeout=30)
        response.raise_for_status()
        record = response.json().get(prompt_id)
        if record:
            status = record.get("status", {})
            if status.get("status_str") == "error":
                messages = status.get("messages", [])
                raise RuntimeError("See-through 처리 실패: " + json.dumps(messages, ensure_ascii=False)[-1000:])
            return record
        time.sleep(4)
    raise TimeoutError("레이어 분리 시간이 60분을 초과했습니다.")


def _latest_layers(prefix: str) -> Path:
    candidates = sorted(COMFY_OUTPUT.glob(prefix + "*_layers.json"), key=lambda p: p.stat().st_mtime)
    if not candidates:
        raise RuntimeError("See-through 레이어 목록이 생성되지 않았습니다.")
    return candidates[-1]


def update_job(job_id: str, **changes) -> None:
    """Replaced by team_server while a queued job is running."""


def run_job(job_id: str, payload: dict) -> None:
    source = None
    qwen_source = None
    mask_paths = {}
    try:
        update_job(job_id, state="uploading", message="리깅 입력 이미지를 준비하는 중")
        source = _write_input(job_id, payload["imageData"])
        for key, name in (("eyeLeftMask", "eye_left"), ("eyeRightMask", "eye_right"),
                          ("eyebrowLeftMask", "eyebrow_left"), ("eyebrowRightMask", "eyebrow_right"),
                          ("mouthMask", "mouth")):
            if name.startswith("eyebrow_") and not payload.get("preserveOriginalEyebrows", True):
                continue
            if payload.get(key):
                mask_paths[name] = _write_mask(job_id, name, payload[key])
        resolution = int(payload.get("resolution", 1024))
        steps = int(payload.get("steps", 30))
        seed = int(payload.get("seed") or secrets.randbelow(2**31))
        prefix = f"rigging_{job_id}"
        separation_backend = payload.get("separationBackend", "standard")
        separation_source = source
        if separation_backend == "qwen21-experimental":
            update_job(job_id, state="preprocessing", message="Qwen 2.1이 원본 파츠와 투명 배경을 보존하는 중")
            qwen_output = _run_qwen21(source, job_id, resolution, min(steps, 25), seed)
            qwen_source = INPUT_ROOT / f"rigging_{job_id}_qwen21.png"
            shutil.copy2(qwen_output, qwen_source)
            separation_source = qwen_source
        record, gemini = {}, None
        if separation_backend == rigging_gemini.BACKEND:
            gemini = rigging_gemini.separate(job_id, source, lambda **changes: update_job(job_id, state="separating", **changes))
        else:
            update_job(job_id, state="separating", message="See-through가 얼굴·눈·입·머리카락 레이어를 분리하는 중")
            response = requests.post(
                f"{COMFY_URL}/prompt",
                json={"prompt": workflow(separation_source.name, prefix, resolution, steps, seed)},
                timeout=60,
            )
            response.raise_for_status()
            prompt_id = response.json()["prompt_id"]
            update_job(job_id, state="separating", message="레이어와 깊이 정보를 생성하는 중", promptId=prompt_id)
            record = _wait_for_prompt(prompt_id)

        update_job(job_id, state="packing", message="PSD와 Unity PNG 패키지를 만드는 중")
        result_dir = RESULT_ROOT / job_id
        result_dir.mkdir(parents=True, exist_ok=True)
        layers_json = gemini["layers"] if gemini else _latest_layers(prefix)
        package_command = [
                str(PYTHON),
                str(PACKAGER),
                str(layers_json),
                "--output-dir",
                str(result_dir),
                "--source-image",
                str(source),
            ]
        if payload.get("eyeInputMode") == "closed-stroke":
            package_command.extend(("--eye-input-mode", "closed-stroke"))
        if payload.get("preserveOriginalEyes", True):
            package_command.append("--preserve-original-eyes")
        if payload.get("eyeLeftAbsent"):
            package_command.append("--eye-left-absent")
        if payload.get("eyeRightAbsent"):
            package_command.append("--eye-right-absent")
        package_command.extend(("--mouth-state", payload.get("mouthState", "closed")))
        for name, option in (("eye_left", "--eye-left-mask"), ("eye_right", "--eye-right-mask"),
                             ("eyebrow_left", "--eyebrow-left-mask"), ("eyebrow_right", "--eyebrow-right-mask"),
                             ("mouth", "--mouth-mask")):
            if name in mask_paths:
                package_command.extend((option, str(mask_paths[name])))
        completed = subprocess.run(
            package_command,
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if completed.returncode:
            raise RuntimeError("Unity 패키지 생성 실패: " + completed.stderr[-1000:])

        preview_records = record.get("outputs", {}).get("8", {}).get("images", [])
        if preview_records:
            preview_source = COMFY_OUTPUT / preview_records[-1]["filename"]
            if preview_source.is_file():
                shutil.copy2(preview_source, result_dir / "preview.png")
        if gemini:
            shutil.copy2(gemini["preview"], result_dir / "preview.png")
            rigging_gemini.apply_pose(result_dir / "manifest.json", gemini["pose"])
        manifest = json.loads((result_dir / "manifest.json").read_text(encoding="utf-8"))
        base = f"/outputs/rigging/{job_id}"
        result = {
            "state": "complete",
            "message": "레이어 초안 생성 완료 · 경계와 누락 파츠를 검수하세요.",
            "qualityStatus": manifest["status"],
            "partCount": len(manifest["parts"]),
            "expressionCount": len(manifest["expressions"]),
            "warnings": manifest["warnings"],
            "expressionSource": manifest.get("expressionSource"),
            "originalEyePreserved": manifest.get("originalEyePreserved", False),
            "originalEyebrowsPreserved": manifest.get("originalEyebrowsPreserved", False),
            "sourceMouthState": manifest.get("sourceMouthState", "closed"),
            "originalMouthPreserved": manifest.get("originalMouthPreserved", False),
            "separationBackend": separation_backend,
            "psd": base + "/character.psd",
            "package": base + "/character-unity-parts.zip",
            "composite": base + "/composite.png",
            "preview": base + "/preview.png" if (result_dir / "preview.png").is_file() else None,
            "manifest": base + "/manifest.json",
            "player": f"/rigging-player/index.html?model={base}/character.psd",
        }
        if gemini:
            result["warnings"] = [*gemini["warnings"], *manifest["warnings"]]
            result["message"] = f"레이어 초안 생성 완료 · Gemini 이미지 {gemini['images']}장 · 이번 비용 약 ${gemini['usd']:.2f}"
            if gemini["warnings"]:
                result["qualityStatus"] = "needs_review"
        update_job(job_id, **result)
    except Exception as error:
        update_job(job_id, state="error", message=str(error))
        raise
    finally:
        if source:
            source.unlink(missing_ok=True)
        if qwen_source:
            qwen_source.unlink(missing_ok=True)
        for mask_path in mask_paths.values():
            mask_path.unlink(missing_ok=True)
