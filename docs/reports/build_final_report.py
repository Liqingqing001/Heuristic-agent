"""Build a teacher stage report from this repository, with real UI captures.
Only a temporary demo database is used. No real model request or API key is used.
"""
from pathlib import Path
import os, sys, re, json, time, tempfile, subprocess, shutil, textwrap
import httpx
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.xmlchemy import OxmlElement

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/reports/final-defense/output"
ASSETS = OUT / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
ASSETS.mkdir(exist_ok=True)
SOURCE = "f1396f10f6e4a6a1671f6e5ffdfd45222b3f528f"
BG, INK, BLUE, MUTED, LINE, TEAL, AMBER = "F5F7FB", "20324E", "3264D8", "52627A", "E0E7F1", "16866A", "B87926"
FONT = "Noto Sans CJK SC"
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333333), Inches(7.5)
prs.core_properties.title = "数据结构智育助教：项目最终汇报"
prs.core_properties.subject = "架构优先、丰富截图、可直接照念的项目最终汇报"
prs.core_properties.author = "数据结构智育助教项目"
notes = []
evidence = {}

def run(args, cwd=ROOT, env=None):
    result = subprocess.run(args, cwd=cwd, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if result.returncode:
        print(result.stdout)
        raise RuntimeError("Command failed: " + " ".join(map(str, args)))
    return result.stdout

def prepare_and_capture():
    tmp = Path(tempfile.mkdtemp(prefix="zhiyu-report-"))
    env = {**os.environ, "APP_DB_PATH": str(tmp / "demo.db"), "VECTOR_DB_DIR": str(tmp / "vectors")}
    log = (OUT / "demo-server.log").open("w")
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8765"], cwd=ROOT / "backend", env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        base = "http://127.0.0.1:8765"
        for _ in range(90):
            try:
                if httpx.get(base + "/api/health", timeout=1).status_code == 200: break
            except Exception: pass
            time.sleep(1)
        else: raise RuntimeError("Demo server did not start")
        def post(path, data, token=None):
            r = httpx.post(base + path, json=data, headers={"Authorization": "Bearer " + token} if token else {}, timeout=30)
            r.raise_for_status()
            return r.json()
        teacher = post("/api/auth/register", {"username": "demo_teacher", "password": "demo123456", "role": "teacher", "display_name": "演示教师"})
        classroom = post("/api/classes", {"name": "数据结构与算法 · 阶段演示班", "term": "2026 秋季"}, teacher["token"])
        student = post("/api/auth/register", {"username": "demo_student", "password": "demo123456", "role": "student", "display_name": "演示学生"})
        post("/api/classes/join", {"code": classroom["code"]}, student["token"])
        (OUT / "seed-demo.log").write_text(run([sys.executable, "scripts/seed_demo.py"], cwd=ROOT / "backend", env=env), encoding="utf-8")
        node_code = r"""
const { chromium } = require(process.cwd() + '/frontend/node_modules/playwright');
const path = require('path');
(async () => {
 const browser = await chromium.launch({headless:true,args:['--no-sandbox','--disable-dev-shm-usage']});
 const context = await browser.newContext({viewport:{width:1440,height:1050},deviceScaleFactor:1,timezoneId:'Asia/Shanghai'});
 const page = await context.newPage();
 page.setDefaultTimeout(20000);
 const errors=[]; page.on('pageerror',e=>errors.push(e.message));
 const folder=process.env.REPORT_ASSETS;
 async function shot(name, selector='.view') {
   await page.evaluate(()=>window.scrollTo(0,0));
   await page.evaluate(()=>document.fonts.ready);
   await page.waitForTimeout(350);
   if(!selector) await page.screenshot({path:path.join(folder,name+'.png')});
   else {
     const b=await page.locator(selector).first().boundingBox();
     if(!b) throw Error('Missing screenshot target '+name);
     await page.screenshot({path:path.join(folder,name+'.png'),clip:{x:b.x,y:Math.max(b.y,0),width:b.width,height:Math.min(b.height,1025-Math.max(b.y,0))}});
   }
   console.log('Captured '+name);
 }
 async function login(user) {
   await page.goto('http://127.0.0.1:8765/');
   await page.locator('#username').fill(user);
   await page.locator('#password').fill('demo123456');
   await page.getByRole('button',{name:'登录',exact:true}).click();
   await page.locator('.shell').waitFor();
 }
 await page.goto('http://127.0.0.1:8765/');
 await page.locator('#username').waitFor(); await shot('login',null);
 await login('demo_stu01');
 await page.locator('.hello').waitFor(); await shot('student-home');
 let nav=page.getByRole('navigation',{name:'主要导航'});
 await nav.getByRole('button',{name:'作业中心',exact:true}).click();
 await page.locator('.detail h3').waitFor(); await shot('homework');
 await page.locator('.list .item').filter({hasText:'单链表插入训练'}).first().click();
 await page.locator('.grade-box').waitFor(); await shot('my-feedback');
 await page.locator('.detail .ai-box').first().screenshot({path:path.join(folder,'diagnosis-result.png')});
 await nav.getByRole('button',{name:'我的',exact:true}).click(); await page.locator('.profile').waitFor(); await shot('profile');
 await nav.getByRole('button',{name:'学习助手',exact:true}).click();
 await page.locator('.chat-welcome').waitFor(); await shot('assistant');
 await page.getByRole('button',{name:'代码诊断',exact:true}).click();
 await page.locator('.cm-content').fill('void insertAfter(Node* p, Node* q) {\n    p->next = q;\n    q->next = p->next;\n}');
 await shot('code-diagnosis');
 await nav.getByRole('button',{name:'知识库',exact:true}).click();
 await page.locator('.cat-card').first().waitFor(); await shot('knowledge');
 await page.locator('.cat-card').last().click();
 await page.locator('.item-head').first().waitFor(); await page.locator('.item-head').first().click();
 await shot('knowledge-detail');
 await page.getByRole('button',{name:'模型设置',exact:true}).first().click();
 await page.getByRole('dialog').waitFor(); await shot('settings','[role="dialog"]'); await page.keyboard.press('Escape');
 await page.setViewportSize({width:390,height:844});
 await page.getByRole('navigation',{name:'移动端导航'}).getByRole('button',{name:'首页',exact:true}).click();
 await page.locator('.hello').waitFor(); await shot('mobile',null);
 await page.setViewportSize({width:1440,height:1050});
 page.once('dialog',d=>d.accept());
 await page.getByRole('button',{name:'退出登录',exact:true}).click();
 await login('demo_teacher');
 await page.getByRole('button',{name:'进入班级管理',exact:true}).waitFor(); await shot('teacher-home');
 await page.getByRole('button',{name:/去批阅/}).click();
 await page.locator('.teacher-panel').waitFor();
 await page.waitForTimeout(500);
 if(!await page.getByRole('dialog').isVisible()) await page.locator('#submission-list').getByRole('button',{name:'批阅',exact:true}).first().click();
 await page.getByRole('dialog').waitFor();
 await shot('grading','[role="dialog"]');
 await page.keyboard.press('Escape'); await shot('teacher-workspace');
 await page.locator('#publish-assignment').screenshot({path:path.join(folder,'assignment-form.png')});
 console.log(JSON.stringify({page_errors:errors}));
 if(errors.length) throw Error('Browser runtime errors');
 await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
"""
        capfile = tmp / "capture.cjs"
        capfile.write_text(node_code, encoding="utf-8")
        capture_env = {**env, "REPORT_ASSETS": str(ASSETS)}
        capture_log = run(["node", str(capfile)], env=capture_env)
        (OUT / "capture.log").write_text(capture_log, encoding="utf-8")
        print(capture_log)
        evidence["screenshots"] = "Fresh capture on final-report build; temporary demo database; no live LLM request"
        tests_env = {**env, "E2E_BASE_URL": base}
        logs = {
            "backend-tests": run([sys.executable, "-m", "pytest", "tests", "-q"], cwd=ROOT / "backend", env=env),
            "frontend-tests": run(["npm", "test"], cwd=ROOT / "frontend", env=env),
            "browser-tests": run(["npm", "run", "test:e2e", "--", "--reporter=line"], cwd=ROOT / "frontend", env=tests_env),
        }
        for name, text in logs.items(): (OUT / (name + ".txt")).write_text(text, encoding="utf-8")
        evidence["test_counts"] = {
            "backend": int(re.search(r"(\d+) passed", logs["backend-tests"]).group(1)),
            "frontend": int(re.search(r"tests\s+(\d+)", logs["frontend-tests"]).group(1)),
            "browser": int(re.search(r"(\d+) passed", logs["browser-tests"]).group(1)),
        }
        print("TEST COUNTS", evidence["test_counts"])
    finally:
        server.terminate()
        try: server.wait(timeout=10)
        except subprocess.TimeoutExpired: server.kill()
        log.close()
    eval_log = run([sys.executable, "scripts/eval_rag.py", "--mode", "lexical", "--audience", "all", "--strict", "--output", str(OUT / "rag-evaluation.json")], cwd=ROOT / "backend", env=env)
    (OUT / "rag-evaluation.txt").write_text(eval_log, encoding="utf-8")
    evidence["evaluation"] = json.loads((OUT / "rag-evaluation.json").read_text(encoding="utf-8"))
    fontfiles = list(Path("/usr/share/fonts").rglob("NotoSansCJK-Regular.ttc"))
    fontpath = str(fontfiles[0])
    for name, title in [("rag-evaluation", "RAG 离线评测日志 · 本次构建实际执行"), ("backend-tests", "后端自动测试日志 · 本次构建实际执行")]:
        text = (OUT / (name + ".txt")).read_text(encoding="utf-8")
        text = re.sub(r"\x1b\[[0-9;]*m", "", text)
        if name == "backend-tests":
            text = "\n".join([line for line in text.splitlines() if "passed" in line or "[100%]" in line][:3])
        lines = [title, "", "$ " + ("python scripts/eval_rag.py --mode lexical --audience all --strict" if name == "rag-evaluation" else "python -m pytest tests -q"), ""] + text.strip().splitlines()
        im = Image.new("RGB", (1500, max(320, 54 * len(lines) + 40)), "#12213A")
        draw = ImageDraw.Draw(im)
        f = ImageFont.truetype(fontpath, 28)
        for i, line in enumerate(lines): draw.text((35, 25 + i * 50), line[:105], font=f, fill="#DFE8F9" if i > 0 else "#8FB7FF")
        im.save(ASSETS / (name + ".png"))

def rgb(value): return RGBColor.from_string(value)
def shape(slide,x,y,w,h,fill="FFFFFF",line=None,rounded=False):
    s=slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE, Inches(x),Inches(y),Inches(w),Inches(h))
    s.fill.solid(); s.fill.fore_color.rgb=rgb(fill)
    s.line.fill.background() if not line else None
    if line: s.line.color.rgb=rgb(line)
    if rounded:
        try: s.adjustments[0]=0.12
        except Exception: pass
    return s
def text(slide, value,x,y,w,h,size=20,color=INK,bold=False,align=None):
    s=slide.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h))
    tf=s.text_frame;tf.clear();tf.word_wrap=True
    tf.margin_left=tf.margin_right=Inches(.02);tf.margin_top=tf.margin_bottom=Inches(.02)
    for i,line in enumerate(str(value).split("\n")):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph()
        p.text=line; p.font.name=FONT; p.font.size=Pt(size);p.font.bold=bold;p.font.color.rgb=rgb(color)
        p.space_after=Pt(8);p.line_spacing=1.1
        if align is not None: p.alignment=align
        for run_ in p.runs:
            ea=OxmlElement("a:ea");ea.set("typeface",FONT);run_._r.get_or_add_rPr().append(ea)
    return s
def note(slide, title, body):
    slide.notes_slide.notes_text_frame.text=title+"\n\n"+body
    notes.append((title,body))
def page(title,kicker="项目阶段汇报",subtitle=""):
    s=prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid();s.background.fill.fore_color.rgb=rgb(BG)
    shape(s,.45,.42,.07,.62,BLUE)
    text(s,kicker,.68,.35,10,.28,11,BLUE,True)
    text(s,title,.65,.79,12.0,.65,29,INK,True)
    if subtitle: text(s,subtitle,.68,1.39,12,.42,13,MUTED)
    shape(s,.68,7.04,11.95,.012,LINE)
    text(s,"数据结构智育助教 · 2026.11.17",.7,7.13,8,.22,9,MUTED)
    text(s,f"{len(prs.slides):02d}",12.05,7.09,.55,.25,10,MUTED,align=PP_ALIGN.RIGHT)
    return s
def image(slide,name,x,y,w,h,caption="",bg="FFFFFF"):
    path=ASSETS/(name+".png")
    if not path.exists(): raise RuntimeError("Missing required screenshot "+str(path))
    shape(slide,x,y,w,h,bg,LINE,True)
    iw,ih=Image.open(path).size
    scale=min((w-.1)/iw,(h-.1)/ih)
    pw,ph=iw*scale,ih*scale
    slide.shapes.add_picture(str(path), Inches(x+(w-pw)/2),Inches(y+(h-ph)/2),width=Inches(pw),height=Inches(ph))
    if caption: text(slide,caption,x,y+h+.06,w,.38,10,MUTED)
def card(slide,title,body,x,y,w,h=1.35,num=None):
    shape(slide,x,y,w,h,"FFFFFF",LINE,True)
    if num is not None: text(slide,str(num),x+.18,y+.13,.4,.4,20,BLUE,True)
    dx=.75 if num is not None else .2
    text(slide,title,x+dx,y+.15,w-dx-.15,.4,18,INK,True)
    text(slide,body,x+.2,y+.65,w-.4,h-.7,14,MUTED)
def bullets(slide,items,x,y,w):
    for i,(head,body) in enumerate(items):
        yy=y+i*1.46
        text(slide,f"{i+1:02d}",x,yy,.48,.35,15,BLUE,True)
        text(slide,head,x+.56,yy,w-.56,.4,19,INK,True)
        text(slide,body,x+.56,yy+.51,w-.56,.84,15,MUTED)
def arrow(slide,x,y,w=.44,h=.24):
    s=slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x),Inches(y),Inches(w),Inches(h));s.fill.solid();s.fill.fore_color.rgb=rgb(BLUE);s.line.fill.background()
def feature(title,shot,items,body,caption="本次构建采集 · 临时演示数据"):
    s=page(title)
    bullets(s,items,.75,1.9,3.55)
    image(s,shot,4.65,1.76,7.95,4.85,caption)
    note(s,title,body)
    return s


# Final-defense layouts use a visible read-aloud band and full presenter notes.
READ_ALOUD = []
def page(title,kicker="项目最终汇报",subtitle=""):
    s=prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid();s.background.fill.fore_color.rgb=rgb(BG)
    shape(s,.48,.4,.065,.62,BLUE)
    text(s,kicker,.72,.35,11,.27,11,BLUE,True)
    text(s,title,.7,.82,11.95,.59,28,INK,True)
    if subtitle:text(s,subtitle,.73,1.43,11.85,.3,12,MUTED)
    shape(s,.72,7.04,11.9,.012,LINE)
    text(s,"数据结构智育助教 · 最终汇报 · 源码 f1396f1",.74,7.13,10,.23,9,MUTED)
    text(s,f"{len(prs.slides):02d}",12.0,7.1,.6,.26,10,MUTED,align=PP_ALIGN.RIGHT)
    return s
def image(slide,name,x,y,w,h,caption="",bg="FFFFFF"):
    path=ASSETS/(name+".png")
    if not path.exists():raise RuntimeError("Missing screenshot: "+str(path))
    shape(slide,x,y,w,h,bg,LINE,True)
    iw,ih=Image.open(path).size;scale=min((w-.08)/iw,(h-.08)/ih)
    pw,ph=iw*scale,ih*scale
    slide.shapes.add_picture(str(path),Inches(x+(w-pw)/2),Inches(y+(h-ph)/2),width=Inches(pw),height=Inches(ph))
    if caption:text(slide,caption,x,y+h+.035,w,.24,9.5,MUTED)
def speak(slide,title,short,full):
    shape(slide,.74,5.83,11.86,1.04,"EAF0FC",None,True)
    text(slide,"本页讲述",.94,5.93,1.3,.2,9,BLUE,True)
    tb=text(slide,short,.94,6.18,11.43,.60,15,INK)
    for p in tb.text_frame.paragraphs:p.space_after=Pt(0);p.line_spacing=1.15
    note(slide,title,full)
    READ_ALOUD.append({"slide":len(prs.slides),"title":title,"on_slide":short,"script":full})
def bullets(slide,items,x,y,w):
    for i,(head,body) in enumerate(items):
        yy=y+i*1.13
        text(slide,f"{i+1:02d}",x,yy,.4,.31,14,BLUE,True)
        text(slide,head,x+.5,yy,w-.5,.36,17,INK,True)
        text(slide,body,x+.5,yy+.44,w-.5,.58,13.5,MUTED)
def feature(title,shot,items,short,full,caption="项目实际界面 · 临时演示数据"):
    s=page(title)
    bullets(s,items,.8,1.9,3.4)
    image(s,shot,4.55,1.82,8.03,3.7,caption)
    speak(s,title,short,full)
    return s
def smallcard(s,head,body,x,y,w,h=1.28,col=BLUE):
    shape(s,x,y,w,h,"FFFFFF",LINE,True)
    shape(s,x,y,.05,h,col)
    text(s,head,x+.2,y+.13,w-.4,.35,17,col,True)
    tb=text(s,body,x+.2,y+.59,w-.4,h-.62,13.5,INK)
    for p in tb.text_frame.paragraphs:p.space_after=Pt(1.5);p.line_spacing=1.05

def build_deck():
    counts=evidence["test_counts"]
    s=page("数据结构智育助教","项目最终汇报","面向《数据结构与算法》的课程学习与教学辅助系统")
    text(s,"技术架构、功能实现\n与验证结果",.83,2.0,4.65,1.25,30,INK,True)
    text(s,"架构先行 → 功能实证 → RAG 核心\n→ 工程验证 → 成果与边界",.85,3.66,4.4,1.0,18,MUTED)
    text(s,"适用方式：页面口播 + 演讲者备注\n完整逐字稿随文件提供",.85,4.95,4.5,.55,12,BLUE)
    image(s,"student-home",5.62,1.9,6.95,3.55,"真实项目界面；班级和提交为演示样例")
    speak(s,"开场：项目最终汇报",
          "各位老师好，下面汇报数据结构智育助教项目。我将先介绍技术架构和模块分工，再结合实际页面说明功能，最后汇报 RAG、测试结果和项目边界。",
          "各位老师好，下面由我汇报数据结构智育助教项目。这是一套面向《数据结构与算法》课程的学习和教学辅助系统，包含学生端和教师端。它希望把任务、提问、代码诊断和教师反馈组织成完整流程。今天我先介绍技术架构与模块分工，再结合实际界面介绍主要功能，随后重点说明 RAG 的实现和验证结果，最后总结项目成果与仍需完善的部分。画面中的班级和提交均为演示数据。")

    s=page("01  总体技术架构","技术架构","前后端分离；检索、教学编排和业务数据分层")
    rows=[("前端表现层","Vue 3 + Vite ｜ CodeMirror ｜ Markdown / DOMPurify",BLUE),
          ("后端接口层","FastAPI + Uvicorn ｜ JWT 角色校验 ｜ SSE 流式输出",TEAL),
          ("业务与智能层","班级任务 / 提交批阅 ｜ 苏格拉底引导 / 结构化诊断",BLUE),
          ("检索与持久化","BM25 + NumPy 余弦检索 ｜ SQLite ｜ Markdown / 索引文件",TEAL)]
    for i,(head,body,col) in enumerate(rows):
        y=1.9+i*.85
        shape(s,.8,y,8.05,.69,"FFFFFF",LINE,True)
        text(s,head,1.0,y+.12,1.75,.36,16,col,True)
        text(s,body,2.85,y+.10,5.75,.46,13.2,INK)
        if i<3:text(s,"↓",4.55,y+.66,.4,.19,13,BLUE,align=PP_ALIGN.CENTER)
    image(s,"assistant",9.18,1.9,3.36,1.4,"前端交互")
    image(s,"knowledge-detail",9.18,3.72,3.36,1.45,"课程资料")
    speak(s,"总体技术架构",
          "系统采用前后端分离结构。Vue 负责交互，FastAPI 负责接口和权限，教学编排连接检索与模型。业务数据存入 SQLite，课程资料和 NumPy 索引在本地保存。",
          "首先介绍总体技术架构。前端采用 Vue 3 和 Vite，提供角色导航、任务界面、对话和代码编辑器。后端采用 FastAPI 与 Uvicorn，负责接口、身份校验和业务处理。中间的教学编排模块将课程检索、提示词和模型输出组织起来。持久化部分分开保存业务数据与知识资料：业务记录使用 SQLite，知识内容使用 Markdown，向量索引采用 NumPy 文件。当前实现已经去掉 ChromaDB 和 hnswlib，架构图以这个版本为准。")

    s=page("02  一次提问如何在系统中流转","请求与数据流")
    items=[("1  发起请求","问题 / 代码 + 登录 Token",.8),
           ("2  后端校验","角色与访问范围检查",3.85),
           ("3  检索与编排","课程证据 + 教学提示",6.9),
           ("4  模型与返回","DeepSeek → SSE → 页面",9.95)]
    for head,body,x in items:smallcard(s,head,body,x,1.95,2.6,1.3)
    for x in [3.42,6.47,9.52]:arrow(s,x,2.46,.35,.2)
    image(s,"assistant",.8,3.64,5.7,1.74,"对话入口")
    image(s,"code-diagnosis",6.88,3.64,5.7,1.74,"代码诊断入口")
    speak(s,"一次提问的处理流程",
          "用户发送问题后，后端先校验身份，再检索课程资料并组织教学上下文。模型输出通过 SSE 逐步显示；需要保存的对话和诊断记录再写入业务数据库。",
          "接下来沿着一次请求说明数据如何流转。学生在页面输入问题或代码，前端携带登录信息调用后端。后端先检查身份和访问范围，再根据问题检索课程证据，组合苏格拉底式教学提示，然后调用 DeepSeek。返回内容通过 SSE 逐步显示，减少等待整个回答完成的时间。对话和代码诊断按现有业务流程保存，方便之后查看。向量化与生成回答是两种不同职责：本地 BGE 用于检索，DeepSeek 用于生成自然语言。")

    s=page("03  代码组织架构与模块职责","工程组织")
    cells=[(.8,1.92,3.75,"frontend/src","components / api / session\n页面交互、请求与会话"),
           (4.8,1.92,3.75,"backend/app/api","auth / classes / chat / code\n接口、角色与业务入口"),
           (8.8,1.92,3.75,"backend/app/agents","socratic / prompts / diagnosis\n教学编排与诊断协议"),
           (.8,3.7,5.75,"backend/app/core","corpus / retrieval / rag / rag_index\nembedding / llm / store / db"),
           (6.8,3.7,5.75,"data / tests / scripts","课程文件、数据库、索引\n评测脚本、知识校验与自动化测试")]
    for x,y,w,head,body in cells:smallcard(s,head,body,x,y,w,1.5)
    speak(s,"代码组织架构",
          "代码按页面、接口、教学编排和底层服务划分。检索与数据访问没有直接堆在页面中，所以可以调整索引实现，同时尽量保持上层的业务流程和接口稳定。",
          "从代码组织来看，前端的组件负责页面，api 和 session 负责请求与会话。后端 api 是业务入口，agents 负责教学编排与输出协议，core 负责分块、检索、索引、模型和数据库。课程内容、测试和脚本也分别存放。这样的分层让模块边界更清楚。例如这次从 ChromaDB 改为 NumPy，主要调整检索与索引层，而学生提交、教师批阅等上层流程可以继续沿用。这里介绍的是软件组织架构，不虚构团队人员分工。")

    s=page("04  数据组织与角色权限","数据与访问")
    smallcard(s,"SQLite：业务状态","用户、班级、成员、任务、提交\n对话消息、代码剖析、知识点参考",.8,1.95,5.7,1.45)
    smallcard(s,"本地文件：课程与索引","Markdown 课程内容\nvectors.npy / chunks.json / 活动清单",.8,3.78,5.7,1.45)
    image(s,"settings",6.9,1.95,2.55,3.35,"模型设置")
    image(s,"profile",9.72,1.95,2.86,3.35,"个人资料")
    speak(s,"数据组织与权限",
          "业务状态和知识内容分别保存。学生围绕自己的班级和任务操作，教师承担发布与批阅；模型密钥由使用者配置，不作为业务数据写入数据库。",
          "数据组织分为两部分。SQLite 保存用户、班级、任务、提交以及对话和诊断记录；课程 Markdown 与向量索引作为本地文件单独维护。接口会按照用户身份和所属班级检查访问范围。教师负责建班、发布任务、统一建库和批阅，学生负责加入班级、完成任务和查看反馈。模型密钥采用使用者自带的方式配置，默认保存在浏览器会话中，请求时由后端使用，不作为业务数据写入数据库。")

    s=page("05  项目定位与教学闭环","业务组织")
    for x,head,body,col in [(.8,"学生","加入班级、完成任务\n提问、诊断、查看反馈",BLUE),(4.86,"共享助教服务","课程检索与教学引导\n对话、诊断与数据记录",TEAL),(8.92,"教师","发布任务、查看进度\n评分、评语与退回重做",BLUE)]:
        smallcard(s,head,body,x,1.9,3.6,1.45,col)
    arrow(s,4.4,2.48,.4,.2);arrow(s,8.46,2.48,.4,.2)
    image(s,"student-home",.8,3.68,5.7,1.7,"学生端")
    image(s,"teacher-home",6.88,3.68,5.7,1.7,"教师端")
    speak(s,"项目定位与教学闭环",
          "项目围绕学生、教师和共享助教服务组织。教师发布任务，学生提交并获得启发式诊断，教师再批阅和反馈；需要重做的任务重新回到学生待办中。",
          "在架构介绍之后，再看它服务的教学流程。系统包含学生和教师两类角色，共用课程知识和智能助教服务。教师发布任务，学生通过问答或代码提交完成练习，系统提供启发式诊断，教师查看原始内容并给出分数或评语。若学生还需要修改，教师可以退回重做。因此项目关注的是任务、引导、批阅与反馈之间的衔接，而不是用模型替代教师的教学判断。")

    feature("06  学生首页：把下一步学习任务集中起来","student-home",
        [("任务优先","显示待办与截止时间，退回任务需要重做。"),("反馈可见","查看近期提交、分数和教师评语。"),("知识点参考","根据诊断信号展示薄弱知识点入口。")],
        "学生首页集中展示待办、最近提交和知识点参考。学生可以先处理需要重做或临近截止的任务，再根据老师反馈进入下一步学习。",
        "首先展示学生端。首页将待办任务、最近提交和知识点参考集中在一个页面，减少学生在多个入口之间寻找信息的成本。被退回的任务重新进入待办，不能因为提交过一次就被当成已经完成。学生还可以看到教师批阅后的分数和评语。薄弱知识点来自诊断信号的估算，只用于学习参考，不能把它当作精确的能力测评结果。")

    s=page("07  作业中心：任务、提交和反馈放在同一处","学生模块")
    image(s,"homework",.8,1.88,5.72,3.55,"任务列表与详情")
    image(s,"my-feedback",6.87,1.88,5.72,3.55,"当前提交、教师分数和评语")
    speak(s,"作业中心",
          "作业中心区分待提交、待重做、待批阅和已批阅。学生在任务中查看当前提交与反馈；代码类进入诊断，问答类可以直接提交文字答案。",
          "作业中心把任务列表与当前任务详情并排展示。任务会区分待提交、待重做、待批阅和已批阅，帮助学生理解自己现在处于哪一步。代码类任务会进入代码诊断，问答类任务可以直接填写文字答案。批阅后，分数和评语会显示在任务详情中。需要说明的是，同一学生重新提交同一任务会更新原提交并清除旧评分，当前并没有完整的作业版本历史；独立代码剖析历史与作业版本历史是两回事。")

    feature("08  对话助手：把回答组织为启发式引导","assistant",
        [("自然语言提问","围绕课程概念和解题思路交流。"),("课程来源支持","引用实际进入模型上下文的资料片段。"),("可恢复交互","流式显示，支持停止、重试和草稿保留。")],
        "对话助手先寻找相关课程资料，再用提问和提示帮助学生思考。页面支持流式输出、停止和重试，参考资料可以跳转到对应课程内容。",
        "对话助手的设计目标是启发学生理解概念和分析问题，而不是直接给出完整答案。用户提问后，系统先检索课程资料，再组织模型提示，并在回答下方展示实际采用的来源。交互上支持流式显示、停止生成、失败重试和草稿保留。截图展示的是本次构建运行的实际界面，没有调用真实模型，因此不能把这个页面当成本次大模型回答质量的实测证据。")

    feature("09  代码诊断：静态线索与课程证据共同辅助定位","code-diagnosis",
        [("编辑与输入","使用 CodeMirror，支持 C / C++ 代码输入。"),("静态线索","提取指针、内存和递归等启发式线索。"),("先诊断后引导","聚焦关键错误，再通过问题提示修正方向。")],
        "代码诊断会先提取指针、内存和递归等线索，再结合课程证据生成提示。它提供定位思路，没有编译执行代码，也不进行测试用例判分。",
        "代码诊断使用代码编辑器作为输入入口。后端先用启发式规则提取指针链、内存操作、树旋转和递归等线索，再结合课程检索结果组织模型上下文。助教会优先定位关键问题，用问题或提示引导学生修改。这里必须区分代码诊断与在线判题：系统没有编译和运行学生程序，没有测试用例验收，也没有自动判分。最终成绩由教师在批阅中决定。")

    s=page("10  结构化诊断：把文本提示连接到学情参考","诊断协议","示例画面来自项目内置演示提交，并非本次实时模型生成")
    image(s,"diagnosis-result",.8,1.95,6.15,2.4,"演示提交中的诊断正文")
    fields=[("error_types","错因标签"),("kp_ids","课程知识点"),("severity","严重程度"),("hint_level_reached","实际提示层级")]
    for i,(field,label) in enumerate(fields):
        smallcard(s,field,label,7.3+(i%2)*2.72,1.95+(i//2)*1.47,2.55,1.18)
    text(s,"流式正文与诊断块分离 → JSON 校验 → 业务记录与教学参考",.9,5.03,11.6,.4,17,BLUE)
    speak(s,"结构化诊断",
          "诊断不仅是一段文字，还包含错因、知识点、严重程度和提示层级。后端把诊断块从正文中分离并校验，让教师能够查看可统计的教学参考信息。",
          "为了让诊断能服务于教学管理，系统定义了结构化诊断协议。模型在正文后输出约定格式的诊断块，后端将它从可见正文中分离，再解析和校验错因、知识点、严重程度以及提示层级。知识点标签还要与本次检索证据对应，减少凭空标签进入统计。页面中的样例来自内置演示提交，不是本次实时模型生成。相关统计提供教学线索，不代表已经验证的学习能力测量。")

    s=page("11  教师端：班级管理与任务发布","教师模块")
    image(s,"teacher-workspace",.8,1.88,6.0,3.55,"班级、任务与学情工作区")
    image(s,"assignment-form",7.15,1.88,5.43,3.55,"发布任务：类型、知识点与截止时间")
    speak(s,"教师班级管理与任务发布",
          "教师可以建立班级并分享邀请码，再发布代码或问答任务。任务能够关联知识点、设置截止时间和逾期策略，使学生练习与课程安排保持一致。",
          "教师端首先提供班级和任务管理。老师创建班级后，可以把邀请码发给学生。发布任务时可以填写标题、说明和任务类型，关联知识点，并设置截止时间和是否允许逾期提交。代码类和问答类任务使用不同提交入口，但都回到统一的任务管理流程。这些设置使练习能够跟随课堂进度组织，而不只是一个独立聊天窗口。")

    s=page("12  教师批阅与学情：保留人工教学判断","教师模块")
    image(s,"teacher-home",.8,1.88,6.1,3.55,"人数、任务、提交率、趋势与待批阅")
    image(s,"grading",7.25,1.88,5.33,3.55,"查看原始提交，评分、评语或退回重做")
    speak(s,"教师批阅与学情",
          "教师首页集中显示班级进度和待批阅入口。批阅时可以查看原始提交与诊断，再给出分数、评语或退回重做，AI 只提供辅助线索。",
          "教师首页展示学生人数、任务数量、提交率、提交趋势和待批阅入口，帮助老师快速了解班级状态。通过待批阅入口进入对应任务后，老师可以查看原始提交和已有诊断，再决定分数、评语以及是否退回。AI 提供的是辅助线索，老师保留最终判断。截图中的分数、人数和评语来自临时演示数据，不应当被当成真实班级的学习效果。")

    feature("13  知识库：课程内容与检索共用资料基础","knowledge-detail",
        [("四类资料","讲义、题解、Bug 库和结构化知识点。"),("章节组织","20 个知识点覆盖 8 章，带编号和难度。"),("来源可追溯","按标题和正文搜索，展开后查看完整内容。")],
        "知识库由讲义、题解、Bug 库和知识点组成。知识点带有章节、编号和难度等元数据，既用于浏览，也为课程检索和诊断标签提供依据。",
        "知识库是项目区别于普通聊天应用的基础。资料分为讲义、题解、Bug 库和结构化知识点，现有二十个知识点覆盖八章。知识点文件包含编号、章节、难度和前置知识等信息，方便课程内容维护与来源定位。浏览页支持分类、搜索和展开内容。前置知识字段属于元数据，当前并没有实现知识图谱推理，不能因为存在这个字段就把系统称为知识图谱系统。")

    s=page("14  RAG：词法召回与向量召回融合","核心技术")
    smallcard(s,"问题整理","短追问补充学生上下文\n代码使用静态线索构造短查询",.8,1.95,3.4,1.36)
    smallcard(s,"BM25 词法召回","中文二字组、标识符与别名\n标题和章节显式加权",4.65,1.95,3.45,1.36)
    smallcard(s,"BGE 向量召回","本地 ONNX 生成查询向量\nNumPy 矩阵点积与距离门槛",4.65,3.8,3.45,1.36)
    smallcard(s,"RRF 与证据选择","融合排名、去重与类别配额\n上下文预算和可追溯引用",8.72,2.86,3.83,1.65)
    shape(s,4.32,2.58,.018,1.95,BLUE)
    arrow(s,4.22,2.5,.4,.2);arrow(s,4.22,4.45,.4,.2)
    shape(s,8.35,2.6,.018,1.95,BLUE)
    shape(s,8.1,2.6,.25,.018,BLUE);shape(s,8.1,4.55,.25,.018,BLUE);arrow(s,8.24,3.6,.4,.2)
    image(s,"knowledge-detail",.8,3.77,3.4,1.48,"项目课程资料")
    speak(s,"RAG 混合检索",
          "RAG 同时使用词法和向量召回。前者匹配术语与代码符号，后者补充语义相似内容，再通过 RRF 融合排名，筛选进入模型上下文的证据。",
          "下面介绍项目的核心技术 RAG。词法召回使用 BM25，处理中文二字组、代码标识符和别名，并给标题、章节显式权重。向量召回由本地 BGE 生成查询向量，再与 NumPy 保存的归一化文档矩阵比较。两路结果不能直接按不同量纲的分数混排，因此使用 RRF 融合排名，随后进行去重、多样性和类别配额选择。最终只将预算内的证据送入模型，并保留可追溯引用。")

    s=page("15  索引工程：适应课程规模，保证更新可靠","核心技术","当前实现为 NumPy；已替换旧 ChromaDB / hnswlib 依赖")
    smallcard(s,"一代索引","vectors.npy：归一化向量矩阵\nchunks.json：逐行对应的片段元数据\nactive-index.json：format 2 活动清单",.8,1.95,6.4,1.83)
    smallcard(s,"更新与恢复","内容哈希复用 → 新代构建与校验\n成功后原子切换；失败保留旧代\n只保留当前代与上一代",.8,4.0,6.4,1.4)
    image(s,"knowledge-detail",7.58,1.95,5.0,2.38,"项目知识点详情；本机记录见下方")
    text(s,"仓库本机记录：334 个片段\n建库 9.5 秒（含模型加载）",7.75,4.72,4.65,.65,18,BLUE,True)
    speak(s,"NumPy 索引与可靠更新",
          "课程规模只有几百个片段，因此当前使用 NumPy 余弦检索。索引按代构建，校验后再切换；构建失败保留旧代，避免影响已经可用的检索。",
          "索引实现经过一次重要调整。Windows 的应用控制策略曾拦截 hnswlib 原生库，导致无法建库。考虑到课程语料只有几百个分块，项目改用 NumPy 暴力余弦检索，去掉了 ChromaDB 和 hnswlib 依赖。索引保存向量矩阵、片段元数据和活动清单，按内容哈希复用未变化的向量，新代完整写入并校验后再原子切换。九点五秒和三百三十四个片段来自仓库注明机器的本机记录，不是对所有部署的性能承诺。")

    s=page("16  教学约束：控制证据与提示，不直接给完整答案","教学设计")
    smallcard(s,"内容层级","默认 hint 范围，排除题解目录\n以及被识别的答案、参考实现小节",.8,1.95,5.7,1.42)
    smallcard(s,"提示与预算","苏格拉底式提问、逐级提示\n完整片段入预算；无证据时澄清",.8,3.82,5.7,1.42)
    image(s,"diagnosis-result",6.88,1.95,5.7,2.15,"项目演示诊断样例")
    text(s,"约束目标：引导理解、保留思考\n验证边界：不构成绝对“不泄题”保证",7.03,4.52,5.2,.75,18,BLUE,True)
    speak(s,"教学约束与验证边界",
          "系统通过内容层级、证据预算和提示词约束减少直接给答案的倾向。没有足够课程证据时应先澄清，但这些措施不能被描述为绝对不泄题的保证。",
          "教学约束分为证据和回答两部分。证据方面，默认 hint 范围会排除题解和被识别的答案层级小节，并只选择预算内完整片段。回答方面，提示词要求先定位问题，再通过逐级提问引导。无足够课程证据时，应说明依据不足或进一步澄清。分块、上下文和历史使用的 token 数都是本地估算，不是精确计费值。这些是工程约束，还需要真实模型的回答检查，不能宣传为绝对不会泄题。")

    s=page("17  模型接入：当前自带密钥，统一服务是后续方案","部署与接入")
    image(s,"settings",.8,1.93,4.8,3.55,"已实现的模型设置界面")
    smallcard(s,"当前已实现","用户在浏览器配置个人密钥\n后端按请求调用 DeepSeek\n默认不使用部署者公共密钥",6.0,1.95,6.55,1.45)
    smallcard(s,"后续可改进","由教师或学校提供受控接入\n配套额度、频率限制与审计\n减少学生逐人配置成本",6.0,3.87,6.55,1.42,TEAL)
    speak(s,"模型接入与部署",
          "当前使用者需要配置自己的模型密钥，系统已经具备这条接入流程。若推广到课堂，可以进一步设计受控的统一接入服务，但学生零配置尚未实现。",
          "目前模型接入采用使用者自带密钥的方式。用户在浏览器填写个人密钥，后端按本次请求使用，默认不会消耗部署者的公共密钥。这让现有演示流程可以运行，但也增加了学生首次使用的配置成本。如果推广到课堂，后续可以由教师或学校提供受控的统一接入，并配套额度、频率限制和审计。这个统一接入方案属于后续改进，不能在最终汇报中说成学生已经能够零配置使用。")

    s=page("18  界面与可用性：让流程能够持续使用","交互实现")
    image(s,"mobile",.8,1.88,1.67,3.5,"手机底部导航")
    image(s,"assistant",2.85,1.88,5.7,3.5,"流式输出、停止、重试与草稿保留")
    smallcard(s,"已经实现的体验改进","主页面与助手模式保留草稿\n失败状态与重试入口\n弹窗焦点管理和 Esc 关闭\n按页面延迟加载编辑器",8.93,1.95,3.62,2.7)
    speak(s,"界面与可用性",
          "可用性优化包括手机导航、草稿保留、网络失败重试和弹窗键盘操作。编辑器按需加载，使首页不必先下载所有代码编辑相关资源。",
          "除了功能，项目还完善了持续使用时的体验。手机端采用底部导航，顶部保留设置入口；主页面和助手模式切换时尽量保留草稿；流式请求支持停止与重试；弹窗支持焦点管理和 Esc 关闭。代码编辑器按需加载，使入口不必下载全部编辑器资源。这些改进解决的是操作连续性和响应体验，不应直接换算成未经测量的学习效率提升。")

    s=page("19  自动化验证：同时检查业务、界面和检索事务","测试结果","本页计数来自此次最终汇报构建的实际执行，不代表代码覆盖率")
    for x,key,label in [(.8,"backend","后端测试"),(4.86,"frontend","前端单元测试"),(8.92,"browser","浏览器回归")]:
        shape(s,x,1.92,3.6,1.02,"FFFFFF",LINE,True)
        text(s,str(counts[key]),x+.2,2.03,1.35,.63,31,BLUE,True)
        text(s,label,x+1.52,2.22,1.9,.35,16,INK)
    image(s,"backend-tests",.8,3.32,7.02,1.98,"本次构建实际执行日志")
    smallcard(s,"重点回归","资料增删改、索引失败保留\n任务直达、草稿、网络恢复\n角色切换、弹窗与引用跳转",8.16,3.32,4.39,1.98)
    speak(s,"自动化验证",
          "本次构建重新运行了后端、前端单元和浏览器测试。它们检查业务流程、索引更新及交互恢复，但测试数量不能替代模型回答质量和教学效果评估。",
          "为了验证实现是否稳定，本次汇报构建重新执行了后端测试、前端单元测试和浏览器回归，数量如页面所示。后端覆盖业务流程、索引发布和失败恢复，前端与浏览器覆盖草稿、任务直达、网络恢复、角色切换、弹窗和引用跳转。测试采用独立数据环境，没有使用真实学生数据。测试数量不是覆盖率，也不能证明大模型回答全部正确，但能为已经实现的工程行为提供可重复证据。")

    s=page("20  RAG 离线评测：同范围比较，保留下降指标","评测结果","32 题 · top-3 · 全语料 all；当前值由本次构建重新执行")
    cur=evidence["evaluation"]["metrics"]
    values=[("Hit@3",96.55,cur["hit_at_k"]*100),("Recall@3",76.44,cur["recall_at_k"]*100),("MRR",89.66,cur["mrr"]*100),("片段相关率",82.76,cur["returned_precision"]*100)]
    for i,(label,old,new) in enumerate(values):
        y=1.98+i*.76
        text(s,label,.84,y,1.8,.3,15.5,INK,True)
        shape(s,2.65,y+.01,3.55*old/100,.16,"BECADD");shape(s,2.65,y+.28,3.55*new/100,.16,BLUE if new>=old else AMBER)
        text(s,f"{old:.2f}% → {new:.2f}%",6.43,y+.07,2.45,.34,14,BLUE if new>=old else AMBER,True)
    image(s,"rag-evaluation",9.18,1.95,3.37,3.42,"本次离线评测日志")
    text(s,"灰：旧版   蓝 / 橙：新版；无答案仅 3 题。",.86,5.2,8.1,.28,11,MUTED)
    speak(s,"RAG 离线评测",
          "同一组 32 题上，新版词法检索改善了命中、召回和首个相关结果排名，但片段相关率略降。这是离线检索结果，不能当作模型回答准确率或混合检索质量。",
          "评测使用同一组三十二个问题、相同的全语料范围和 top 三设置。与旧版词法算法相比，新版的命中率、文档召回和首个相关结果排序有所改善，但返回片段相关率略有下降，因此不能只挑好看的指标。无答案准确率虽然达到百分之百，但仅有三个样本，不构成泛化保证。这些数据验证的是词法检索，不是模型回答准确率，也不是混合检索优于词法的质量证明。后续还需要固定真实问题集继续验证。")

    s=page("21  成果总结与仍需完善的部分","总结")
    smallcard(s,"本项目已交付","学生与教师双端的教学流程\n课程知识、RAG 与可追溯引用\n结构化诊断、批阅和工程验证",.8,1.95,5.7,1.62)
    smallcard(s,"当前边界","尚无在线编译判题与作业版本历史\n掌握度为参考，非精确测评\n真实模型与学习成效仍需验证",6.88,1.95,5.7,1.62,AMBER)
    image(s,"student-home",.8,3.93,3.67,1.4,"学生任务")
    image(s,"knowledge-detail",4.84,3.93,3.67,1.4,"课程证据")
    image(s,"grading",8.88,3.93,3.67,1.4,"教师反馈")
    speak(s,"成果总结",
          "项目已完成双端教学流程、课程检索和结构化诊断，并补充了验证与恢复机制。后续将重点检验真实问答质量和课堂适配性。我的汇报到这里，谢谢各位老师。",
          "最后总结本项目已经交付的成果。我们实现了学生和教师两类角色的教学流程，将课程知识、RAG 检索、结构化诊断和教师反馈连接起来，并补充了界面恢复、版本化索引和自动化验证。项目的边界也比较明确：还没有在线编译判题和完整作业版本历史，掌握度是参考值，真实模型回答与学习成效尚需系统评估。后续会优先扩充教师认可的真实问题，比较词法与混合检索，再开展小范围课堂试用。我的汇报到这里，谢谢各位老师，欢迎批评指正。")

    s=page("22  备查：资料来源与常见答辩问题","附录 · 可按需要跳过")
    text(s,"源码与验证依据",.85,1.98,2.55,.37,18,BLUE,True)
    text(s,"Liqingqing001/Heuristic-agent · f1396f1\nREADME、索引实现改动文档、32 题评测集\n本次截图、测试日志、评测 JSON 与逐字稿随包提供",3.65,1.98,8.9,1.02,16,INK)
    text(s,"为什么不用 Chroma？",.85,3.35,2.7,.37,17,BLUE,True)
    text(s,"当前课程规模较小；NumPy 足够，并规避本机原生扩展兼容问题。\n语料大幅增长后，再评估 ANN 或其他存储方案。",3.65,3.35,8.9,.8,16,INK)
    text(s,"是否已经证明教学效果？",.85,4.62,2.7,.37,17,BLUE,True)
    text(s,"尚未。界面与测试证明工程实现；离线样本验证部分检索行为。\n真实模型质量、提示层级适配与学习效果需要独立评估。",3.65,4.62,8.9,.8,16,INK)
    speak(s,"答辩备查",
          "如果老师进一步询问，可以从源码、截图、测试日志和评测报告追溯依据。我们将工程实现、检索指标和教学效果分别验证，不把它们混为同一个结论。",
          "这一页是答辩备查，不必在正式汇报中逐项展开。关于为什么选择 NumPy，主要依据是当前语料规模和本机原生库兼容问题，而不是宣称它在所有规模下都优于专业向量数据库。关于教学效果，目前只有工程测试和小规模离线检索证据，还没有完成真实课堂效果研究。关于复现，随包提供截图、测试日志、评测 JSON、制作脚本和完整逐字稿，便于核查。")

def verify_and_render():
    from docx import Document
    from docx.shared import Pt as DocPt
    from docx.oxml import OxmlElement as DocElement
    from docx.oxml.ns import qn
    path=OUT/"Zhiyu_Final_Report.pptx"
    prs.save(path);check=Presentation(path)
    expected=22
    assert len(check.slides)==expected
    assert len(READ_ALOUD)==expected==len(notes)
    pictures=0
    for i,s in enumerate(check.slides,1):
        assert s.notes_slide.notes_text_frame.text.strip()
        assert any(sh.has_text_frame and "本页讲述" in sh.text for sh in s.shapes)
        for sh in s.shapes:
            if sh.shape_type==13:pictures+=1
            assert sh.left>=0 and sh.top>=0,(i,sh.name)
            assert sh.left+sh.width <= check.slide_width+10,(i,sh.name,"width")
            assert sh.top+sh.height <= check.slide_height+10,(i,sh.name,"height")
    assert pictures>=25
    spoken_chars=sum(len(x["script"]) for x in READ_ALOUD)
    (OUT/"逐字讲稿.txt").write_text("\n\n".join(f"第{x['slide']:02d}页  {x['title']}\n\n{x['script']}" for x in READ_ALOUD),encoding="utf-8")
    (OUT/"页面口播与备注.json").write_text(json.dumps(READ_ALOUD,ensure_ascii=False,indent=2),encoding="utf-8")
    doc=Document()
    normal=doc.styles["Normal"];normal.font.name=FONT;normal.font.size=DocPt(12)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"),FONT)
    doc.add_heading("数据结构智育助教：最终汇报逐字稿",0)
    doc.add_paragraph("使用方法：按页码逐段朗读；PPT下方“本页讲述”为简版，演讲者备注与本稿为展开版。第22页是答辩备查，可按需要跳过。截图为实际界面中的临时演示数据，未调用真实大模型。")
    for x in READ_ALOUD:
        doc.add_heading(f"第{x['slide']:02d}页  {x['title']}",1)
        doc.add_paragraph(x["script"])
    speech_path=OUT/"Read_Aloud_Script.docx";doc.save(speech_path)
    for file in [path,speech_path]:
        run(["libreoffice","-env:UserInstallation=file:///tmp/zhiyu-final-office","--headless","--convert-to","pdf","--outdir",str(OUT),str(file)])
    pdf=path.with_suffix(".pdf");assert pdf.exists()
    info=run(["pdfinfo",str(pdf)]);assert re.search(r"Pages:\s+22\b",info),info
    assert speech_path.with_suffix(".pdf").exists()
    preview=Path(tempfile.mkdtemp(prefix="zhiyu-final-preview-"))
    run(["pdftoppm","-scale-to","1280","-png",str(pdf),str(preview/"slide")])
    files=sorted(preview.glob("slide-*.png"));assert len(files)==expected
    sheet=Image.new("RGB",(1480,6*233+20),"#E8EDF5");d=ImageDraw.Draw(sheet)
    prevout=OUT/"previews";prevout.mkdir(exist_ok=True)
    for i,file in enumerate(files,1):
        im=Image.open(file).convert("RGB");im.thumbnail((360,203))
        x=20+((i-1)%4)*365;y=20+((i-1)//4)*233
        sheet.paste(im,(x,y));d.text((x+8,y+206),f"{i:02d}",fill="#20324E")
        shutil.copy(file,prevout/f"slide-{i:02d}.png")
    sheet.save(OUT/"slides-overview.png")
    evidence.update({"source_commit":SOURCE,"slide_count":expected,"picture_count":pictures,"rendered_pdf_pages":expected,"read_aloud_bands":expected,"full_script_characters":spoken_chars,"architecture_first":True,"format":"16:9; editable text/diagrams; actual screenshots; visible narration and full notes"})
    (OUT/"verification.json").write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding="utf-8")
    print("FINAL PRESENTATION VERIFIED:",expected,"slides;",pictures,"project screenshots;",spoken_chars,"script characters")

if __name__=="__main__":
    prepare_and_capture()
    build_deck()
    verify_and_render()
