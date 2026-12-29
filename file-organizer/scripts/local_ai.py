from pathlib import Path
from functools import lru_cache
import sys
import hashlib
import re

ROOT=Path(__file__).resolve().parents[2]
MODELS=ROOT/"models"
sys.path.insert(0,str(ROOT/"lib"))
HASHES={
"tokenizer.json":"f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd",
"model_quantized.onnx":"0898a3facfdb27f0a041e57649b4989cfd094e4a0040d6ae75ed69917dfc7328",
"text_tokenizer.json":"b60b6b43406a48bf3638526314f3d232d97058bc93472ff2de930d43686fa441",
"text_model_quantized.onnx":"66fc00f5f29afcaff34092e1bdd20008ca3918265a82fb9695a551e510cc4ebc"}
IMAGES={
"建筑外观":"a photo of a building exterior and architectural facade",
"室内空间":"a photo of an interior room with furniture",
"建筑图纸":"an architectural floor plan blueprint or technical line drawing",
"建筑模型":"an architectural scale model of a building",
"界面截图":"a screenshot of a computer software or phone app interface",
"文档扫描":"a scanned page of printed chinese text or a table",
"海报展板":"a graphic design poster with text and illustrations",
"人物照片":"a photograph of people or a portrait",
"自然风景":"a landscape photograph of mountains trees or water",
"街景":"a street photograph of a city with roads and cars",
"食物":"a photo of food on a plate",
"插画":"a cartoon illustration or digital artwork",
"物品照片":"a photo of an everyday object or product",
"其他":"an abstract image or pattern"}
DOCS={
"报销流程":"经费申请与财务报销办理指南，如何提交凭证、审批和领取款项",
"票据":"增值税电子发票，购买方销售方税号，金额税额与价税合计",
"名单":"参加人员登记表，序号、姓名、班级、学号、联系方式",
"简历":"个人求职经历、教育背景、工作经历、专业技能与自我评价",
"课程":"课程复习资料与练习试题，参考答案、解题步骤、考试知识要点",
"论文":"学术研究摘要、关键词、实验方法、研究结果、结论与参考文献",
"会议":"会议纪要、参会人员、讨论事项、决议、负责人和下次安排",
"建筑设计":"建筑项目设计任务书，基地面积、功能分区、平面立面剖面与规划指标",
"合同":"双方合同协议，甲方乙方责任义务、违约条款、签章与有效期限",
"其他":"普通日常记录、杂项信息、其他内容"}

def checked(name):
    path=MODELS/name
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(1048576),b""):
            h.update(block)
    if h.hexdigest()!=HASHES[name]:
        raise ValueError("模型摘要不匹配")
    return str(path)

@lru_cache(maxsize=2)
def engine(prefix):
    import onnxruntime as ort
    from tokenizers import Tokenizer
    config=ort.SessionOptions()
    config.intra_op_num_threads=3
    config.inter_op_num_threads=1
    config.add_session_config_entry("session.intra_op.allow_spinning","0")
    tok=Tokenizer.from_file(checked(prefix+"tokenizer.json"))
    tok.enable_truncation(max_length=128 if prefix else 77)
    tok.enable_padding(pad_id=1 if prefix else 49407)
    return ort.InferenceSession(checked(prefix+"model_quantized.onnx"),config,providers=["CPUExecutionProvider"]),tok

def inputs(tok,strings):
    import numpy as np
    enc=tok.encode_batch(list(strings))
    return dict(input_ids=np.array([x.ids for x in enc],dtype=np.int64),
                attention_mask=np.array([x.attention_mask for x in enc],dtype=np.int64))

def picture(p):
    import numpy as np
    from PIL import Image,ImageOps
    model,tok=engine("")
    with Image.open(p) as src:
        if src.width*src.height>40000000:
            raise ValueError("图片过大")
        im=ImageOps.exif_transpose(src).convert("RGB")
        im.thumbnail((224,224),Image.Resampling.LANCZOS)
        im=ImageOps.pad(im,(224,224),color=(123,117,104))
    x=(np.asarray(im)/255.-[.48145466,.4578275,.40821073])/[.26862954,.26130258,.27577711]
    feed=inputs(tok,IMAGES.values())
    feed["pixel_values"]=x.transpose(2,0,1)[None].astype("float32")
    scores=model.run(["logits_per_image"],feed)[0][0]
    return ranking(IMAGES,scores,2.0)

def ranking(labels,scores,limit):
    i,j=scores.argsort()[-2:][::-1]
    names=list(labels)
    gap=float(scores[i]-scores[j])
    return names[i],names[j],gap>=limit and names[i]!="其他"

def document(text):
    import numpy as np
    model,tok=engine("text_")
    text=re.sub(r"\s+"," ",text).strip()
    chunks=[text[i:i+100] for i in range(0,min(800,len(text)),100)]
    feed=inputs(tok,[*DOCS.values(),*chunks])
    feed["token_type_ids"]=np.zeros_like(feed["input_ids"])
    mask=feed["attention_mask"][:,:,None]
    vectors=(model.run(None,feed)[0]*mask).sum(1)/mask.sum(1)
    vectors/=np.maximum(np.linalg.norm(vectors,axis=1,keepdims=True),1e-9)
    scores=(vectors[:len(DOCS)]@vectors[len(DOCS):].T).mean(1)
    a,b,ok=ranking(DOCS,scores,.065)
    return a,b,ok and max(scores)>=.38

def enrich(p,d,base,sample):
    if d["hold"]:
        return d
    image=base=="图片" and d["format"] in ("jpg","png","webp","bmp","gif")
    if d["format"]=="pdf" and len(sample.strip())<16:
        d["check"]=True
        d["reader"]="扫描件需复核"
        try:
            import subprocess
            sample=subprocess.check_output([sys.executable,"-B",str(Path(__file__).with_name("pdf_ocr.py")),str(p)],
                timeout=25,stderr=subprocess.DEVNULL,encoding="utf8",creationflags=subprocess.CREATE_NO_WINDOW)
            if sample:
                d["reader"]="本地 OCR"
        except Exception:
            d["reader"]="无正文或 OCR 不可用"
    if not image and (base not in ("文档","表格","演示") or len(sample.strip())<16):
        return d
    try:
        a,b,clear=picture(p) if image else document(sample)
    except Exception as e:
        d.update(reader="模型或内容不可用："+type(e).__name__,check=True)
        return d
    d.update(model="CLIP" if image else "MiniLM",suggestion=base+"-"+a,second=base+"-"+b)
    conflict=not image and d["category"] not in (base,d["suggestion"])
    d["check"]=bool(d.get("check") or not clear or conflict)
    if not d["check"]:
        d.update(category=d["suggestion"],evidence="画面分析" if image else "正文语义")
    return d

