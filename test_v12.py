import json,sys,uuid,unittest
from pathlib import Path
from unittest.mock import patch
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base/"file-organizer"/"scripts"))
import organize as o
from preview import render
from local_ai import document

class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=base/"work"/uuid.uuid4().hex
        cls.root.mkdir(parents=True)
        for n,v in {"SECRET.txt":b"1","dup.txt":b"1","bad.png":b"\xff\xd8\xff","app.exe":b"MZ","~tmp.txt":b"x","v1.txt":b"2"}.items():
            (cls.root/n).write_bytes(v)
        cls.plan=o.scan(cls.root)
    def choices(self):
        return dict(stamp=self.plan["stamp"],items={d["id"]:None for d in o.summary(self.plan)["明细"] if not d["hold"]})
    def test_private(self):
        self.assertNotIn("SECRET",render(self.plan))
        self.assertIn("SECRET",render(self.plan,True))
    def test_hold(self):
        self.assertEqual(o.summary(self.plan)["保留原位"],2)
    def test_dup(self):
        self.assertEqual(o.summary(self.plan)["重复副本字节"],1)
    def test_empty(self):
        self.assertFalse(o.scan(self.root,self.choices())["files"])
    def test_preview(self):
        edits=self.choices()
        edits["items"]["F003"]="文档-合同"
        job=self.root.parent/uuid.uuid4().hex
        before={p.name:p.read_bytes() for p in self.root.iterdir()}
        with patch.object(Path,"rename",side_effect=AssertionError):
            code=o.run(self.root,job,"preview",choices=edits)
        plan=json.loads((job/"plan.json").read_text(encoding="utf8"))
        self.assertEqual(len(plan["files"]),1)
        self.assertEqual(plan["files"][0][1],"文档-合同")
        self.assertEqual(code,o.token(o.scan(self.root,edits)))
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.root.iterdir()})
    def test_protected(self):
        edits=self.choices()
        edits["items"]["F001"]="文档"
        self.assertRaises(ValueError,o.scan,self.root,edits)
    def test_forged(self):
        edits=self.choices()
        edits["items"]["F003"]="../outside"
        self.assertRaises(ValueError,o.scan,self.root,edits)
    def test_stale(self):
        edits=self.choices()
        edits["stamp"]="old"
        self.assertRaises(ValueError,o.scan,self.root,edits)
    def test_contract(self):
        self.assertEqual(document("双方应按期履行约定，若未按时付款需承担违约责任，争议提交仲裁。")[0],"合同")
    def test_cv(self):
        self.assertEqual(document("教育背景：大学本科。曾在多家公司实习，熟悉数据分析，求职意向为项目经理。")[0],"简历")
    def test_invoice(self):
        self.assertEqual(document("销售方纳税人识别号，购买方名称，货物税率与税额，价税合计人民币壹佰元。")[0],"票据")
    def test_paper(self):
        self.assertEqual(document("摘要：本文采用对照实验设计验证研究假设，关键词、方法、结果、讨论和参考文献如下。")[0],"论文")
if __name__=="__main__":
    unittest.main(verbosity=2)

