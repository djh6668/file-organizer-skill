import base64
import io
import json
from pathlib import Path
from detect import summary

def add_picture(path,d):
    if d["format"] not in {"jpg","jpeg","png","webp","bmp","gif","tiff"} or not d["category"].startswith("图片"):
        return
    from organize import regular
    try:
        from PIL import Image,ImageOps
        if not regular(path) or path.stat().st_size!=d["bytes"]:
            raise ValueError
        with Image.open(path,formats=["JPEG","PNG","WEBP","BMP","GIF","TIFF"]) as src:
            if src.width*src.height>40000000:
                raise ValueError
            src.draft("RGB",(1400,1400))
            src.thumbnail((1400,1400),Image.Resampling.LANCZOS)
            im=ImageOps.exif_transpose(src).convert("RGBA")
            bg=Image.new("RGB",im.size,"white")
            bg.paste(im,mask=im.getchannel("A"))
            for key,size in (("large",1400),("thumb",216)):
                bg.thumbnail((size,size),Image.Resampling.LANCZOS)
                buf=io.BytesIO()
                bg.save(buf,"JPEG",quality=82)
                d[key]=base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        d["unavailable"]=True

def render(plan,private=False):
    s=summary(plan)
    rows=s["明细"]
    if private:
        for d,n in zip(rows,plan["review"]):
            d["name"]=n
            add_picture(Path(plan["root"])/n,d)
    data=dict(stamp=plan["stamp"],rows=rows,private=private,duplicates=s["相同内容"],versions=s["疑似版本"],skip=s["跳过"])
    page=Path(__file__).with_name("preview.html").read_text(encoding="utf8")
    return page.replace("@DATA@",json.dumps(data,ensure_ascii=False).replace("<",r"\u003c"))

