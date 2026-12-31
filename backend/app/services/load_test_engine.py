"""接口压测引擎：正常负载、峰值负载、持续负载

- normal    正常负载：固定并发，压完指定总请求数
- peak      峰值负载：并发从 1 逐步爬坡到目标并发（爬坡时长可配），再压完指定总请求数
- sustained 持续负载：固定并发，在指定时长内持续发送请求

任务在后台线程中执行，前端轮询任务快照获取实时指标。
"""
import json
import math
import threading
import time
import uuid
from datetime import datetime

import requests

MAX_LATENCY_SAMPLES = 100000
MAX_ERROR_KEYS = 20
MAX_TASKS = 30


def _now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _percentile(sorted_vals, p):
    if not sorted_vals:
        return 0
    idx = int(math.ceil(p / 100.0 * len(sorted_vals))) - 1
    return sorted_vals[max(0, min(idx, len(sorted_vals) - 1))]


def _int_field(payload, key, default, low, high, label):
    raw = payload.get(key)
    if raw is None or raw == "":
        raw = default
    try:
        val = int(raw)
    except (TypeError, ValueError):
        raise ValueError(f"{label}必须为整数")
    if val < low or val > high:
        raise ValueError(f"{label}需在 {low} ~ {high} 之间")
    return val


def normalize_config(payload: dict) -> dict:
    """校验并归一化压测配置"""
    payload = payload or {}
    test_type = (payload.get("test_type") or "normal").lower()
    if test_type not in ("normal", "peak", "sustained"):
        raise ValueError("压测类型不合法，仅支持正常负载 / 峰值负载 / 持续负载")

    method = (payload.get("method") or "GET").upper()
    if method not in ("GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"):
        raise ValueError("请求方法不合法")

    url = (payload.get("url") or "").strip()
    if not url.lower().startswith(("http://", "https://")):
        raise ValueError("请填写完整接口地址（以 http:// 或 https:// 开头）")

    headers = payload.get("headers") or {}
    params = payload.get("params") or {}
    if not isinstance(headers, dict):
        raise ValueError("请求头格式不合法")
    if not isinstance(params, dict):
        raise ValueError("查询参数格式不合法")

    body_type = (payload.get("body_type") or "none").lower()
    if body_type not in ("none", "json", "raw"):
        raise ValueError("请求体类型不合法")
    body = payload.get("body")
    if body_type == "json" and body:
        try:
            json.loads(body)
        except (TypeError, ValueError):
            raise ValueError("请求体不是合法的 JSON")

    concurrency = _int_field(payload, "concurrency", 10, 1, 200, "并发数")
    timeout = _int_field(payload, "timeout", 10, 1, 120, "请求超时")
    thread_interval_ms = _int_field(payload, "thread_interval_ms", 0, 0, 10000, "线程启动间隔")
    total_requests = None
    duration = None
    ramp_seconds = 0
    if test_type in ("normal", "peak"):
        total_requests = _int_field(payload, "total_requests", 100, 1, 200000, "总请求数")
    else:
        duration = _int_field(payload, "duration", 60, 1, 3600, "持续时长")
    if test_type == "peak":
        ramp_seconds = _int_field(payload, "ramp_seconds", 10, 0, 600, "爬坡时长")

    return {
        "test_type": test_type,
        "method": method,
        "url": url,
        "headers": headers,
        "params": params,
        "body_type": body_type,
        "body": body if body_type != "none" else None,
        "concurrency": concurrency,
        "timeout": timeout,
        "thread_interval_ms": thread_interval_ms,
        "total_requests": total_requests,
        "duration": duration,
        "ramp_seconds": ramp_seconds,
    }


class LoadTestTask:
    """单次压测任务"""

    def __init__(self, config: dict):
        self.id = uuid.uuid4().hex[:12]
        self.config = config
        self.created_at = _now_str()
        self.started_at = None
        self.finished_at = None
        self.status = "created"  # created/running/stopping/finished/stopped/failed
        self.error = None

        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.stop_requested = False

        self.sent = 0
        self.completed = 0
        self.success = 0
        self.failed = 0
        self.latencies = []
        self.status_dist = {}
        self.errors = {}
        self.timeline = {}  # second -> [count, sum_ms, errors, success]
        self.threads_info = []  # 每个线程的实际启动时间与发送量
        self.started_perf = None
        self.finished_perf = None

        self.thread = None
        # 请求相关参数只构建一次
        self.method = config["method"]
        self.url = config["url"]
        self.kwargs = {
            "headers": config["headers"],
            "params": config["params"],
            "timeout": config["timeout"],
        }
        if config["body_type"] == "json":
            self.kwargs["json"] = json.loads(config["body"]) if config["body"] else {}
        elif config["body_type"] == "raw":
            self.kwargs["data"] = (config["body"] or "").encode("utf-8")

    # ==================== 执行 ====================
    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        try:
            self.started_at = _now_str()
            self.started_perf = time.perf_counter()
            self.status = "running"
            cfg = self.config
            concurrency = cfg["concurrency"]
            test_type = cfg["test_type"]
            deadline = (time.perf_counter() + cfg["duration"]) if test_type == "sustained" else None
            ramp = cfg["ramp_seconds"] if test_type == "peak" else 0
            interval = cfg["thread_interval_ms"] / 1000.0
            # 正常 / 峰值负载按并发数均分总请求数，确保每个 worker 都真实参与施压
            quotas = None
            if test_type in ("normal", "peak"):
                base, rem = divmod(cfg["total_requests"], concurrency)
                quotas = [base + (1 if i < rem else 0) for i in range(concurrency)]

            self.threads_info = [{"index": i + 1, "start_offset_ms": None, "requests": 0}
                                 for i in range(concurrency)]
            workers = []
            for i in range(concurrency):
                ramp_delay = ramp * i / float(concurrency - 1) if ramp > 0 and concurrency > 1 else 0
                # 每个线程按“线程启动间隔”错峰启动；峰值负载同时受爬坡时长约束
                delay = max(ramp_delay, interval * i)
                quota = quotas[i] if quotas is not None else None
                t = threading.Thread(target=self._worker, args=(i, quota, delay), daemon=True)
                t.start()
                workers.append(t)

            if deadline is not None:
                while not self.stop_event.is_set() and time.perf_counter() < deadline:
                    time.sleep(0.1)
                self.stop_event.set()

            for t in workers:
                t.join()

            self.finished_perf = time.perf_counter()
            self.finished_at = _now_str()
            self.status = "stopped" if self.stop_requested else "finished"
        except Exception as e:  # noqa
            self.error = f"{type(e).__name__}: {e}"
            self.finished_at = _now_str()
            self.finished_perf = time.perf_counter()
            self.status = "failed"
            self.stop_event.set()

    def _worker(self, index, quota, start_delay):
        if start_delay and self.stop_event.wait(start_delay):
            return
        with self.lock:
            if self.stop_event.is_set():
                return
            self.threads_info[index]["start_offset_ms"] = int(
                (time.perf_counter() - self.started_perf) * 1000)
        session = requests.Session()
        sent = 0
        try:
            while not self.stop_event.is_set():
                if quota is not None and sent >= quota:
                    return
                with self.lock:
                    self.sent += 1
                    self.threads_info[index]["requests"] += 1
                sent += 1
                begin = time.perf_counter()
                status = None
                err = None
                try:
                    resp = session.request(self.method, self.url, **self.kwargs)
                    status = resp.status_code
                    resp.close()
                except requests.exceptions.RequestException as e:
                    err = str(e)[:200] or type(e).__name__
                except Exception as e:  # noqa
                    err = f"{type(e).__name__}: {e}"[:200]
                elapsed = int((time.perf_counter() - begin) * 1000)
                self._record(status, elapsed, err)
        finally:
            session.close()

    def _record(self, status, elapsed, err):
        ok = status is not None and 200 <= status < 400
        second = int(time.perf_counter() - self.started_perf)
        with self.lock:
            self.completed += 1
            if ok:
                self.success += 1
            else:
                self.failed += 1
            if len(self.latencies) < MAX_LATENCY_SAMPLES:
                self.latencies.append(elapsed)
            code = str(status) if status is not None else "ERR"
            self.status_dist[code] = self.status_dist.get(code, 0) + 1
            if err:
                if err in self.errors or len(self.errors) < MAX_ERROR_KEYS:
                    self.errors[err] = self.errors.get(err, 0) + 1
            bucket = self.timeline.setdefault(second, [0, 0, 0, 0])
            bucket[0] += 1
            bucket[1] += elapsed
            bucket[2] += 0 if ok else 1
            bucket[3] += 1 if ok else 0

    def stop(self):
        if self.status in ("finished", "stopped", "failed"):
            return False
        self.stop_requested = True
        self.status = "stopping"
        self.stop_event.set()
        return True

    # ==================== 快照 ====================
    def _progress(self):
        cfg = self.config
        if self.started_perf is None:
            return {"sent": 0, "completed": 0, "total": cfg["total_requests"],
                    "elapsed": 0, "duration": cfg["duration"], "percent": 0}
        elapsed = (self.finished_perf or time.perf_counter()) - self.started_perf
        if cfg["test_type"] == "sustained":
            total = None
            percent = min(100, elapsed / float(cfg["duration"]) * 100) if cfg["duration"] else 0
        else:
            total = cfg["total_requests"]
            percent = self.completed / float(total) * 100 if total else 0
        return {
            "sent": self.sent,
            "completed": self.completed,
            "total": total,
            "elapsed": round(elapsed, 1),
            "duration": cfg["duration"],
            "percent": round(min(percent, 100), 1),
        }

    def snapshot(self):
        with self.lock:
            latencies = sorted(self.latencies)
            completed = self.completed
            success = self.success
            failed = self.failed
            status_dist = dict(self.status_dist)
            errors = sorted(self.errors.items(), key=lambda kv: kv[1], reverse=True)[:10]
            timeline = [
                {
                    "second": sec,
                    "qps": val[0],
                    "avg_ms": round(val[1] / val[0], 1) if val[0] else 0,
                    "errors": val[2],
                    "success": val[3],
                }
                for sec, val in sorted(self.timeline.items())
            ]
            threads = [dict(t) for t in self.threads_info]
            progress = self._progress()

        elapsed = progress["elapsed"] or 0
        duration_used = max(elapsed, 0.001)
        metrics = {
            "total": completed,
            "success": success,
            "failed": failed,
            "success_rate": round(success / completed * 100, 2) if completed else 0,
            "qps": round(completed / duration_used, 2),
            "avg_ms": round(sum(latencies) / len(latencies), 1) if latencies else 0,
            "min_ms": latencies[0] if latencies else 0,
            "max_ms": latencies[-1] if latencies else 0,
            "p50_ms": _percentile(latencies, 50),
            "p90_ms": _percentile(latencies, 90),
            "p95_ms": _percentile(latencies, 95),
            "p99_ms": _percentile(latencies, 99),
        }
        return {
            "id": self.id,
            "status": self.status,
            "error": self.error,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "config": self.config,
            "progress": progress,
            "metrics": metrics,
            "status_dist": [{"code": k, "count": v}
                            for k, v in sorted(status_dist.items(), key=lambda kv: kv[1], reverse=True)],
            "errors": [{"message": k, "count": v} for k, v in errors],
            "timeline": timeline,
            "threads": threads,
        }


# ==================== 任务注册表 ====================
_tasks = {}
_registry_lock = threading.Lock()


def _prune():
    """仅保留最近 MAX_TASKS 个任务，优先淘汰已结束的旧任务"""
    if len(_tasks) <= MAX_TASKS:
        return
    finished = [(tid, t) for tid, t in _tasks.items()
                if t.status in ("finished", "stopped", "failed")]
    finished.sort(key=lambda kv: kv[1].created_at)
    while len(_tasks) > MAX_TASKS and finished:
        tid, _ = finished.pop(0)
        _tasks.pop(tid, None)


def start_task(payload: dict) -> LoadTestTask:
    config = normalize_config(payload)
    task = LoadTestTask(config)
    with _registry_lock:
        _prune()
        _tasks[task.id] = task
    task.start()
    return task


def get_task(task_id: str):
    with _registry_lock:
        return _tasks.get(task_id)
