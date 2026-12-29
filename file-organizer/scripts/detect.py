"""Read-only local evidence for the organizer. No extraction or execution."""
import contextlib
import io
import re
import warnings
import zipfile
from collections import Counter
from xml.etree import ElementTree as ET

OFFICE = {"pptx":"ppt/presentation.xml","docx":"word/document.xml","xlsx":"xl/workbook.xml"}
ALIASES = {"jpeg":"jpg","tif":"tiff"}
CHECK = set(OFFICE) | {"jpg","png","gif","bmp","webp","pdf","zip","exe","rar","7z"}
RULES = [
    ("报销流程",r"报销.{0,5}(流程|说明|指南|制度|教程|培训)"),
    ("名单",r"名单|花名册"),("简历",r"简历|求职|\bresume\b"),
    ("票据",r"发票|收据|报销单"),("课程",r"作业|课程|试卷|复习"),
    ("论文",r"论文|毕业设计"),("会议",r"会议纪要|会议记录")]

def signature(p):
    with p.open("rb") as f:
        b=f.read(64)
        if b.startswith(b"MZ") and len(b)==64:
            offset=int.from_bytes(b[60:64],"little")
            if 64<=offset<=p.stat().st_size-24:
                f.seek(offset)
                if f.read(4)==b"PE\0\0":
                    return "exe"
        if b[:4]==b"RIFF" and b[8:12]==b"WEBP":
            return "webp"
        for magic,typ in [(b"\xff\xd8\xff","jpg"),(b"\x89PNG\r\n\x1a\n","png"),
                          (b"%PDF-","pdf"),(b"GIF87a","gif"),(b"GIF89a","gif"),
                          (b"BM","bmp"),(b"PK\x03\x04","zip"),(b"PK\x05\x06","zip"),
                          (b"Rar!\x1a\x07","rar"),(b"7z\xbc\xaf\x27\x1c","7z")]:
            if b.startswith(magic):
                return typ
    return ""

def office(p):
    with zipfile.ZipFile(p) as z:
        names=set(z.namelist())
        kind=next((k for k,v in OFFICE.items() if v in names and "[Content_Types].xml" in names),"zip")
        if kind=="zip":
            return kind,""
        texts=[]
        for n in sorted(names):
            if not re.fullmatch(r"word/document.xml|ppt/slides/slide[1-8].xml|xl/sharedStrings.xml|xl/worksheets/sheet1.xml",n):
                continue
            if z.getinfo(n).file_size>1024*1024:
                continue
            data=z.read(n)
            if b"<!DOCTYPE" in data.upper() or b"\x00" in data:
                continue
            texts.append(" ".join(e.text or "" for e in ET.fromstring(data).iter() if e.tag.endswith("}t"))[:4096])
        return kind,"\n".join(texts)

def extra(p,actual):
    # Optional readers never send file content to the report.
    with warnings.catch_warnings(),contextlib.redirect_stderr(io.StringIO()):
        warnings.simplefilter("error")
        if actual=="pdf" and p.stat().st_size<=8*1024*1024:
            from pypdf import PdfReader
            with p.open("rb") as f:
                doc=PdfReader(f,strict=True)
                if not doc.is_encrypted and len(doc.pages):
                    return " ".join(doc.pages[i].extract_text()[:1200] for i in range(min(3,len(doc.pages))))
        if actual in ("jpg","png"):
            from PIL import Image
            with Image.open(p) as im:
                if im.getexif().get(272):
                    return "EXIF"
    return ""

def classify(p,base,sample):
    from local_ai import enrich
    ext=p.suffix[1:].lower()
    ext=ALIASES.get(ext,ext)
    actual=signature(p)
    result={"category":base,"format":actual or "未验证","evidence":"扩展名","hold":False}
    def set_result(category,reason,hold=False):
        result.update(category=category,evidence=reason,hold=hold)
        return enrich(p,result,base,sample)
    if actual=="zip":
        try:
            actual,sample=office(p)
            result["format"]=actual
        except Exception:
            return set_result(base,"容器无法核验",True)
    if actual and actual!=ext:
        return set_result(base,"格式不符",True)
    if ext in CHECK and not actual:
        return set_result(base,"文件头无法确认",True)
    if ext=="exe":
        setup=re.search(r"setup|install|installer|安装包|安装程序",p.stem,re.I)
        return set_result("安装包候选" if setup else "可执行程序","PE 文件头与名称",True)
    if actual:
        result["evidence"]="文件头"
    if actual in ("jpg","png","pdf"):
        try:
            sample=extra(p,actual)
        except Exception:
            result["reader"]="未能读取辅助信息"
    if base=="图片":
        if re.search(r"截图|screenshot|屏幕快照",p.stem,re.I):
            return set_result("图片-截图","名称")
        if re.search("建筑|立面|平面图|剖面图|效果图",p.stem):
            return set_result("图片-建筑参考候选","名称")
        if sample=="EXIF":
            return set_result("图片-相机照片","相机元数据")
        if re.fullmatch(r"(IMG|DSC)[_-]?\d+",p.stem,re.I):
            return set_result("图片-照片候选","名称")
        return enrich(p,result,base,sample)
    for label,pattern in RULES:
        name=bool(re.search(pattern,p.stem,re.I))
        content=bool(re.search(pattern,sample,re.I))
        if name or content:
            return set_result(base+"-"+label,"名称与内容" if name and content else "名称" if name else "内容")
    return enrich(p,result,base,sample)

def summary(plan):
    rows=plan["review"]
    index={name:f"F{i:03d}" for i,name in enumerate(rows,1)}
    def groups(field):
        return [[index[n] for n in group] for group in plan[field]]
    return {"识别":len(rows),"识别字节":sum(d["bytes"] for d in rows.values()),
            "可计划":len(plan["files"]),"保留原位":sum(d["hold"] for d in rows.values()),
            "分类":dict(Counter(d["category"] for d in rows.values())),
            "保留原因":dict(Counter(d["evidence"] for d in rows.values() if d["hold"])),
            "跳过":dict(Counter(plan["reasons"].values())),
            "相同内容":groups("duplicates"),"疑似版本":groups("versions"),
            "重复副本字节":sum(rows[g[0]]["bytes"]*(len(g)-1) for g in plan["duplicates"]),
            "明细":[dict(id=index[n],**d) for n,d in rows.items()]}

