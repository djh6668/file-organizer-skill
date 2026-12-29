"""Local, non-recursive Windows file organizer. Python 3.10+."""
from detect import classify, summary
import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

TYPES = {
    "文档": "doc docx pdf txt md rtf odt",
    "表格": "xls xlsx csv ods",
    "演示": "ppt pptx odp",
    "图片": "jpg jpeg png gif bmp webp heic tif tiff svg",
    "图纸与模型": "dwg dxf skp rvt 3dm blend ifc",
    "音视频": "mp4 mov mkv avi wav mp3 m4a flac",
    "压缩包": "zip rar 7z gz tar",
}
EXT = {e: k for k, values in TYPES.items() for e in values.split()}
EXT["exe"] = "可执行程序"
BAD = stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_SYSTEM | stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_OFFLINE
TAIL = re.compile(r"[\s_.-]*(?:v\d+(?:\.\d+)*|第\d+版|最终版?|终稿|定稿|修改版|副本|copy|\(\d+\)|（\d+）)$", re.I)

def require(test, message):
    if not test:
        raise ValueError(message)

def folder(path):
    p = Path(os.path.abspath(path))
    require(os.name == "nt" and re.fullmatch("[A-Za-z]:", p.drive) and p.name, "请选择 Windows 本地子目录")
    for d in [*reversed(p.parents), p]:
        require(not d.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT, f"拒绝链接路径 {d}")
    require(p.is_dir() and not p.stat().st_file_attributes & BAD, f"目录不可用 {p}")
    return p

def regular(p):
    s = p.lstat()
    return stat.S_ISREG(s.st_mode) and not s.st_file_attributes & BAD and s.st_nlink == 1

def info(p):
    require(regular(p), f"文件不安全 {p}")
    s = p.stat()
    h = hashlib.sha256()
    sample = ""
    with p.open("rb") as f:
        for part in iter(lambda: f.read(1024*1024), b""):
            if f.tell() == len(part) and p.suffix.lower() in (".txt", ".md", ".csv"):
                sample = part[:4096].decode("utf-8-sig", "ignore")
            h.update(part)
    after = p.stat()
    require((s.st_ino,s.st_size,s.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns), f"扫描时文件变化 {p}")
    return [s.st_size, s.st_mtime_ns, h.hexdigest()], sample

def key(p):
    stem = p.stem
    while True:
        new = TAIL.sub("", stem).rstrip(" _-.")
        if not new or new == stem:
            return (stem + p.suffix).casefold()
        stem = new

def exists(p):
    return os.path.lexists(p)

def scan(root,choices=None):
    from local_ai import DOCS,IMAGES
    controls={} if choices is None else choices["items"]
    require(isinstance(controls,dict),"选择格式错误")
    review_edits=choices.get("review",{}) if choices else {}
    require(isinstance(review_edits,dict),"复核格式错误")
    fingerprint=hashlib.sha256()
    eligible=set()
    rows, skipped, reserved = [], [], set()
    review, reasons = {}, {}
    dup, versions = defaultdict(list), defaultdict(list)
    for p in sorted(root.iterdir(), key=lambda f: f.name.casefold()):
        ext = p.suffix.lower()[1:]
        if not regular(p) or p.name.startswith((".", "~", "$")) or ext not in EXT:
            skipped.append(p.name)
            reasons[p.name] = ("子目录" if stat.S_ISDIR(p.lstat().st_mode) else
                               "下载未完成" if ext in ("crdownload","part") else
                               "系统或特殊文件" if not regular(p) else "未支持或临时文件")
            continue
        meta, sample = info(p)
        d = classify(p,EXT[ext],sample)
        d.update(bytes=meta[0],suffix=ext)
        review[p.name]=d
        dup[meta[2]].append(p.name)
        versions[key(p)].append((p.name, meta[2]))
        fid=f"F{len(review):03d}"
        fingerprint.update(json.dumps([p.name,meta,d],sort_keys=True).encode())
        if d["hold"]:
            continue
        eligible.add(fid)
        base=EXT[ext]
        labels=IMAGES if base=="图片" else DOCS if base in ("文档","表格","演示") else {}
        d["options"]=sorted({base,d["category"]}|{base+"-"+label for label in labels if label!="其他"})
        category=controls.get(fid,None if d.get("check") else d["category"])
        if fid in review_edits:
            label,confirmed=review_edits[fid]
            require(label in d["options"] and type(confirmed) is bool and category in (None,label),"复核分类无效")
            d.update(reviewed=confirmed,selected=label)
        if category is None:
            d["excluded"]=True
            continue
        require(category in d["options"],"目标分类不受支持")
        d["selected"]=category
        dest = root / category
        if exists(dest):
            folder(dest)
        target = dest / p.name
        i = 1
        while target in reserved or exists(target):
            target = dest / f"{p.stem} ({i}){p.suffix}"
            i += 1
        reserved.add(target)
        rows.append([p.name, category, target.name, meta])
    stamp=fingerprint.hexdigest()
    if choices is not None:
        require(choices["stamp"]==stamp and (not review_edits or set(review_edits)==eligible) and set(controls)==eligible,"选择与当前扫描不符，请刷新")
    return dict(stamp=stamp,choices=choices,review=review,reasons=reasons,root=str(root), files=rows, skipped=skipped,
                duplicates=[v for v in dup.values() if len(v)>1],
                versions=[[n for n,h in v] for v in versions.values() if len({h for n,h in v})>1])

def token(plan):
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()[:24]

def run(root, job, mode, approval=None,choices=None):
    require(mode in ("preview","apply","undo"), "未知操作")
    root = folder(root)
    job = Path(os.path.abspath(job))
    require(job.name and job != root and root not in job.parents, "记录目录必须在扫描目录外")
    folder(job.parent)
    manifest = job / "plan.json"
    log = job / "moves.jsonl"
    if mode == "preview":
        plan = scan(root,choices)
        job.mkdir()
        manifest.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        lines = [str(root), "计划移动 %d 个文件" % len(plan["files"])]
        for name, cat, new, meta in plan["files"]:
            lines.append(f"{name}  →  {cat}\\{new}  ({meta[0]} 字节)")
        lines.append("\n仅检查，保留原位")
        for n,d in plan["review"].items():
            if d["hold"]:
                lines.append(f"{n}  |  {d['category']}  |  {d['format']}  |  {d['evidence']}")
        lines.append(f"\n重复副本合计 {summary(plan)['重复副本字节']} 字节，未删除")
        for title, field in [("相同内容，全部保留","duplicates"), ("疑似版本，需人工判断","versions"), ("跳过","skipped")]:
            lines += ["\n"+title] + [" | ".join(v) if isinstance(v,list) else v for v in plan[field]]
        (job/"预览.txt").write_text("\n".join(lines), encoding="utf-8-sig")
        from preview import render
        (job/"交互预览.html").write_text(render(plan,private=True),encoding="utf8")
        return token(plan)
    folder(job)
    require(regular(manifest), "计划文件异常")
    plan = json.loads(manifest.read_text(encoding="utf-8"))
    require(token(plan)==approval and plan["root"]==str(root), "确认码或目录不符")
    undo = mode == "undo"
    if not undo:
        require(not exists(log) and scan(root,plan.get("choices"))==plan, "计划已使用或目录变化，请重新预览")
    else:
        require(regular(log), "缺少执行记录")
        done = set()
        for line in log.read_text(encoding="utf-8").splitlines():
            action, src, dst = json.loads(line)
            if action == "apply":
                done.add((Path(src),Path(dst)))
            elif action == "pending" and not exists(Path(src)) and exists(Path(dst)):
                if Path(src).parent == root:
                    done.add((Path(src),Path(dst)))
                else:
                    done.discard((Path(dst),Path(src)))
            elif action == "undo":
                done.discard((Path(dst),Path(src)))
    moves = []
    for old, cat, new, meta in plan["files"]:
        require(all(Path(n).name==n and n not in ("",".","..") and ":" not in n for n in (old,cat,new)), "路径异常")
        a,b = root/old,root/cat/new
        if exists(b.parent):
            folder(b.parent)
        if undo:
            if (a,b) not in done:
                continue
            a,b = b,a
        require(not exists(b) and (not undo or info(a)[0]==meta), f"文件变化或目标冲突 {a} → {b}")
        moves.append((a,b,meta))
    with log.open("a" if undo else "x", encoding="utf-8") as f:
        for a,b,meta in (reversed(moves) if undo else moves):
            folder(root)
            if not undo:
                b.parent.mkdir(exist_ok=True)
            folder(a.parent)
            folder(b.parent)
            require(info(a)[0]==meta, f"文件变化 {a}")
            f.write(json.dumps(["pending",str(a),str(b)], ensure_ascii=False)+"\n")
            f.flush()
            os.fsync(f.fileno())
            a.rename(b)  # Windows fails if destination exists.
            f.write(json.dumps([mode,str(a),str(b)], ensure_ascii=False)+"\n")
            f.flush()
            os.fsync(f.fileno())
    return len(moves)

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=["audit","preview","apply","undo"])
    cli.add_argument("root")
    cli.add_argument("job", nargs="?")
    cli.add_argument("--confirm")
    cli.add_argument("--choices")
    cli.add_argument("--html")
    args = cli.parse_args()
    try:
        if args.mode=="audit":
            root=folder(args.root)
            plan=scan(root)
            if args.html:
                from preview import render
                target=Path(args.html).absolute()
                parent=folder(target.parent)
                require(root!=parent and root not in parent.parents,"报告必须在源目录外")
                with target.open("x",encoding="utf8") as f:
                    f.write(render(plan))
            print(json.dumps(summary(plan),ensure_ascii=False,indent=2))
        elif not args.job:
            cli.error("需要独立记录目录")
        else:
            require(not args.choices or args.mode=="preview","只允许预览读取选择")
            edits=json.loads(Path(args.choices).read_text(encoding="utf-8-sig")) if args.choices else None
            print(run(args.root,args.job,args.mode,args.confirm,edits))
    except (OSError,ValueError,KeyError,TypeError) as e:
        sys.exit("只读检查中止，文件不可读或路径异常" if args.mode=="audit" else f"已停止，检查计划与记录后再继续。{e}")



