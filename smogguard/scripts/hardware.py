import json, platform, sys, shutil, subprocess, time
from pathlib import Path
import numpy as np, psutil, torch, xgboost as xgb, catboost as cb


def smi(*args):
    return subprocess.check_output(["nvidia-smi", *args], text=True)


Path("reports/nvidia.txt").write_text(smi())
r = dict(
    os=platform.platform(),
    cpu=subprocess.check_output(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            "(Get-CimInstance Win32_Processor).Name",
        ],
        text=True,
    ).strip(),
    threads=psutil.cpu_count(),
    ram=psutil.virtual_memory().total,
    available=psutil.virtual_memory().available,
    disk_free=shutil.disk_usage(".").free,
    python=sys.version,
    torch=torch.__version__,
    cuda=torch.version.cuda,
    available_cuda=torch.cuda.is_available(),
    driver=smi("--query-gpu=driver_version", "--format=csv,noheader").strip(),
)
assert r["available_cuda"]
r.update(
    gpu=torch.cuda.get_device_name(),
    vram=torch.cuda.get_device_properties(0).total_memory,
)
a = torch.ones(1024, 1024, device="cuda")
r["matmul"] = float((a @ a)[0, 0])
assert r["matmul"] == 1024
x = np.arange(512, dtype=np.float32).reshape(128, 4)
y = np.arange(128) % 7
for k, m in [
    ("xgboost", xgb.XGBRegressor(n_estimators=5, tree_method="hist", device="cuda")),
    (
        "catboost",
        cb.CatBoostRegressor(
            iterations=5,
            task_type="GPU",
            devices="0",
            verbose=False,
            allow_writing_files=False,
        ),
    ),
]:
    t = time.perf_counter()
    m.fit(x, y)
    if k == "xgboost":
        assert (
            "cuda"
            in json.loads(m.get_booster().save_config())["learner"]["generic_param"][
                "device"
            ]
        )
    else:
        assert m.get_all_params()["task_type"] == "GPU"
    r[k] = dict(device="GPU", seconds=time.perf_counter() - t)
r["memory"] = smi("--query-gpu=memory.used", "--format=csv,noheader").strip()
print(r)
Path("reports/gpu.json").write_text(json.dumps(r, indent=2))
