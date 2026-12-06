# -*- coding: utf-8 -*-
"""MinerU 精准解析 API：强制 VLM 高精度 + OCR 解析 Owen Jones《The Grammar of Ornament》(1856)。

流程：本地按 <=200 页切分 -> /api/v4/file-urls/batch 申请上传链接 -> curl PUT 上传
      -> 轮询 /api/v4/extract-results/batch/{batch_id} -> 下载 zip 解压 -> 合并 Markdown。

用法：
  python mineru_vlm_parse.py --test   # 5 页探针，验证参数与全链路
  python mineru_vlm_parse.py          # 全书 612 页，4 个分片
"""
import argparse
import json
import re
import subprocess
import sys
import time
import zipfile
from io import BytesIO
from pathlib import Path
from urllib.request import Request, urlopen

API = "https://mineru.net/api/v4"
ROOT = Path(r"C:\Users\TJW\Desktop\装饰艺术运动")
SRC = Path(r"C:\Users\TJW\Desktop\装饰艺术运动_文献PDF\01_OwenJones_The_Grammar_of_Ornament_1856.pdf")
KEY_FILE = Path(r"C:\Users\TJW\Desktop\世界设计史\api.txt")
WORK = Path(r"C:\Users\TJW\WorkBuddy\2026-12-06-12-44-36\_mineru_work")
DOC_DIR = ROOT / "01_OwenJones_The_Grammar_of_Ornament_1856"
DEST = DOC_DIR / "API_VLM_OCR"
MERGED = DOC_DIR / "OwenJones_Grammar_of_Ornament_1856_全文.md"
POLL_INTERVAL = 30
MAX_POLLS = 360  # 3 小时


def log(msg):
    print(time.strftime("[%H:%M:%S]"), msg, flush=True)


def split_pdf(chunk_size, limit_pages=None, outdir=None):
    from pypdf import PdfReader, PdfWriter

    reader = PdfReader(str(SRC))
    total = len(reader.pages)
    if limit_pages:
        total = min(total, limit_pages)
    outdir = outdir or (WORK / "splits")
    outdir.mkdir(parents=True, exist_ok=True)
    parts = []
    for start in range(0, total, chunk_size):
        end = min(total, start + chunk_size)
        writer = PdfWriter()
        for i in range(start, end):
            writer.add_page(reader.pages[i])
        p = outdir / f"part{len(parts) + 1:02d}_{start + 1:04d}-{end:04d}.pdf"
        with open(p, "wb") as f:
            writer.write(f)
        parts.append({"path": p, "start": start + 1, "end": end, "pages": end - start})
        log(f"切分 {p.name}: {end - start} 页 / {p.stat().st_size / 1024 / 1024:.1f} MB")
    log(f"源文件共 {len(reader.pages)} 页，本次处理 {total} 页，分为 {len(parts)} 片")
    return parts


def request_upload_urls(parts, key):
    payload = {
        # 强制高精度 VLM 模型
        "model_version": "vlm",
        # 扫描版英文文献，指定语言并启动 OCR
        "language": "en",
        "enable_formula": True,
        "enable_table": True,
        "files": [
            {
                "name": p["path"].name,
                "data_id": f"p{i + 1:02d}",
                "is_ocr": True,  # 启动 OCR
            }
            for i, p in enumerate(parts)
        ],
    }
    log("请求参数: " + json.dumps({k: v for k, v in payload.items() if k != "files"}, ensure_ascii=False))
    req = Request(
        API + "/file-urls/batch",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
    )
    with urlopen(req, timeout=60) as r:
        resp = json.load(r)
    if resp.get("code") != 0:
        raise RuntimeError(f"申请上传链接失败: {resp}")
    data = resp["data"]
    log(f"batch_id={data['batch_id']}，获得 {len(data['file_urls'])} 个上传链接")
    return data["batch_id"], data["file_urls"], payload


def upload(parts, urls):
    for p, url in zip(parts, urls):
        ok = False
        for attempt in range(3):
            r = subprocess.run(
                ["curl", "-s", "-o", "NUL", "-w", "%{http_code}", "-T", str(p["path"]), url],
                capture_output=True, text=True, timeout=900,
            )
            code = r.stdout.strip()
            if code == "200":
                ok = True
                log(f"上传 OK  {p['path'].name}")
                break
            log(f"上传重试 {attempt + 1}/3 {p['path'].name}: HTTP {code} {r.stderr[:160]}")
            time.sleep(3)
        if not ok:
            raise RuntimeError("上传失败: " + p["path"].name)


def poll(batch_id, key):
    items = None
    for i in range(MAX_POLLS):
        time.sleep(POLL_INTERVAL)
        try:
            req = Request(
                f"{API}/extract-results/batch/{batch_id}",
                headers={"Authorization": "Bearer " + key},
            )
            with urlopen(req, timeout=60) as r:
                data = json.load(r)
            if data.get("code") != 0:
                log(f"轮询返回异常: {str(data)[:200]}")
                continue
            items = data["data"]["extract_result"]
            parts_info = []
            for it in items:
                ep = it.get("extract_progress") or {}
                if isinstance(ep, str):
                    try:
                        ep = json.loads(ep)
                    except Exception:
                        ep = {}
                parts_info.append(
                    f"{it.get('data_id')}:{it.get('state')}"
                    f"({ep.get('extracted_pages', '-')}/{ep.get('total_pages', '-')})"
                )
            log(f"poll#{i} " + " | ".join(parts_info))
            if all(it.get("state") in ("done", "failed") for it in items):
                break
        except Exception as e:
            log(f"轮询异常(继续): {e}")
    return items or []


def download_and_extract(items, parts, dest):
    dest.mkdir(parents=True, exist_ok=True)
    manifest = []
    for it in items:
        did = str(it.get("data_id", ""))
        m = re.match(r"p(\d+)", did)
        idx = int(m.group(1)) - 1 if m else -1
        part = parts[idx] if 0 <= idx < len(parts) else None
        entry = {
            "data_id": did,
            "state": it.get("state"),
            "err_msg": it.get("err_msg", ""),
            "page_start": part["start"] if part else None,
            "page_end": part["end"] if part else None,
            "full_zip_url": it.get("full_zip_url", ""),
            "dir": "",
        }
        if it.get("state") == "done" and it.get("full_zip_url"):
            name = f"part{idx + 1:02d}_{part['start']:04d}-{part['end']:04d}" if part else did
            d = dest / name
            d.mkdir(parents=True, exist_ok=True)
            try:
                with urlopen(it["full_zip_url"], timeout=600) as r:
                    zbytes = r.read()
                with zipfile.ZipFile(BytesIO(zbytes)) as z:
                    z.extractall(d)
                entry["dir"] = str(d)
                log(f"[OK] {did} -> {d} ({len(zbytes) / 1024 / 1024:.1f} MB zip)")
            except Exception as e:
                entry["state"] = "download_failed"
                entry["err_msg"] = str(e)
                log(f"[下载失败] {did}: {e}")
        else:
            log(f"[失败] {did}: {it.get('state')} {it.get('err_msg', '')}")
        manifest.append(entry)
    (dest / "_parse_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


def merge_markdown(dest, merged_path):
    manifest = json.loads((dest / "_parse_manifest.json").read_text(encoding="utf-8"))
    chunks, used = [], 0
    for e in sorted(manifest, key=lambda x: x["page_start"] or 0):
        if e["state"] != "done" or not e["dir"]:
            continue
        d = Path(e["dir"])
        md_files = sorted(d.rglob("full.md")) or sorted(d.rglob("*.md"))
        if not md_files:
            log(f"未找到 md: {d}")
            continue
        text = md_files[0].read_text(encoding="utf-8", errors="replace")
        rel = d.name
        # 重写图片相对路径，使合并后的引用仍可解析
        text = re.sub(
            r"!\[\]\((?:\./)?(images/[^)]+)\)",
            lambda m: f"![]({rel}/{m.group(1)})",
            text,
        )
        chunks.append(
            f"\n\n<!-- ===== 原书第 {e['page_start']}–{e['page_end']} 页 ({rel}) ===== -->\n\n" + text
        )
        used += 1
    header = (
        "# The Grammar of Ornament — Owen Jones (1856)\n\n"
        "> 来源：Internet Archive 扫描本，共 612 页。\n"
        "> 解析方式：MinerU 精准解析 API，`model_version=vlm`（强制高精度 VLM）、`is_ocr=true`（启动 OCR）、`language=en`。\n"
        "> 因 API 单文件 200 页限制，按页切分为多个分片分别解析后合并；图片路径保留各分片目录。\n\n"
    )
    merged_path.write_text(header + "".join(chunks), encoding="utf-8")
    log(f"合并完成: {merged_path} ({used} 个分片, {merged_path.stat().st_size / 1024:.0f} KB)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="仅解析前 5 页做全链路探针")
    args = ap.parse_args()

    key = KEY_FILE.read_text(encoding="utf-8").strip()
    if args.test:
        parts = split_pdf(5, limit_pages=5, outdir=WORK / "probe_splits")
        dest = WORK / "probe_out"
    else:
        parts = split_pdf(153)
        dest = DEST

    batch_id, urls, payload = request_upload_urls(parts, key)
    upload(parts, urls)
    items = poll(batch_id, key)
    manifest = download_and_extract(items, parts, dest)

    meta = {
        "source": str(SRC),
        "source_total_pages": 612,
        "api": API,
        "batch_id": batch_id,
        "request_payload": payload,
        "finished_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "results": manifest,
    }
    (dest / "_parse_run.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    done = sum(1 for m in manifest if m["state"] == "done")
    log(f"完成: 成功 {done}/{len(parts)}")
    if not args.test and done:
        merge_markdown(dest, MERGED)
    if done < len(parts):
        sys.exit(2)


if __name__ == "__main__":
    main()
