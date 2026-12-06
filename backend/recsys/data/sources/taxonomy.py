"""Department taxonomy and rule-based mappings from source labels to it.

The platform groups resources by university department. Sources use their own labels
(Chinese Ministry-of-Education discipline names in MOOCCubeX, MIT department names, OpenAlex
fields, O*NET SOC groups, Open Library subjects). The mappings below are explicit, auditable
rules written for this project — not learned and not taken from the sources. Unmapped labels
fall into "Other" so nothing is silently dropped. New faculties are added by extending the dicts.
"""

from __future__ import annotations

DEPARTMENTS = [
    "Information Technology",
    "Computer Science",
    "Software Engineering",
    "Information Systems",
    "Data Science",
    "Mathematics",
    "Engineering",
    "Business Administration",
    "Economics",
    "Natural Sciences",
    "Medicine & Health",
    "Humanities & Social Sciences",
    "Other",
]

# English labels for the first-level disciplines of the Chinese MoE catalogue (1997) used by
# MOOCCubeX. Translated by the project for display; the original label is always kept.
MOE_FIELD_EN: dict[str, str] = {
    "计算机科学与技术": "Computer Science and Technology", "软件工程": "Software Engineering",
    "信息与通信工程": "Information and Communication Engineering", "电子科学与技术": "Electronic Science and Technology",
    "控制科学与工程": "Control Science and Engineering", "管理科学与工程": "Management Science and Engineering",
    "情报与档案管理": "Library, Information and Archives Management", "工商管理": "Business Administration",
    "公共管理": "Public Administration", "农林经济管理": "Agricultural and Forestry Economic Management",
    "应用经济学": "Applied Economics", "理论经济学": "Theoretical Economics", "数学": "Mathematics",
    "统计学": "Statistics", "系统科学": "Systems Science", "物理学": "Physics", "化学": "Chemistry",
    "生物学": "Biology", "地理学": "Geography", "大气科学": "Atmospheric Science", "海洋科学": "Marine Science",
    "地球物理学": "Geophysics", "地质学": "Geology", "天文学": "Astronomy", "力学": "Mechanics",
    "机械工程": "Mechanical Engineering", "光学工程": "Optical Engineering",
    "仪器科学与技术": "Instrument Science and Technology", "材料科学与工程": "Materials Science and Engineering",
    "冶金工程": "Metallurgical Engineering", "动力工程及工程热物理": "Power Engineering and Engineering Thermophysics",
    "电气工程": "Electrical Engineering", "建筑学": "Architecture", "土木工程": "Civil Engineering",
    "水利工程": "Hydraulic Engineering", "测绘科学与技术": "Surveying and Mapping",
    "化学工程与技术": "Chemical Engineering and Technology", "地质资源与地质工程": "Geological Resources and Engineering",
    "矿业工程": "Mining Engineering", "石油与天然气工程": "Petroleum and Natural Gas Engineering",
    "纺织科学与工程": "Textile Science and Engineering", "轻工技术与工程": "Light Industry Technology and Engineering",
    "交通运输工程": "Transportation Engineering", "船舶与海洋工程": "Naval Architecture and Ocean Engineering",
    "航空宇航科学与技术": "Aeronautical and Astronautical Science", "兵器科学与技术": "Armament Science and Technology",
    "核科学与技术": "Nuclear Science and Technology", "农业工程": "Agricultural Engineering",
    "林业工程": "Forestry Engineering", "环境科学与工程": "Environmental Science and Engineering",
    "生物医学工程": "Biomedical Engineering", "食品科学与工程": "Food Science and Engineering",
    "作物学": "Crop Science", "园艺学": "Horticulture", "植物保护": "Plant Protection", "畜牧学": "Animal Science",
    "兽医学": "Veterinary Medicine", "基础医学": "Basic Medicine", "临床医学": "Clinical Medicine",
    "口腔医学": "Stomatology", "公共卫生与预防医学": "Public Health and Preventive Medicine",
    "中医学": "Traditional Chinese Medicine", "基础中医学": "Basic Traditional Chinese Medicine",
    "临床中医学": "Clinical Traditional Chinese Medicine", "中药学": "Chinese Materia Medica", "药学": "Pharmacy",
    "哲学": "Philosophy", "法学": "Law", "政治学": "Political Science", "社会学": "Sociology",
    "民族学": "Ethnology", "教育学": "Education", "心理学": "Psychology", "体育学": "Sports Science",
    "中国语言文学": "Chinese Language and Literature", "外国语言文学": "Foreign Languages and Literature",
    "新闻传播学": "Journalism and Communication", "艺术学": "Arts", "历史学": "History",
    "科学技术史": "History of Science and Technology", "军队政治工作学": "Military Political Work",
    "军事思想及军事历史": "Military Thought and History", "战术学": "Military Tactics", "战略学": "Military Strategy",
    "战役学": "Military Campaign Studies", "军队指挥学": "Military Command", "军制学": "Military Organisation",
    "军事后勤学与军事装备学": "Military Logistics and Equipment", "马克思主义理论": "Marxist Theory",
}

_MOE_DEPARTMENT: dict[str, list[str]] = {
    "计算机科学与技术": ["Computer Science", "Information Technology"],
    "软件工程": ["Software Engineering", "Computer Science"],
    "信息与通信工程": ["Information Technology", "Engineering"],
    "电子科学与技术": ["Engineering", "Information Technology"],
    "控制科学与工程": ["Engineering"],
    "管理科学与工程": ["Information Systems", "Business Administration"],
    "情报与档案管理": ["Information Systems"],
    "工商管理": ["Business Administration"], "公共管理": ["Business Administration"],
    "农林经济管理": ["Economics"], "应用经济学": ["Economics"], "理论经济学": ["Economics"],
    "数学": ["Mathematics"], "统计学": ["Data Science", "Mathematics"], "系统科学": ["Mathematics", "Engineering"],
}
_MOE_NATURAL = {"物理学", "化学", "生物学", "地理学", "大气科学", "海洋科学", "地球物理学", "地质学", "天文学"}
_MOE_MEDICINE = {"基础医学", "临床医学", "口腔医学", "公共卫生与预防医学", "中医学", "基础中医学", "临床中医学", "中药学",
                 "药学", "兽医学"}
_MOE_HUMANITIES = {"哲学", "法学", "政治学", "社会学", "民族学", "教育学", "心理学", "体育学", "中国语言文学", "外国语言文学",
                   "新闻传播学", "艺术学", "历史学", "科学技术史", "马克思主义理论"}


def moe_field_departments(field: str) -> list[str]:
    if field in _MOE_DEPARTMENT:
        return _MOE_DEPARTMENT[field]
    if field in _MOE_NATURAL:
        return ["Natural Sciences"]
    if field in _MOE_MEDICINE:
        return ["Medicine & Health"]
    if field in _MOE_HUMANITIES:
        return ["Humanities & Social Sciences"]
    if field.endswith("工程") or field.endswith("技术") or field in {"力学", "建筑学"}:
        return ["Engineering"]
    return ["Other"]


# MIT department names (as returned by the MIT Learn API).
_MIT_DEPARTMENT: dict[str, list[str]] = {
    "Electrical Engineering and Computer Science": ["Computer Science", "Software Engineering", "Engineering"],
    "Mathematics": ["Mathematics"],
    "Economics": ["Economics"],
    "Sloan School of Management": ["Business Administration", "Information Systems"],
    "Institute for Data, Systems, and Society": ["Data Science"],
    "Brain and Cognitive Sciences": ["Natural Sciences"],
    "Physics": ["Natural Sciences"], "Chemistry": ["Natural Sciences"], "Biology": ["Natural Sciences"],
    "Earth, Atmospheric, and Planetary Sciences": ["Natural Sciences"],
    "Health Sciences and Technology": ["Medicine & Health"],
    "Urban Studies and Planning": ["Humanities & Social Sciences"],
    "Comparative Media Studies/Writing": ["Humanities & Social Sciences"],
    "Comparative Media Studies": ["Humanities & Social Sciences"],
    "Linguistics and Philosophy": ["Humanities & Social Sciences"], "History": ["Humanities & Social Sciences"],
    "Political Science": ["Humanities & Social Sciences"], "Anthropology": ["Humanities & Social Sciences"],
    "Literature": ["Humanities & Social Sciences"], "Music and Theater Arts": ["Humanities & Social Sciences"],
    "Global Languages": ["Humanities & Social Sciences"],
    "Science, Technology, and Society": ["Humanities & Social Sciences"],
    "Women's and Gender Studies": ["Humanities & Social Sciences"],
    "Architecture": ["Engineering"],
}
_MIT_DS_TOPICS = {"Data Science", "Data Mining", "Machine Learning", "Statistics", "Probability and Statistics"}
_MIT_IS_TOPICS = {"Information Technology", "Management Information Systems"}
_MIT_SE_TOPICS = {"Software Design and Engineering", "Programming Languages"}


def mit_departments(department_names: list[str], topics: list[str]) -> list[str]:
    out: list[str] = []
    for name in department_names:
        mapped = _MIT_DEPARTMENT.get(name)
        if mapped is None and "Engineering" in name:
            mapped = ["Engineering"]
        out.extend(mapped or ["Other"])
    topic_set = set(topics)
    if topic_set & _MIT_DS_TOPICS:
        out.append("Data Science")
    if topic_set & _MIT_IS_TOPICS:
        out.append("Information Systems")
    if topic_set & _MIT_SE_TOPICS:
        out.append("Software Engineering")
    if "Computer Science" in topic_set:
        out.append("Computer Science")
    return _dedupe(out) or ["Other"]


# OpenAlex field / subfield display names -> departments.
_OPENALEX_SUBFIELD: dict[str, list[str]] = {
    "Artificial Intelligence": ["Computer Science", "Data Science"],
    "Computer Vision and Pattern Recognition": ["Computer Science", "Data Science"],
    "Information Systems": ["Information Systems"],
    "Software": ["Software Engineering"],
    "Computer Networks and Communications": ["Information Technology"],
    "Hardware and Architecture": ["Computer Science", "Engineering"],
    "Signal Processing": ["Engineering"],
    "Human-Computer Interaction": ["Computer Science", "Software Engineering"],
    "Computational Theory and Mathematics": ["Computer Science", "Mathematics"],
    "Computer Science Applications": ["Computer Science", "Information Technology"],
    "Statistics and Probability": ["Data Science", "Mathematics"],
    "Information Systems and Management": ["Information Systems", "Business Administration"],
    "Management Information Systems": ["Information Systems"],
    "Strategy and Management": ["Business Administration"],
    "Marketing": ["Business Administration"],
    "Finance": ["Economics", "Business Administration"],
    "Economics and Econometrics": ["Economics"],
}
_OPENALEX_FIELD: dict[str, list[str]] = {
    "Computer Science": ["Computer Science"],
    "Mathematics": ["Mathematics"],
    "Engineering": ["Engineering"],
    "Economics, Econometrics and Finance": ["Economics"],
    "Business, Management and Accounting": ["Business Administration"],
    "Decision Sciences": ["Data Science", "Business Administration"],
}


def openalex_departments(field: str | None, subfield: str | None) -> list[str]:
    out = list(_OPENALEX_SUBFIELD.get(subfield or "", []))
    out.extend(_OPENALEX_FIELD.get(field or "", []))
    return _dedupe(out) or ["Other"]


def onet_departments(soc_code: str, title: str) -> list[str]:
    """O*NET-SOC major/minor groups -> departments."""
    major, minor = soc_code[:2], soc_code[:4]
    t = title.lower()
    if minor == "15-1":  # computer occupations
        out = ["Information Technology", "Computer Science"]
        if any(w in t for w in ("software", "developer", "programmer", "quality assurance", "web")):
            out.append("Software Engineering")
        if any(w in t for w in ("data", "database", "business intelligence")):
            out.append("Data Science")
        if any(w in t for w in ("systems analyst", "information", "security", "network")):
            out.append("Information Systems")
        return _dedupe(out)
    if minor == "15-2":  # mathematical science occupations
        return ["Mathematics", "Data Science"] if any(w in t for w in ("data", "statistic", "operations")) \
            else ["Mathematics"]
    if soc_code.startswith("19-3011"):
        return ["Economics"]
    if major == "13":
        return ["Business Administration", "Economics"] if any(w in t for w in ("financ", "budget", "credit",
                                                                                 "invest")) \
            else ["Business Administration"]
    if major == "11":
        return ["Business Administration", "Information Systems"] if "information" in t or "computer" in t \
            else ["Business Administration"]
    if major == "17":
        return ["Engineering"]
    if major == "19":
        return ["Natural Sciences"]
    if major == "29" or major == "31":
        return ["Medicine & Health"]
    if major in ("21", "23", "25", "27"):
        return ["Humanities & Social Sciences"]
    return ["Other"]


def _dedupe(values: list[str]) -> list[str]:
    seen: set[str] = set()
    return [v for v in values if not (v in seen or seen.add(v))]
