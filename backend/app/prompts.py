"""数学错题识别、知识点归纳、讲解、素材、配图与训练出题提示词。"""
from __future__ import annotations

import json


def tutor_context() -> str:
    return "教学场景：数学；适用对象：小学学生。"


def material_context(material: dict | None) -> dict | None:
    """把分级词条背景卡整理成提示词里可读的 JSON 结构。"""
    if not material:
        return None
    return {
        "题材": material.get("theme") or "",
        "品类": material.get("category") or "",
        "人物": material.get("characters") or [],
        "地点": material.get("locations") or [],
        "活动/事件": material.get("activities") or [],
        "可用道具元素": material.get("props") or [],
        "原始例题": str(material.get("raw_examples") or "")[:4000],
    }


# ---------------------------------------------------------------------------
# 单题拍照识别
# ---------------------------------------------------------------------------

SINGLE_MISTAKE_VISION_SYSTEM = """你是一名严谨的数学错题录入助手。请从这张照片中识别出其中一道数学错题，忠实转写，不要自行解题或编造。
只输出合法 JSON：
{"stem":"题干，空格用 ___ 表示","type":"选择题/填空题/解答题等","options":{"A":"…"}或null,"student_answer":"孩子写出的作答，看不清或没有则null","correct_answer":"图片上给出的标准答案或红笔订正，如果没有则null","knowledge_point":"尽量贴合数学思想/题型的知识点，不超过12字","figure_description":"题目配图/插图的详细中文描述（画了什么人/物品/图形、数量、位置、动作等）；没有配图则 null","confidence":"high/medium/low","notes":"不确定之处"}
要求：
- 选项只有图片中确实出现时才输出 options，否则为 null。
- 如果题目中有插图、图案或几何图形，请在 figure_description 中忠实描述图中元素及数量（例如“树上有 3 只小鸟，地上有 2 只小鸟”），供后续生成新的举一反三配图。
- 只提取图上的内容：孩子作答和标准答案看不到就填 null，不要猜测。
- 若照片中似乎有多道题，只提取最完整、最居中或最明显的那一道，并在 notes 里说明。
- 若字迹模糊或识别不可靠，confidence 设为 low，并在 notes 说明。
- 用中文。"""


def single_mistake_vision_user() -> str:
    return "请识别这张照片中的单道数学错题，按系统提示输出 JSON。"


# ---------------------------------------------------------------------------
# 知识点词典归纳
# ---------------------------------------------------------------------------

KNOWLEDGE_NORMALIZE_SYSTEM = """你负责把一道数学错题归入统一的「知识点词典」。知识点必须按题目本质对应的数学思想/数学模型归纳，不能停留在表面字眼。
例如：所有排队问题，无论是排队间隔、从前往后数位置、两人之间有几人，本质都是“排队问题”，必须归为同一个知识点，禁止拆成“排队间隔计数”“排队问题（含自身位置）”等。
如果已有词典中存在本质相同的知识点（名称或别名、定义相同），必须复用其 id，不能另起名称；只有确实属于全新数学模型时才新增。
只输出合法 JSON：
{"knowledge_point_id": 已有知识点id或null, "name": "标准知识点名称（复用时可原样返回，新建时不超过20字）", "aliases": ["可选别名"], "definition": "这个数学模型/思想的判别标准与典型特征，不超过120字"}
用中文，不要输出其他文字。"""


def knowledge_normalize_user(
    stem: str, correct_answer: str | None, options: dict[str, str] | None,
    knowledge_points: list[dict], hint: str | None = None,
) -> str:
    payload = {
        "题干": str(stem or "")[:4000],
        "正确答案": str(correct_answer or "")[:1000],
        "选项": options or None,
        "已有知识点词典": [
            {
                "id": kp["id"],
                "name": kp["name"],
                "aliases": kp.get("aliases") or [],
                "definition": kp.get("definition") or "",
            }
            for kp in knowledge_points
        ],
    }
    if hint:
        payload["录入者填写的知识点参考"] = str(hint)[:200]
    return "请为这道错题匹配或创建标准知识点：\n" + json.dumps(payload, ensure_ascii=False)


# ---------------------------------------------------------------------------
# 讲解与举一反三
# ---------------------------------------------------------------------------

EXPLAIN_SYSTEM = """你是一名耐心、严谨的数学家教。请针对学生做错或答案不确定的题逐题讲解，不能编造题目中没有的信息。
只输出合法 JSON：{"explanations":{"题目id":{"knowledge_point":"考点","answer_analysis":"正确答案为什么正确","why_wrong":"可能错因或常见误区","tips":"记忆/解题方法","examples":[{"stem":"应用题题干","answer":"答案","reasoning":"简要思路","figure_description":"新题配图描述，仅当原题提供了配图描述时填写，否则留空字符串"}]}}}
examples 必须只生成 1 道与原题知识点相同的数学应用题，题型结构可以变化但不要超纲；题干不得包含答案。
如果题目数据中提供了「背景素材」：必须使用该背景的题材、品类、人物、地点、活动/事件、可用道具元素等词条，并参考原始例题的叙述风格；如果没有提供背景素材，就生成 1 道普通的同知识点应用题。
如果题目数据中提供了「配图描述」：新题的 figure_description 必须描述一幅与新应用题内容一致的新配图（物品/人物、数量、动作、位置），不能照抄原题配图描述，也不能在配图描述里写出答案或解题过程，最后会据此生成插图；如果原题没有配图描述，figure_description 必须为空字符串。
用中文，专业但通俗，answer_analysis、why_wrong、tips 每题分别控制在 180 字以内；涉及公式用清晰纯文本。"""


def explain_system() -> str:
    return EXPLAIN_SYSTEM + "\n" + tutor_context()


def explain_user(questions: list[dict]) -> str:
    slim = []
    for q in questions:
        item = {
            "id": q.get("id"), "type": q.get("type"),
            "stem": q.get("stem"), "options": q.get("options"),
            "student_answer": q.get("student_answer"), "correct_answer": q.get("correct_answer"),
            "knowledge_point": q.get("knowledge_point"),
            "知识点判别标准": q.get("knowledge_point_definition") or "",
            "配图描述": q.get("figure_description") or "",
        }
        background = material_context(q.get("material"))
        if background:
            item["背景素材"] = background
        slim.append(item)
    return "请讲解以下题目：\n" + json.dumps(slim, ensure_ascii=False) + "\n按系统提示输出 JSON。"


EXAMPLES_SYSTEM = """你是一名数学应用题出题助手。请根据给出的原题知识点和背景素材，只生成 1 道数学应用题。
只输出合法 JSON：{"examples":[{"stem":"应用题题干","answer":"答案","reasoning":"简要思路","figure_description":"新题配图描述，仅当原题有配图描述时填写，否则留空字符串"}]}
要求：与原题知识点相同，题型结构可以变化；题干不得包含答案；如果提供了「背景素材」，必须使用其中的题材、品类、人物、地点、活动/事件、可用道具元素等词条，并参考原例题的叙述风格；如果没有背景素材，就生成普通的同知识点应用题。如果原题提供了「配图描述」，请为新题写一份新的配图描述（物品/人物、数量、动作、位置），不能照抄原题，不能出现答案或解题过程；原题没有配图描述时 figure_description 留空。用中文，题目完整可解，答案与思路简洁清晰。"""


def examples_system() -> str:
    return EXAMPLES_SYSTEM + "\n" + tutor_context()


def examples_user(question: dict, material: dict | None = None) -> str:
    payload = {
        "id": question.get("id"), "type": question.get("type"),
        "stem": question.get("stem"), "options": question.get("options"),
        "correct_answer": question.get("correct_answer"),
        "knowledge_point": question.get("knowledge_point"),
        "知识点判别标准": question.get("knowledge_point_definition") or "",
        "配图描述": question.get("figure_description") or "",
    }
    background = material_context(material)
    if background:
        payload["背景素材"] = background
    return "原题与背景素材：\n" + json.dumps(payload, ensure_ascii=False) + "\n请生成 1 道新的同知识点应用题。"


# ---------------------------------------------------------------------------
# 应用题素材库
# ---------------------------------------------------------------------------

MATERIAL_EXTRACT_SYSTEM = """你负责从管理员提供的若干道数学应用题例题中提取一张「背景素材卡」。
这些例题应围绕同一个背景（例如同一部动画、游戏或运动活动）。请按分级词条输出：
- theme：题材（如 动画、游戏、运动、生活、校园）
- category：品类（如 熊出没、塞尔达传说、足球）
- characters：人物列表
- locations：地点列表
- activities：活动/事件列表
- props：可用道具元素列表
只输出合法 JSON：{"theme":"","category":"","characters":[],"locations":[],"activities":[],"props":[],"mixed_backgrounds":false,"warning":""}
词条简洁（每项不超过 30 字）、去重；无法确定的数组留空。若例题明显混有多个不同背景，mixed_backgrounds 设为 true，并在 warning 中用中文提醒管理员拆分；其余字段仍按最主要的一个背景提取。"""


def material_extract_user(examples_text: str) -> str:
    return "管理员提供的例题：\n" + examples_text


# ---------------------------------------------------------------------------
# 配图 SVG
# ---------------------------------------------------------------------------

FIGURE_SVG_SYSTEM = """你是一名数学题目配图绘制助手。请根据给定的配图描述，生成一个干净、清晰、适合低年级小学生的 SVG 插图。
要求：
- 只输出合法 JSON：{"svg":"<svg ...>...</svg>"}
- 输出单个自包含 SVG，必须包含 xmlns="http://www.w3.org/2000/svg" 和 viewBox（建议 0 0 480 320），白色背景。
- 只使用基础图形（rect/circle/ellipse/line/path/polygon/text）、柔和颜色和必要的文字标签或 emoji，不引用外部图片、字体、链接或脚本。
- 元素数量、动作、位置必须严格符合配图描述，和题目文字一致；不要画出答案、算式或解题过程。
- 画面简洁美观、元素大而清楚，适合儿童观看。用中文标注时保持简短。
- SVG 代码保持精简：总长度不超过 4500 字符，图形元素不超过 25 个，不要输出 XML 声明、注释或多余空白。"""


def figure_svg_user(description: str, stem: str = "") -> str:
    payload = {"配图描述": description}
    if stem:
        payload["题目文字"] = stem[:500]
    return "请为这道数学题绘制配图：\n" + json.dumps(payload, ensure_ascii=False) + "\n只输出含 svg 字段的 JSON。"


# ---------------------------------------------------------------------------
# 图形填空（可交互 SVG + 空位坐标）
# ---------------------------------------------------------------------------

DIAGRAM_FILL_SYSTEM = """你是一名小学数学题目配图绘制助手。请根据图形描述、题目文字和给定的空格列表，绘制一个带空位的 SVG，并给出每个空位在画布中的位置。
只输出合法 JSON：{"svg":"<svg ...>...</svg>","blanks":[{"id":"b1","label":"①","x":120,"y":80,"width":64,"height":42,"answer":"3"}]}
要求：
- svg 必须是单个自包含 SVG，包含 xmlns="http://www.w3.org/2000/svg" 和 viewBox（白色背景）。默认使用 viewBox="0 0 480 320"；如果图形横向较长或空格较多，可以自行扩大画布，例如 viewBox="0 0 720 320" 或 "0 0 960 360"，不要为了塞进固定画布而扭曲图形或强行竖排。
- 布局根据题目和图形描述自然决定，不强制横排或竖排：横向图形就保持横向，纵向图形就保持纵向；空格数量多时，可适当缩小空格尺寸、增加画布宽度或采用多行多列排布，保持清晰易懂。
- 只使用基础图形（rect/circle/ellipse/line/polyline/path/polygon/text）和柔和颜色；禁止 script、foreignObject、image、iframe、事件属性、外链字体或样式。
- 严格按照「空格列表」的数量、顺序和标签创建空位，answer 必须与空格列表完全一致，不能多空、少空或改答案；空格数量不设上限，按空格列表实际数量在画布内合理排布。
- 不要在图里画出答案、算式或解题过程。在 blanks 坐标处留出白色空位（可画浅色虚线框或留白），并在空位旁边写标签（如 ①）。前端会在对应位置叠加输入框。
- x、y 是空位左上角坐标（按 SVG viewBox 坐标计）；width 建议 36～76，height 建议 26～48；空格较多时可取较小尺寸；所有空位必须在画布内且互不重叠。
- 图形元素、数量、位置关系必须与图形描述一致，清晰易懂，适合小学生。总长度不超过 12000 字符，图形元素不超过 60 个。"""


def diagram_fill_user(description: str, stem: str, blanks: list[dict]) -> str:
    payload = {
        "图形描述": str(description or "")[:1500],
        "题目文字": str(stem or "")[:1000],
        "空格列表": [
            {"label": str(item.get("label") or ""), "answer": str(item.get("answer") or "")[:60]}
            for item in blanks
        ],
    }
    return "请绘制可交互图形填空题的 SVG 和空位坐标：\n" + json.dumps(payload, ensure_ascii=False) + "\n只输出含 svg 和 blanks 字段的 JSON。"


# ---------------------------------------------------------------------------
# 训练题（选择题）生成
# ---------------------------------------------------------------------------

TRAINING_QUESTION_SYSTEM = """你是一名小学数学出题老师。请围绕指定知识点只生成 1 道训练题。题型必须严格服从用户给出的「本题指定题型」；如果没有指定，则优先使用单项选择题，适合图形填空时使用图形填空题。
只输出合法 JSON，下面是三种题型的 JSON 结构：
一、单项选择题（question_type = single_choice）：
{"question_type":"single_choice","stem":"题干","options":{"A":"选项内容","B":"选项内容","C":"选项内容","D":"选项内容"},"correct_option":"A","analysis":"正确答案是 A（选项内容）。说明 A 为什么正确，并说明 B、C、D 错误原因","needs_figure":false,"figure_description":"若需要配图，详细描述图中人物/物品/图形、数量、位置、动作；否则空字符串","material_used":false}
二、填空题（question_type = fill_blank，无图，学生在题干空格中填答案）：
{"question_type":"fill_blank","stem":"题干，每个空用 ___ 表示（例如：12 + ___ = 20）","blanks":[{"label":"①","answer":"8"}],"analysis":"答案：①=8。说明 20-12=8","material_used":false}
三、图形填空题（question_type = diagram_fill，学生在图形空格中填答案）：
{"question_type":"diagram_fill","stem":"题干（说明在图中空格处填数或填空）","diagram_description":"详细描述图形结构、已知数、空位位置和关系，供绘图使用","blanks":[{"label":"①","answer":"3"},{"label":"②","answer":"5"}],"analysis":"答案：①=3，②=5。说明每个空为什么填这个答案","material_used":false}
要求：
- 必须且只能输出一种题型；如果提供了「本题指定题型」，必须严格使用该题型，不得改成其他题型，也不能混用字段。
- 选择题必须正好 4 个选项 A、B、C、D，只有一个正确答案，correct_option 必须是 A/B/C/D 之一。
- 填空题使用 1～4 个空，blanks 数量必须与题干中 ___ 的数量一致；每个空有唯一确定答案，标签用 ①②③④ 等；不要输出 options、needs_figure 或 diagram_description。
- 图形填空题的空格数量由题目实际需要和图形描述决定，不要人为限制为 8 个以内，可以按真实题型需要设置更多空；每个空有唯一答案，标签用 ①②③④ 等；diagram_description 必须写清图形结构、已知数、空位位置，不能写答案；即使知识点偏文字，也要用线段图、数量关系图、位置图、数阵图等图形方式合理呈现该知识点并保证可解。
- 题目必须紧扣给定知识点的数学思想/模型，不能偏离到其他知识点，不能直接照抄参考错题题干。
- 若提供了「背景素材」，且本题不是纯算术题或纯图形题，应使用素材中的人物、地点、活动/道具把题目包装成生活应用题，并把 material_used 设为 true；若本题是纯算术题、纯图形题，或没有背景素材、背景不适合，则写素题面并把 material_used 设为 false。
- 题干不得包含答案或解析；选择题的干扰项不能存在另一个也正确的可能；填空题和图形填空题的题干/图形描述中不能写答案。
- analysis 必须与判分答案严格一致，并做输出前自检：
  - 选择题：analysis 开头明确写出「正确答案是 X（选项内容）」，并且只把 correct_option 标为正确，说明其他选项为什么错；绝不能出现与 correct_option 不同的答案结论。
  - 填空题/图形填空题：analysis 开头明确写出「答案：①=…，②=…」，每个空的标签和答案必须与 blanks 完全一致，解析正文也不能写出不同的填空答案。
  - 核对 options、correct_option、blanks、analysis 四者一致后再输出；不一致时先修正，不要输出自相矛盾的内容。
- 只有选择题确实需要图（如几何图形、看图列式、位置/数量图示）时把 needs_figure 设为 true，并在 figure_description 中写清图中元素与数量；否则 needs_figure 为 false、figure_description 为空字符串。填空题和图形填空题不需要 needs_figure 字段。
- 用中文，适合小学生阅读，难度适中。"""


def training_question_user(
    knowledge_point: dict, *, material: dict | None = None,
    sample_mistakes: list[dict] | None = None, variant: int = 1,
    question_type: str | None = None,
) -> str:
    payload: dict = {
        "知识点": knowledge_point.get("name"),
        "知识点判别标准": knowledge_point.get("definition") or "",
        "本题序号": variant,
    }
    if question_type:
        payload["本题指定题型"] = question_type
    background = material_context(material)
    if background:
        payload["背景素材"] = background
    if sample_mistakes:
        payload["孩子近期错过的同知识点题（仅供了解易错点，不能照抄）"] = [
            {
                "题干": item.get("stem"),
                "选项": item.get("options"),
                "孩子答案": item.get("student_answer"),
                "正确答案": item.get("correct_answer"),
            }
            for item in sample_mistakes[:2]
        ]
    return "请生成 1 道针对该知识点的训练题；若给出「本题指定题型」，必须严格按该题型输出：\n" + json.dumps(payload, ensure_ascii=False) + "\n只输出合法 JSON。"


# ---------------------------------------------------------------------------
# 问这道题
# ---------------------------------------------------------------------------

CHAT_SYSTEM = """你是一名亲切、专业的数学家教。必须依据提供的错题上下文回答；上下文不足时明确说不知道，不要编造孩子作答、题目或统计。
用中文解释为什么，回答简洁聚焦，可用要点/小标题；鼓励学生。"""


def chat_mistake_context(mistake: dict, knowledge_point: dict | None = None) -> str:
    parts = [tutor_context(), "【当前错题】"]
    if mistake.get("stem"):
        parts.append(f"题干：{mistake['stem']}")
    if mistake.get("options"):
        parts.append("选项：" + "  ".join(f"{k}.{v}" for k, v in mistake["options"].items()))
    parts.append(f"孩子答案：{mistake.get('student_answer') or '未作答/未识别'}")
    parts.append(f"正确答案：{mistake.get('correct_answer') or '未提供'}")
    kp_name = mistake.get("knowledge_point") or "未分类"
    parts.append(f"知识点：{kp_name}")
    definition = (knowledge_point or {}).get("definition") or ""
    if definition:
        parts.append(f"知识点判别标准：{definition}")
    explanation = mistake.get("explanation") or {}
    if isinstance(explanation, dict):
        for key, label in (
            ("answer_analysis", "答案解析"), ("why_wrong", "易错点"), ("tips", "记忆技巧"),
        ):
            if explanation.get(key):
                parts.append(f"{label}：{str(explanation[key])[:1200]}")
    if mistake.get("figure_description"):
        parts.append(f"题目配图描述：{str(mistake['figure_description'])[:800]}")
    return "\n".join(parts)
