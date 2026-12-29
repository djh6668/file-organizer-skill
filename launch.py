"""Generate a new local private review. No file operation commands exposed."""
from pathlib import Path
from datetime import datetime
import os,sys,winreg
base=Path(__file__).resolve().parent
sys.path.insert(0,str(base/"file-organizer"/"scripts"))
from organize import folder,scan
from preview import render

def downloads():
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
        return os.path.expandvars(winreg.QueryValueEx(k,"{374DE290-123F-4565-9164-39C4925E467B}")[0])

def main():
    args=sys.argv[1:]
    quiet="--no-open" in args
    if quiet:args.remove("--no-open")
    if len(args)>1:raise ValueError("一次只能选择一个文件夹")
    root=folder(args[0] if args else downloads())
    out=base/"private"
    if root==out or root in out.parents or base==root or base in root.parents:
        raise ValueError("源目录不能包含程序或预览目录")
    out.mkdir(exist_ok=True)
    folder(out)
    print("正在只读分析",root,"，请稍候…",flush=True)
    plan=scan(root)
    print("正在生成离线预览…",flush=True)
    content=render(plan,private=True)
    target=out/datetime.now().strftime("整理预览-%Y%m%d-%H%M%S-%f.html")
    with target.open("x",encoding="utf8") as f:f.write(content)
    print("已识别",len(plan["review"]),"项，默认勾选",len(plan["files"]),"项。未移动文件。")
    print(target,flush=True)
    if not quiet:os.startfile(str(target))

if __name__=="__main__":
    try:main()
    except Exception as e:sys.exit("预览未完成，请检查依赖、权限与文件夹。"+str(e))

