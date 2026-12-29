import unittest,sys,uuid,io,base64,json
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import launch
from preview import render
import organize as o

class Review(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=Path(__file__).resolve().parent/"work"/uuid.uuid4().hex
        cls.r.mkdir(parents=True)
        cls.src=cls.r/"照片 & 私密.jpg"
        exif=Image.Exif()
        exif[274]=6
        exif[270]="PRIVATE"
        Image.new("RGB",(1800,900)).save(cls.src,exif=exif)
        (cls.r/"bad.jpg").write_bytes(b"bad")
        cls.plan=o.scan(cls.r)
        cls.html=render(cls.plan,True)
        cls.data=json.loads(cls.html.split("const data=",1)[1].split(", $=id",1)[0])
        cls.d=next(d for d in cls.data["rows"] if d["name"]==cls.src.name)
    def edits(self):
        i=self.d["id"]
        return dict(stamp=self.plan["stamp"],items={i:None},review={i:["图片-建筑图纸",True]})
    def test_sizes(self):
        for k,size in [("thumb",216),("large",1400)]:
            with Image.open(io.BytesIO(base64.b64decode(self.d[k]))) as im:
                self.assertEqual(im.size,(size//2,size))
                self.assertFalse(im.getexif())
    def test_anonymous(self):
        public=render(self.plan)
        self.assertNotIn(self.src.name,public)
        self.assertNotIn(self.d["thumb"],public)
        self.assertNotIn(self.d["large"],public)
    def test_bad_file(self):
        d=next(d for d in self.data["rows"] if d["name"]=="bad.jpg")
        self.assertTrue(d["hold"])
        self.assertNotIn("thumb",d)
    def test_exclusion(self):
        p=o.scan(self.r,self.edits())
        self.assertFalse(p["files"])
        self.assertEqual(p["review"][self.src.name]["selected"],"图片-建筑图纸")
    def test_correction(self):
        e=self.edits()
        e["items"][self.d["id"]]="图片-建筑图纸"
        job=self.r.parent/uuid.uuid4().hex
        o.run(self.r,job,"preview",choices=e)
        p=json.loads((job/"plan.json").read_text(encoding="utf8"))
        self.assertEqual(p["files"][0][1],"图片-建筑图纸")
        self.assertTrue(p["review"][self.src.name]["reviewed"])
        self.assertTrue(self.src.is_file())
    def test_mismatch(self):
        e=self.edits()
        e["items"][self.d["id"]]="图片-海报展板"
        self.assertRaises(ValueError,o.scan,self.r,e)
    def test_launch(self):
        with patch.object(launch,"base",self.r.parent/uuid.uuid4().hex),patch.object(sys,"argv",["launch",str(self.r)]),patch.object(launch.os,"startfile") as show:
            launch.base.mkdir()
            launch.main()
            self.assertTrue(Path(show.call_args.args[0]).is_file())
if __name__=="__main__":unittest.main(verbosity=2)

