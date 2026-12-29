from html import escape
from pathlib import Path
import json

def render(s):
    def row(*cells):
        return "<tr>"+"".join("<td>"+escape(str(v))+"</td>" for v in cells)+"</tr>"
    def mib(n):
        return f"{n/1048576:,.2f} MiB"
    def bars():
        for name,n in sorted(s["分类"].items(),key=lambda x:-x[1]):
            yield f'<div class="bar"><span>{escape(name)}</span><meter min="0" max="{max(s["分类"].values())}" value="{n}"></meter><b>{n}</b></div>'
    def groups(k):
        return "　/　".join(" · ".join(g) for g in s[k]) or "无"
    held=[d for d in s["明细"] if d["hold"]]
    history=""
    if "old" in s:
        history=f"""<h2>同批对照 · {s['total']} 个顶层文件</h2>
        <table><tr><th>指标</th><th>v1.0</th><th>v1.1</th></tr>
        {row('已识别',s['old'],s['识别'])}{row('文件数覆盖',format(s['old']/s['total'],'.2%'),format(s['识别']/s['total'],'.2%'))}
        {row('体积覆盖',format(s['oldBytes']/s['totalBytes'],'.2%'),format(s['识别字节']/s['totalBytes'],'.2%'))}
        {row('重复组',s['oldDup'],len(s['相同内容']))}{row('疑似版本组',s['oldVersions'],len(s['疑似版本']))}</table>
        <p>本次复核了 {s['verifiedImages']} 张图片和 {s['pe']} 个 Windows 程序的格式。两轮扫描前后的顶层路径、文件标识、大小、修改时间与属性一致。覆盖率不能代替用途分类准确率。</p>"""
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>电脑文件整理大师 · 本地只读报告</title>
<style>body{{margin:auto;max-width:900px;background:#f3f6f8;color:#142e43;font:15px/1.75 "Microsoft YaHei",sans-serif;padding:24px}}header,section,article{{border-radius:16px;background:white;padding:24px;margin-bottom:16px}}header{{color:white;background:#12324b}}small{{color:#7bedd0;letter-spacing:2px}}h1,h2{{margin:6px 0 14px}}h2{{font-size:19px}}main{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}}strong{{display:block;font-size:32px;color:#087568}}article:last-child strong{{color:#b95116}}.bar{{display:grid;grid-template-columns:156px 1fr 32px;align-items:center;gap:10px}}meter{{width:100%;height:20px}}meter::-webkit-meter-optimum-value{{background:#149781}}table{{width:100%;border-collapse:collapse;text-align:left}}th,td{{padding:7px;border-bottom:1px solid #e1eaee}}th{{background:#edf6f5}}p{{color:#536576}}section{{overflow:auto}}summary{{cursor:pointer;font-weight:bold}}@media(max-width:620px){{body{{padding:8px}}article,section{{padding:10px}}main{{gap:4px}}.bar{{grid-template-columns:130px 1fr 24px}}}}@media print{{section{{overflow:visible}}tr{{break-inside:avoid}}}}</style>
<header><small>小工具研究所　/　FILE ORGANIZER　1.1</small><h1>下载文件分类检查</h1>只读分析 · 未移动或删除文件 · 已隐藏名称与路径</header>
<main><article>已识别<strong>{s['识别']}</strong></article><article>可纳入计划<strong>{s['可计划']}</strong></article><article>需保留原位<strong>{s['保留原位']}</strong></article></main>
{('<section>'+history+'</section>') if history else ''}
<section><h2>分类分布</h2>{''.join(bars())}<p>候选仅代表名称等线索。程序类型不能证明来源可信。跳过项另计，{'，'.join(k+' '+str(v) for k,v in s['跳过'].items())}。</p></section>
<section><h2>相同内容与不同版本</h2>相同内容　{groups("相同内容")}<br>重复副本合计　{mib(s['重复副本字节'])}<br>疑似版本　{groups("疑似版本")}<p>重复副本按每组保留一份计算。仅供核对，所有副本均保留。疑似版本内容不同，不能据此决定去留。</p></section>
<section><h2>暂不移动</h2><table><tr><th>编号</th><th>扩展名 → 检测</th><th>分类</th><th>依据</th></tr>{''.join(row(d['id'],d['suffix']+' → '+d['format'],d['category'],d['evidence']) for d in held)}</table></section>
<section><details><summary>查看全部脱敏明细</summary><p>编号只对本次扫描有效，大小为逻辑文件长度。</p><table><tr><th>编号</th><th>大小</th><th>类别</th><th>依据</th><th>状态</th></tr>{''.join(row(d['id'],mib(d['bytes']),d['category'],d['evidence'],'保留' if d['hold'] else '可计划') for d in s['明细'])}</table></details></section></html>"""

if __name__=="__main__":
    import sys
    data=json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
    with Path(sys.argv[2]).open("x",encoding="utf8") as file:
        file.write(render(data))

