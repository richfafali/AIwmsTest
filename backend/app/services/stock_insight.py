"""资讯及政策分析服务

聚合三类公开资讯源，做关键词级影响映射，输出：
  1. 资讯流（新闻联播 / 政策 / 财经快讯 / 财经要闻）与利好利空情绪
  2. 受影响板块排行与个股影响榜
  3. AI 产业链上下游热度分析

数据源：
  - 东方财富资讯栏目：https://np-listapi.eastmoney.com/comm/web/getNewsByColumns
  - 新浪财经 7x24：https://zhibo.sina.com.cn/api/zhibo/feed
  - 东方财富站内搜索（新闻联播要闻）：https://search-api-web.eastmoney.com/search/jsonp

所有判定均为关键词启发式，仅用于研究参考，不构成投资建议。
外部源不可用时回退内置参考主题，并在 degraded/fallback 字段中标记。
"""
import json
import re
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Referer": "https://finance.eastmoney.com/",
}

EM_NEWS_URL = "https://np-listapi.eastmoney.com/comm/web/getNewsByColumns"
SINA_LIVE_URL = "https://zhibo.sina.com.cn/api/zhibo/feed"
EM_SEARCH_URL = "https://search-api-web.eastmoney.com/search/jsonp"
CCTV_URL = "https://news.cctv.com/2019/07/gaiban/cmsdatainterface/page/news_1.jsonp?cb=news"

CACHE_TTL = 180
MAX_CACHE = 8

# ===== 政策判定关键词 =====
POLICY_KEYWORDS = (
    "国务院", "中共中央", "中央经济工作会议", "政治局", "发改委", "工信部", "财政部",
    "央行", "人民银行", "证监会", "金融监管总局", "商务部", "科技部", "能源局",
    "网信办", "国资委", "市场监管总局", "政策", "意见", "通知", "规划", "会议",
    "十五五", "新质生产力", "专项债", "降准", "降息", "减税", "补贴", "试点",
    "监管", "立法", "白皮书", "两会", "新闻联播", "人工智能+",
)

POSITIVE = (
    "利好", "支持", "鼓励", "加快", "推进", "突破", "增长", "提升", "扩容", "降准",
    "降息", "减税", "补贴", "获批", "中标", "订单", "涨价", "扩产", "投产", "量产",
    "超预期", "回购", "增持", "创新高", "上调", "向好", "复苏", "回暖", "刺激",
    "放宽", "松绑", "扭亏", "预增", "签署", "合作", "落地",
)
NEGATIVE = (
    "利空", "限制", "收紧", "处罚", "下滑", "亏损", "下降", "减持", "风险", "禁止",
    "反倾销", "关税", "制裁", "调查", "退市", "违规", "警示", "暂停", "取消",
    "暴跌", "大跌", "新低", "爆雷", "预亏", "诉讼", "停产", "召回",
)

# ===== 板块关键词与代表个股 =====
SECTORS = (
    {
        "name": "半导体 · 芯片",
        "desc": "设备 / 材料 / 设计 / 制造 / 封测",
        "keywords": (
            ("芯片", 3), ("半导体", 3), ("晶圆", 3), ("光刻", 3), ("存储", 2),
            ("HBM", 3), ("GPU", 3), ("CPU", 2), ("先进制程", 3), ("国产替代", 3),
            ("EDA", 3), ("封测", 2), ("射频", 2), ("功率器件", 2), ("碳化硅", 2),
        ),
        "stocks": (
            ("sh", "688981", "中芯国际"), ("sz", "002371", "北方华创"),
            ("sh", "688012", "中微公司"), ("sh", "603501", "韦尔股份"),
            ("sh", "603986", "兆易创新"), ("sh", "688008", "澜起科技"),
            ("sh", "688041", "海光信息"), ("sh", "688256", "寒武纪"),
            ("sh", "688525", "佰维存储"), ("sz", "301308", "江波龙"),
        ),
    },
    {
        "name": "算力基础设施",
        "desc": "光模块 / 服务器 / PCB / 液冷 / IDC",
        "keywords": (
            ("算力", 3), ("数据中心", 3), ("IDC", 3), ("服务器", 3), ("液冷", 3),
            ("光模块", 3), ("CPO", 3), ("交换机", 2), ("PCB", 2), ("铜连接", 3),
            ("英伟达", 3), ("算力租赁", 3), ("东数西算", 2),
        ),
        "stocks": (
            ("sz", "300308", "中际旭创"), ("sz", "300502", "新易盛"),
            ("sz", "300394", "天孚通信"), ("sz", "000977", "浪潮信息"),
            ("sh", "603019", "中科曙光"), ("sh", "601138", "工业富联"),
            ("sz", "002463", "沪电股份"), ("sz", "300476", "胜宏科技"),
            ("sz", "002837", "英维克"), ("sz", "300442", "润泽科技"),
        ),
    },
    {
        "name": "人工智能 · 大模型",
        "desc": "大模型 / Agent / AI 应用",
        "keywords": (
            ("人工智能", 3), ("大模型", 3), ("AI", 2), ("AIGC", 3), ("多模态", 3),
            ("智能体", 3), ("Agent", 3), ("推理", 2), ("算法", 2), ("OpenAI", 2),
            ("DeepSeek", 3), ("人工智能+", 3),
        ),
        "stocks": (
            ("sz", "002230", "科大讯飞"), ("sh", "688111", "金山办公"),
            ("sz", "300418", "昆仑万维"), ("sz", "300229", "拓尔思"),
            ("sh", "601360", "三六零"), ("sz", "300634", "彩讯股份"),
        ),
    },
    {
        "name": "人形机器人",
        "desc": "本体 / 减速器 / 丝杠 / 伺服 / 灵巧手",
        "keywords": (
            ("机器人", 3), ("人形机器人", 3), ("减速器", 3), ("丝杠", 3),
            ("灵巧手", 3), ("伺服", 2), ("具身智能", 3), ("特斯拉", 2),
        ),
        "stocks": (
            ("sz", "300124", "汇川技术"), ("sz", "002050", "三花智控"),
            ("sh", "601689", "拓普集团"), ("sh", "688017", "绿的谐波"),
            ("sh", "603728", "鸣志电器"), ("sz", "002472", "双环传动"),
            ("sz", "002747", "埃斯顿"), ("sz", "003021", "兆威机电"),
        ),
    },
    {
        "name": "消费电子 · 端侧AI",
        "desc": "AI 手机 / AI 眼镜 / 可穿戴",
        "keywords": (
            ("消费电子", 3), ("手机", 2), ("折叠屏", 2), ("AR", 2), ("VR", 2),
            ("可穿戴", 2), ("AI手机", 3), ("AI眼镜", 3), ("苹果", 2), ("端侧", 3),
        ),
        "stocks": (
            ("sz", "002475", "立讯精密"), ("sz", "002241", "歌尔股份"),
            ("sz", "300433", "蓝思科技"), ("sz", "002600", "领益智造"),
            ("sz", "002384", "东山精密"), ("sz", "002938", "鹏鼎控股"),
        ),
    },
    {
        "name": "信创 · 软件",
        "desc": "操作系统 / 数据库 / 工业软件",
        "keywords": (
            ("信创", 3), ("国产软件", 3), ("操作系统", 3), ("数据库", 2),
            ("网络安全", 2), ("工业软件", 3), ("鸿蒙", 3), ("自主可控", 3),
        ),
        "stocks": (
            ("sh", "600536", "中国软件"), ("sz", "002368", "太极股份"),
            ("sh", "600588", "用友网络"), ("sz", "300379", "东方通"),
            ("sz", "300598", "诚迈科技"), ("sh", "603138", "海量数据"),
        ),
    },
    {
        "name": "通信 · 卫星互联网",
        "desc": "主设备 / 光纤 / 卫星通信",
        "keywords": (
            ("5G", 2), ("6G", 3), ("卫星互联网", 3), ("卫星", 2), ("通信设备", 2),
            ("光纤", 2), ("低轨", 3), ("商业航天", 3),
        ),
        "stocks": (
            ("sz", "000063", "中兴通讯"), ("sh", "600498", "烽火通信"),
            ("sh", "600487", "亨通光电"), ("sh", "600522", "中天科技"),
            ("sh", "601698", "中国卫通"), ("sz", "300762", "上海瀚讯"),
        ),
    },
    {
        "name": "数据要素",
        "desc": "数据确权 / 交易 / 运营",
        "keywords": (
            ("数据要素", 3), ("数据资产", 3), ("数据交易所", 3), ("数据确权", 3),
            ("公共数据", 2), ("数据安全", 2),
        ),
        "stocks": (
            ("sz", "300212", "易华录"), ("sz", "000032", "深桑达A"),
            ("sh", "600602", "云赛智联"), ("sz", "300226", "上海钢联"),
            ("sh", "603000", "人民网"), ("sh", "603881", "数据港"),
        ),
    },
    {
        "name": "新能源车 · 固态电池",
        "desc": "整车 / 电池 / 材料 / 智驾",
        "keywords": (
            ("新能源车", 3), ("电动车", 2), ("锂电池", 2), ("固态电池", 3),
            ("充电桩", 2), ("智能驾驶", 3), ("自动驾驶", 3), ("汽车", 1),
        ),
        "stocks": (
            ("sz", "002594", "比亚迪"), ("sz", "300750", "宁德时代"),
            ("sz", "300014", "亿纬锂能"), ("sz", "002074", "国轩高科"),
            ("sz", "300073", "当升科技"), ("sh", "688005", "容百科技"),
            ("sz", "002812", "恩捷股份"), ("sz", "002709", "天赐材料"),
        ),
    },
    {
        "name": "光伏 · 储能",
        "desc": "硅料 / 组件 / 逆变器 / 储能",
        "keywords": (
            ("光伏", 3), ("风电", 2), ("储能", 3), ("逆变器", 3), ("绿电", 2),
            ("硅料", 2), ("组件", 2), ("海上风电", 3),
        ),
        "stocks": (
            ("sh", "601012", "隆基绿能"), ("sh", "600438", "通威股份"),
            ("sz", "300274", "阳光电源"), ("sz", "002459", "晶澳科技"),
            ("sh", "688599", "天合光能"), ("sh", "605117", "德业股份"),
            ("sz", "300763", "锦浪科技"),
        ),
    },
    {
        "name": "军工 · 低空经济",
        "desc": "主机厂 / 航发 / 无人机 / 空管",
        "keywords": (
            ("军工", 3), ("国防", 3), ("航空", 2), ("航天", 2), ("无人机", 3),
            ("低空经济", 3), ("eVTOL", 3), ("导弹", 2),
        ),
        "stocks": (
            ("sh", "600760", "中航沈飞"), ("sh", "600893", "航发动力"),
            ("sz", "002179", "中航光电"), ("sh", "688297", "中无人机"),
            ("sz", "002085", "万丰奥威"), ("sz", "000099", "中信海直"),
            ("sh", "688631", "莱斯信息"),
        ),
    },
    {
        "name": "医药生物",
        "desc": "创新药 / 器械 / CXO",
        "keywords": (
            ("医药", 2), ("创新药", 3), ("医疗器械", 2), ("CXO", 3), ("生物医药", 2),
            ("医保", 2), ("集采", 3), ("减肥药", 3),
        ),
        "stocks": (
            ("sh", "600276", "恒瑞医药"), ("sh", "603259", "药明康德"),
            ("sz", "300760", "迈瑞医疗"), ("sh", "688235", "百济神州"),
            ("sz", "300759", "康龙化成"), ("sz", "300122", "智飞生物"),
        ),
    },
    {
        "name": "大消费",
        "desc": "白酒 / 家电 / 免税 / 零售",
        "keywords": (
            ("消费", 2), ("白酒", 3), ("食品饮料", 2), ("零售", 2), ("免税", 3),
            ("旅游", 2), ("以旧换新", 3), ("促消费", 3),
        ),
        "stocks": (
            ("sh", "600519", "贵州茅台"), ("sz", "000858", "五粮液"),
            ("sz", "000568", "泸州老窖"), ("sh", "600887", "伊利股份"),
            ("sz", "000333", "美的集团"), ("sz", "000651", "格力电器"),
            ("sh", "601888", "中国中免"),
        ),
    },
    {
        "name": "金融 · 券商",
        "desc": "银行 / 券商 / 保险",
        "keywords": (
            ("银行", 2), ("券商", 3), ("保险", 2), ("降准", 3), ("降息", 3),
            ("资本市场", 3), ("并购重组", 3), ("市值管理", 3), ("IPO", 2),
        ),
        "stocks": (
            ("sh", "600036", "招商银行"), ("sh", "600030", "中信证券"),
            ("sz", "300059", "东方财富"), ("sh", "601318", "中国平安"),
            ("sh", "601398", "工商银行"),
        ),
    },
    {
        "name": "地产 · 基建",
        "desc": "开发 / 施工 / 建材",
        "keywords": (
            ("房地产", 3), ("地产", 2), ("基建", 3), ("城中村", 3), ("专项债", 3),
            ("保障房", 3), ("城市更新", 3),
        ),
        "stocks": (
            ("sh", "600048", "保利发展"), ("sz", "000002", "万科A"),
            ("sh", "601668", "中国建筑"), ("sh", "601800", "中国交建"),
            ("sh", "600585", "海螺水泥"),
        ),
    },
    {
        "name": "农业 · 种业",
        "desc": "种业 / 养殖 / 粮食安全",
        "keywords": (
            ("农业", 2), ("种业", 3), ("粮食", 3), ("转基因", 3), ("生猪", 2),
            ("养殖", 2), ("乡村振兴", 3),
        ),
        "stocks": (
            ("sz", "000998", "隆平高科"), ("sz", "002385", "大北农"),
            ("sz", "002714", "牧原股份"), ("sz", "300498", "温氏股份"),
            ("sz", "002041", "登海种业"),
        ),
    },
    {
        "name": "有色 · 资源",
        "desc": "贵金属 / 工业金属 / 能源",
        "keywords": (
            ("稀土", 3), ("铜", 2), ("铝", 2), ("锂", 2), ("黄金", 3),
            ("煤炭", 2), ("石油", 2), ("涨价", 2),
        ),
        "stocks": (
            ("sh", "601899", "紫金矿业"), ("sh", "600111", "北方稀土"),
            ("sh", "603993", "洛阳钼业"), ("sz", "002460", "赣锋锂业"),
            ("sh", "600547", "山东黄金"), ("sh", "601088", "中国神华"),
        ),
    },
    {
        "name": "传媒 · 游戏",
        "desc": "游戏 / 影视 / IP",
        "keywords": (
            ("游戏", 3), ("传媒", 2), ("影视", 3), ("短剧", 3), ("出版", 2),
            ("IP", 2), ("AI游戏", 3),
        ),
        "stocks": (
            ("sz", "002555", "三七互娱"), ("sz", "002624", "完美世界"),
            ("sz", "300413", "芒果超媒"), ("sz", "002027", "分众传媒"),
            ("sz", "300251", "光线传媒"),
        ),
    },
)

# ===== 板块历史行情参考（规则化复盘提示，不代表真实回测） =====
SECTOR_HISTORY = {
    "半导体 · 芯片": "历史政策/国产替代催化多呈脉冲式行情，设备材料弹性通常大于制造。",
    "算力基础设施": "算力政策与海外资本开支共振时，光模块、服务器往往先于应用端启动。",
    "人工智能 · 大模型": "大模型迭代多为主题催化，持续性取决于应用付费与算力订单验证。",
    "人形机器人": "产业事件驱动明显，零部件弹性高于整机，量产节点是关键验证。",
    "消费电子 · 端侧AI": "新品周期驱动，AI 终端渗透率提升时供应链订单先兑现。",
    "信创 · 软件": "政策与招标节奏驱动，Q4 订单与国产化率是主要观察指标。",
    "通信 · 卫星互联网": "卫星发射与组网节点催化，主题属性较强，需关注订单落地。",
    "数据要素": "政策文件密集期活跃，但商业化收入验证偏慢，波动较大。",
    "新能源车 · 固态电池": "销量与技术节点双驱动，固态电池主题弹性高但产业化仍需时间。",
    "光伏 · 储能": "供需与价格是核心变量，政策托底常带来估值修复而非趋势反转。",
    "军工 · 低空经济": "订单与事件催化明显，低空经济主题弹性大，注意情绪退潮。",
    "医药生物": "政策边际改善时创新药弹性最大，集采与医保谈判是主要压力源。",
    "大消费": "促消费政策见效偏慢，白酒与免税对宏观预期更敏感。",
    "金融 · 券商": "流动性宽松与资本市场改革共振时，券商弹性显著高于银行。",
    "地产 · 基建": "政策放松带来短期估值修复，销售数据决定持续性。",
    "农业 · 种业": "粮食安全与转基因政策催化，主题行情多于业绩行情。",
    "有色 · 资源": "价格与供给约束驱动，黄金、稀土对地缘与政策敏感。",
    "传媒 · 游戏": "版号与 AI 应用催化，行情节奏快、回撤大。",
}

# ===== 权威发布主体 =====
PUBLISHERS = (
    ("中共中央", "中共中央"), ("国务院", "国务院"), ("政治局", "中共中央政治局"),
    ("央行", "中国人民银行"), ("人民银行", "中国人民银行"), ("证监会", "证监会"),
    ("财政部", "财政部"), ("工信部", "工业和信息化部"), ("发改委", "国家发改委"),
    ("商务部", "商务部"), ("科技部", "科技部"), ("能源局", "国家能源局"),
    ("网信办", "国家网信办"), ("金融监管总局", "金融监管总局"),
    ("市场监管总局", "市场监管总局"), ("国资委", "国资委"),
    ("交易所", "交易所"), ("新华社", "新华社"), ("人民日报", "人民日报"),
    ("新闻联播", "央视《新闻联播》"), ("央视", "中央广播电视总台"),
)

NOISE_KEYWORDS = (
    "明星", "娱乐", "八卦", "绯闻", "网红", "段子", "恶搞", "彩票", "博彩",
    "饭圈", "直播带货", "游戏充值", "猎奇", "标题党",
)

TIER_LABELS = {
    1: "国家级政策",
    2: "行业监管",
    3: "官方媒体",
    4: "产业重大",
    5: "常规资讯",
}

# ===== 汇总周期 =====
PERIOD_LABELS = {"day": "当日", "week": "本周"}

# ===== AI 产业链层级 =====
LAYER_ORDER = ("上游", "中游", "下游", "配套生态")
LAYER_META = {
    "上游": {"en": "Infrastructure", "desc": "算力芯片 / 存储 / 服务器 / 数据中心"},
    "中游": {"en": "Model & Platform", "desc": "大模型 / 训练推理 / 数据 / 平台"},
    "下游": {"en": "Application", "desc": "AI 应用 / 端侧 / 机器人"},
    "配套生态": {"en": "Ecosystem", "desc": "安全 / 数据要素 / 监管 / 国产化"},
}

# ===== AI 产业链扩充节点 =====
AI_CHAIN_EXTRA = (
    {
        "layer": "上游", "name": "存储 · HBM", "desc": "企业级存储 / HBM / 模组",
        "keywords": (("HBM", 3), ("企业级存储", 3), ("存储涨价", 3), ("内存", 3), ("闪存", 3), ("模组", 2)),
        "stocks": (
            ("sh", "688525", "佰维存储"), ("sz", "301308", "江波龙"),
            ("sh", "688008", "澜起科技"), ("sh", "603986", "兆易创新"),
        ),
        "logic": "AI 服务器对 HBM 与企业级存储用量倍增，价格周期与国产替代共振。",
        "risk": "存储价格回落、扩产导致供需反转。",
    },
    {
        "layer": "上游", "name": "数据中心 · 算力租赁", "desc": "IDC / 智算中心 / 算力租赁",
        "keywords": (("IDC", 3), ("数据中心", 3), ("算力租赁", 3), ("智算中心", 3), ("上架率", 3)),
        "stocks": (
            ("sz", "300442", "润泽科技"), ("sz", "300383", "光环新网"),
            ("sh", "603881", "数据港"), ("sz", "300846", "首都在线"),
        ),
        "logic": "算力集群建设与租赁需求提升上架率，关注电价、能耗指标与订单。",
        "risk": "上架率不及预期、电价与折旧压力。",
    },
    {
        "layer": "上游", "name": "PCB · 散热材料", "desc": "高阶 PCB / 液冷 / 导热材料",
        "keywords": (("PCB", 3), ("液冷", 3), ("散热", 3), ("导热", 3), ("铜连接", 3), ("高多层", 2)),
        "stocks": (
            ("sz", "002463", "沪电股份"), ("sz", "300476", "胜宏科技"),
            ("sz", "002837", "英维克"), ("sz", "300602", "飞荣达"),
        ),
        "logic": "高功率密度机柜提升高阶 PCB 与液冷渗透率，单机价值量上行。",
        "risk": "扩产过快、价格竞争、客户验证不及预期。",
    },
    {
        "layer": "中游", "name": "AI 训练 · 推理", "desc": "训练集群 / 推理芯片 / 加速卡",
        "keywords": (("训练", 3), ("推理", 3), ("加速卡", 3), ("算力集群", 3), ("智算", 2)),
        "stocks": (
            ("sh", "688041", "海光信息"), ("sh", "688256", "寒武纪"),
            ("sh", "603019", "中科曙光"), ("sh", "000977", "浪潮信息"),
        ),
        "logic": "训练与推理需求决定算力芯片与整机订单，关注大厂资本开支。",
        "risk": "海外制裁、流片与供应链约束。",
    },
    {
        "layer": "中游", "name": "数据标注 · 数据服务", "desc": "训练数据 / 标注 / 数据治理",
        "keywords": (("数据标注", 3), ("训练数据", 3), ("数据服务", 3), ("语料", 3), ("数据治理", 2)),
        "stocks": (
            ("sh", "688787", "海天瑞声"), ("sz", "300229", "拓尔思"),
            ("sz", "300226", "上海钢联"),
        ),
        "logic": "高质量语料与标注是模型训练基础，数据服务商受益于行业模型落地。",
        "risk": "数据合规、需求波动、项目制收入确认。",
    },
    {
        "layer": "中游", "name": "AI 平台 · 算力调度", "desc": "AI 平台 / 调度 / 云原生",
        "keywords": (("AI平台", 3), ("算力调度", 3), ("云原生", 2), ("模型平台", 3), ("MaaS", 3)),
        "stocks": (
            ("sh", "600602", "云赛智联"), ("sz", "300846", "首都在线"),
            ("sz", "300383", "光环新网"), ("sh", "603019", "中科曙光"),
        ),
        "logic": "算力调度与 MaaS 平台提升资源利用率，关注政企项目与云服务收入。",
        "risk": "项目回款、平台同质化竞争。",
    },
    {
        "layer": "中游", "name": "多模态", "desc": "文本 / 图像 / 视频 / 语音",
        "keywords": (("多模态", 3), ("文生视频", 3), ("图像生成", 3), ("语音识别", 3), ("Sora", 3)),
        "stocks": (
            ("sz", "002230", "科大讯飞"), ("sz", "300418", "昆仑万维"),
            ("sz", "300624", "万兴科技"),
        ),
        "logic": "多模态能力提升内容生产效率，关注模型迭代与商业化订阅。",
        "risk": "版权合规、算力成本、应用付费率。",
    },
    {
        "layer": "下游", "name": "AI + 办公", "desc": "办公软件 / 文档 / 协同",
        "keywords": (("AI办公", 3), ("办公", 2), ("文档", 2), ("协同办公", 3), ("WPS", 3)),
        "stocks": (
            ("sh", "688111", "金山办公"), ("sh", "688095", "福昕软件"),
            ("sz", "300634", "彩讯股份"),
        ),
        "logic": "订阅制商业模式清晰，AI 功能渗透率提升带来 ARPU 增长。",
        "risk": "付费转化不及预期、竞争加剧。",
    },
    {
        "layer": "下游", "name": "AI + 教育", "desc": "智慧教育 / 学习机 / 教育信息化",
        "keywords": (("AI教育", 3), ("智慧教育", 3), ("学习机", 3), ("教育信息化", 3)),
        "stocks": (
            ("sz", "002230", "科大讯飞"), ("sz", "300559", "佳发教育"),
            ("sz", "002841", "视源股份"),
        ),
        "logic": "教育硬件与信息化采购受政策与预算影响，AI 功能提升产品溢价。",
        "risk": "教育政策变化、政府采购节奏。",
    },
    {
        "layer": "下游", "name": "AI + 医疗", "desc": "医疗影像 / 临床辅助 / 医疗信息化",
        "keywords": (("AI医疗", 3), ("医疗影像", 3), ("辅助诊断", 3), ("医疗信息化", 3)),
        "stocks": (
            ("sz", "300760", "迈瑞医疗"), ("sh", "603108", "润达医疗"),
            ("sz", "300253", "卫宁健康"),
        ),
        "logic": "医疗 AI 落地依赖院内数据与审批，关注产品注册与医院采购。",
        "risk": "审批周期、数据合规、商业化缓慢。",
    },
    {
        "layer": "下游", "name": "AI + 工业", "desc": "工业软件 / 智能制造 / 工业大模型",
        "keywords": (("工业软件", 3), ("智能制造", 3), ("工业大模型", 3), ("工业互联网", 3)),
        "stocks": (
            ("sh", "688777", "中控技术"), ("sh", "600845", "宝信软件"),
            ("sh", "603859", "能科科技"),
        ),
        "logic": "制造业数字化与降本需求驱动工业 AI，关注订单与项目交付。",
        "risk": "制造业资本开支下行、项目制回款。",
    },
    {
        "layer": "下游", "name": "AI + 自动驾驶", "desc": "智能驾驶 / 域控 / 座舱",
        "keywords": (("智能驾驶", 3), ("自动驾驶", 3), ("域控制器", 3), ("智能座舱", 3), ("Robotaxi", 3)),
        "stocks": (
            ("sz", "002594", "比亚迪"), ("sz", "002920", "德赛西威"),
            ("sz", "300496", "中科创达"),
        ),
        "logic": "智驾渗透率与法规推进决定增量，关注定点与量产车型。",
        "risk": "法规推进慢、价格战、安全事故。",
    },
    {
        "layer": "下游", "name": "AI + 传媒", "desc": "内容生成 / 影视 / 游戏",
        "keywords": (("AI传媒", 3), ("AIGC", 3), ("短剧", 3), ("影视", 2), ("AI游戏", 3)),
        "stocks": (
            ("sz", "300413", "芒果超媒"), ("sz", "300251", "光线传媒"),
            ("sz", "002555", "三七互娱"),
        ),
        "logic": "AIGC 降本增效，内容供给增加，关注爆款与平台分成。",
        "risk": "内容监管、版权争议、爆款不确定性。",
    },
    {
        "layer": "下游", "name": "AI 机器人", "desc": "人形机器人 / 具身智能 / 核心零部件",
        "keywords": (("人形机器人", 3), ("具身智能", 3), ("机器人", 2), ("灵巧手", 3), ("减速器", 3)),
        "stocks": (
            ("sz", "300124", "汇川技术"), ("sh", "688017", "绿的谐波"),
            ("sz", "002050", "三花智控"), ("sh", "601689", "拓普集团"),
        ),
        "logic": "具身智能打开机器人成长空间，关注量产节点与供应链定点。",
        "risk": "量产延期、成本下降不及预期。",
    },
    {
        "layer": "配套生态", "name": "AI 安全", "desc": "数据安全 / 模型安全 / 网络安全",
        "keywords": (("AI安全", 3), ("模型安全", 3), ("数据安全", 3), ("网络安全", 2), ("安全大模型", 3)),
        "stocks": (
            ("sz", "002439", "启明星辰"), ("sz", "300454", "深信服"),
            ("sh", "688023", "安恒信息"),
        ),
        "logic": "AI 应用扩张带来安全需求，关注等保、数据合规与安全运营订单。",
        "risk": "预算收紧、竞争加剧。",
    },
    {
        "layer": "配套生态", "name": "数据要素", "desc": "数据确权 / 交易 / 资产化",
        "keywords": (("数据要素", 3), ("数据资产", 3), ("数据交易所", 3), ("数据确权", 3)),
        "stocks": (
            ("sz", "300212", "易华录"), ("sz", "000032", "深桑达A"),
            ("sh", "603000", "人民网"),
        ),
        "logic": "数据资产入表与交易制度推进，关注公共数据运营与交易所落地。",
        "risk": "制度落地慢、商业模式不清晰。",
    },
    {
        "layer": "配套生态", "name": "AI 监管", "desc": "算法备案 / 内容审核 / 合规",
        "keywords": (("AI监管", 3), ("算法备案", 3), ("内容审核", 3), ("人工智能监管", 3), ("合规", 2)),
        "stocks": (
            ("sh", "603000", "人民网"), ("sh", "603888", "新华网"),
            ("sh", "601360", "三六零"),
        ),
        "logic": "监管框架完善提升合规服务需求，关注备案、审核与舆情服务。",
        "risk": "政策节奏、项目制收入。",
    },
    {
        "layer": "配套生态", "name": "国产化替代", "desc": "芯片 / 软件 / 操作系统",
        "keywords": (("国产替代", 3), ("自主可控", 3), ("信创", 3), ("国产化", 3), ("鸿蒙", 3)),
        "stocks": (
            ("sh", "600536", "中国软件"), ("sh", "688981", "中芯国际"),
            ("sh", "688041", "海光信息"),
        ),
        "logic": "外部约束强化国产化逻辑，关注招标、适配与生态建设进度。",
        "risk": "技术差距、生态适配周期。",
    },
    {
        "layer": "配套生态", "name": "算力新基建", "desc": "智算中心 / 东数西算 / 电力配套",
        "keywords": (("东数西算", 3), ("算力基础设施", 3), ("智算中心", 3), ("新基建", 3), ("电力配套", 3)),
        "stocks": (
            ("sz", "300442", "润泽科技"), ("sz", "300383", "光环新网"),
            ("sh", "603019", "中科曙光"),
        ),
        "logic": "国家级算力基础设施投资带动 IDC、电力与网络设备需求。",
        "risk": "投资节奏、能耗指标、利用率不足。",
    },
)

AI_RISKS = (
    "海外技术制裁与出口管制可能压制算力芯片供应链。",
    "大模型商业化落地不及预期，应用端付费率偏低。",
    "算力与存储环节扩产过快，存在阶段性产能过剩风险。",
    "AI 监管趋严可能提高合规成本、影响产品上线节奏。",
)

# ===== AI 产业链基础节点 =====
AI_CHAIN = (
    {
        "layer": "上游", "name": "算力芯片", "desc": "GPU / ASIC / HBM / 存储",
        "keywords": (("GPU", 3), ("HBM", 3), ("算力芯片", 3), ("存储", 3), ("ASIC", 3), ("芯片", 2)),
        "stocks": (
            ("sh", "688981", "中芯国际"), ("sh", "688041", "海光信息"),
            ("sh", "688256", "寒武纪"), ("sh", "688008", "澜起科技"),
            ("sh", "688525", "佰维存储"), ("sz", "301308", "江波龙"),
        ),
        "logic": "算力需求扩张直接拉动 GPU/ASIC 与 HBM、企业级存储，关注先进制程与国产替代进度。",
    },
    {
        "layer": "上游", "name": "半导体设备材料", "desc": "光刻 / 刻蚀 / 薄膜 / 材料",
        "keywords": (("光刻", 3), ("刻蚀", 3), ("薄膜", 2), ("半导体设备", 3), ("晶圆", 3), ("材料", 1)),
        "stocks": (
            ("sz", "002371", "北方华创"), ("sh", "688012", "中微公司"),
            ("sh", "688981", "中芯国际"), ("sh", "603501", "韦尔股份"),
        ),
        "logic": "晶圆厂扩产与国产化率提升是设备材料的核心驱动，订单与验证节点是关键催化。",
    },
    {
        "layer": "中游", "name": "AI 服务器", "desc": "整机 / 代工 / 电源",
        "keywords": (("服务器", 3), ("整机", 2), ("代工", 2), ("电源", 2), ("浪潮", 3), ("工业富联", 3)),
        "stocks": (
            ("sz", "000977", "浪潮信息"), ("sh", "603019", "中科曙光"),
            ("sh", "601138", "工业富联"),
        ),
        "logic": "云厂商资本开支与国产算力集群建设决定服务器出货，关注订单与交付节奏。",
    },
    {
        "layer": "中游", "name": "光模块 · CPO", "desc": "800G / 1.6T / 硅光",
        "keywords": (("光模块", 3), ("CPO", 3), ("硅光", 3), ("光通信", 3), ("800G", 3), ("1.6T", 3)),
        "stocks": (
            ("sz", "300308", "中际旭创"), ("sz", "300502", "新易盛"),
            ("sz", "300394", "天孚通信"),
        ),
        "logic": "海外 AI 集群互联升级驱动高速光模块放量，是 AI 硬件链中业绩兑现度较高的环节。",
    },
    {
        "layer": "中游", "name": "PCB · 液冷 · IDC", "desc": "高阶 PCB / 散热 / 数据中心",
        "keywords": (("PCB", 3), ("液冷", 3), ("数据中心", 3), ("IDC", 3), ("散热", 3), ("铜连接", 3)),
        "stocks": (
            ("sz", "002463", "沪电股份"), ("sz", "300476", "胜宏科技"),
            ("sz", "002837", "英维克"), ("sz", "300442", "润泽科技"),
        ),
        "logic": "高功率密度机柜带动高阶 PCB 与液冷渗透率提升，IDC 受益于算力租赁与上架率改善。",
    },
    {
        "layer": "下游", "name": "大模型 · 云", "desc": "模型 / 云服务 / 推理",
        "keywords": (("大模型", 3), ("多模态", 3), ("推理", 3), ("云服务", 2), ("OpenAI", 2), ("DeepSeek", 3)),
        "stocks": (
            ("sz", "002230", "科大讯飞"), ("sz", "300418", "昆仑万维"),
            ("sh", "688111", "金山办公"),
        ),
        "logic": "模型能力迭代与推理成本下降推动商业化，关注调用量、订阅与行业解决方案落地。",
    },
    {
        "layer": "下游", "name": "AI 应用 · Agent", "desc": "办公 / 金融 / 传媒 / 教育",
        "keywords": (("AI应用", 3), ("智能体", 3), ("Agent", 3), ("AIGC", 3), ("办公", 2), ("教育", 2)),
        "stocks": (
            ("sh", "688111", "金山办公"), ("sz", "300229", "拓尔思"),
            ("sh", "601360", "三六零"), ("sz", "300634", "彩讯股份"),
        ),
        "logic": "应用端从主题走向订阅/项目制收入验证，关注付费转化与标杆客户复制。",
    },
    {
        "layer": "下游", "name": "端侧AI · 机器人", "desc": "AI 手机 / 眼镜 / 人形机器人",
        "keywords": (("端侧", 3), ("AI手机", 3), ("AI眼镜", 3), ("人形机器人", 3), ("具身智能", 3)),
        "stocks": (
            ("sz", "002475", "立讯精密"), ("sz", "002241", "歌尔股份"),
            ("sz", "300124", "汇川技术"), ("sh", "688017", "绿的谐波"),
        ),
        "logic": "端侧算力与具身智能打开新硬件周期，关注新品发布、出货指引与供应链定点。",
    },
)

AI_CHAIN = AI_CHAIN + AI_CHAIN_EXTRA

_lock = threading.Lock()
_cache = {"ts": 0.0, "raw": None, "status": None, "fallback": False, "built": {}}

_TAG_RE = re.compile(r"<[^>]+>")


def _is_a_share(market, code):
    """仅保留沪深北 A 股代码，剔除基金/债券等"""
    if market == "sh":
        return code[:2] in ("60", "68")
    if market == "sz":
        return code[:2] in ("00", "30")
    if market == "bj":
        return code[:1] in ("4", "8")
    return False


def _clean(text):
    text = _TAG_RE.sub("", text or "")
    return re.sub(r"\s+", " ", text).strip()


def _today():
    return time.strftime("%Y-%m-%d", time.localtime())


def _recent(date_str, days=7):
    try:
        t = time.strptime((date_str or "")[:10], "%Y-%m-%d")
        return (time.time() - time.mktime(t)) <= days * 86400
    except Exception:  # noqa
        return True


def _sentiment(text):
    score = 0
    for kw in POSITIVE:
        if kw in text:
            score += 1
    for kw in NEGATIVE:
        if kw in text:
            score -= 1
    score = max(-5, min(5, score))
    tone = "bull" if score > 0 else "bear" if score < 0 else "neutral"
    return tone, score


def _is_policy(text):
    return any(kw in text for kw in POLICY_KEYWORDS)


def _match_sectors(text):
    lower = text.lower()
    hits = []
    for sec in SECTORS:
        heat = 0
        words = []
        for kw, weight in sec["keywords"]:
            if kw.lower() in lower:
                heat += weight
                words.append(kw)
        if heat:
            hits.append({"name": sec["name"], "heat": heat, "keywords": words[:5]})
    hits.sort(key=lambda x: x["heat"], reverse=True)
    return hits


def _direct_stocks(text):
    lower = text.lower()
    found = []
    for sec in SECTORS:
        for market, code, name in sec["stocks"]:
            if name in text or code in lower:
                found.append({"market": market, "code": code, "name": name})
    uniq = {}
    for s in found:
        uniq[f"{s['market']}{s['code']}"] = s
    return list(uniq.values())


_SECTOR_MAP = {s["name"]: s for s in SECTORS}


def _publisher(text):
    for kw, name in PUBLISHERS:
        if kw in text:
            return name
    return "财经媒体"


def _is_noise(text):
    return any(k in text for k in NOISE_KEYWORDS) or any(
        k in text for k in ("传闻", "网传", "据说", "小道消息")
    )


def _info_type(text, policy):
    if any(k in text for k in ("CPI", "PPI", "PMI", "社融", "M2", "GDP", "LPR", "MLF",
                               "进出口", "工业增加值", "经济数据", "非农")):
        return "经济数据"
    if any(k in text for k in ("证监会", "交易所", "立案", "处罚", "问询", "监管函",
                               "退市", "警示函", "监管谈话")):
        return "监管公告"
    if any(k in text for k in ("国务院", "政治局", "央行", "人民银行", "财政部",
                               "发改委", "中央经济工作会议", "两会", "降准", "降息")):
        return "宏观政策"
    if policy:
        return "行业政策"
    return "产业新闻"


def _landing(text):
    if any(k in text for k in ("研究", "酝酿", "吹风", "座谈", "调研", "征求意见", "拟")):
        return "draft", "政策吹风"
    if any(k in text for k in ("即日起", "印发", "正式发布", "实施", "落地", "开工",
                               "投产", "量产", "获批")):
        return "now", "即时落地"
    if any(k in text for k in ("2030", "2035", "中长期", "五年", "规划期", "远期")):
        return "long", "中长期落地"
    if any(k in text for k in ("年内", "季度", "上半年", "下半年", "1-3个月",
                               "三个月", "试点", "短期")):
        return "short", "短期落地"
    return "short", "短期落地"


def _direction(text, tone):
    if any(k in text for k in ("收紧", "限制", "禁止", "处罚", "整治", "叫停", "下调")):
        return "收紧"
    if any(k in text for k in ("规范", "监管", "合规", "备案")):
        return "规范"
    if any(k in text for k in ("支持", "鼓励", "扶持", "补贴", "减税", "降准", "降息",
                               "促进", "推动", "加快", "推进", "试点")):
        return "扶持"
    if tone == "bull":
        return "偏利好"
    if tone == "bear":
        return "偏利空"
    return "中性"


def _impact_level(raw):
    if raw >= 8:
        return "极强利好"
    if raw >= 4:
        return "强利好"
    if raw >= 2:
        return "中性偏好"
    if raw > -2:
        return "中性"
    if raw > -4:
        return "中性偏空"
    if raw > -8:
        return "强利空"
    return "极强利空"


def _impact_tone(level):
    if "利好" in level:
        return "bull"
    if "利空" in level:
        return "bear"
    return "neutral"


def _tier(item, publisher, info_type):
    if publisher in ("中共中央", "中共中央政治局", "国务院"):
        return 1
    if publisher in ("中国人民银行", "证监会", "财政部", "工业和信息化部", "国家发改委",
                     "商务部", "科技部", "国家能源局", "国家网信办", "金融监管总局",
                     "市场监管总局", "国资委") or info_type == "监管公告":
        return 2
    if item.get("source") in ("新闻联播", "央视新闻") or publisher in (
            "新华社", "人民日报", "中央广播电视总台", "央视《新闻联播》"):
        return 3
    if item.get("policy") or item.get("sectors"):
        return 4
    return 5


def _driver(landing_code, info_type, tier):
    if info_type == "经济数据" or tier <= 2 or landing_code == "long":
        return "基本面驱动"
    if landing_code in ("draft", "now") and tier >= 3:
        return "情绪驱动"
    return "事件驱动"


def _cycle(driver):
    return {
        "情绪驱动": "短期（1-5个交易日）",
        "事件驱动": "中期（1-3个月）",
        "基本面驱动": "长期（半年以上）",
    }.get(driver, "短期（1-5个交易日）")


def _core_logic(publisher, info_type, direction, sector, stocks, tone):
    verb = "受益" if tone == "bull" else "承压" if tone == "bear" else "受影响"
    stock_text = "、".join(stocks[:3]) if stocks else "板块龙头"
    return (f"{publisher}发布{info_type}，{direction}导向明确，"
            f"{sector or '相关板块'}为核心{verb}方向，重点跟踪{stock_text}。")


def _enrich(item):
    text = f"{item.get('title', '')} {item.get('summary', '')}"
    tone, score = _sentiment(text)
    item["sentiment"] = tone
    item["sentiment_score"] = score
    item["policy"] = bool(item.get("policy")) or _is_policy(text)
    item["noise"] = _is_noise(text)

    publisher = _publisher(text)
    info_type = _info_type(text, item["policy"])
    landing_code, landing_label = _landing(text)
    direction = _direction(text, tone)
    tier = _tier(item, publisher, info_type)
    driver = _driver(landing_code, info_type, tier)

    item["publisher"] = publisher
    item["info_type"] = info_type
    item["landing_code"] = landing_code
    item["landing"] = landing_label
    item["direction"] = direction
    item["tier"] = tier
    item["tier_label"] = TIER_LABELS.get(tier, "常规资讯")
    item["driver"] = driver
    item["cycle"] = _cycle(driver)

    item["sectors"] = _match_sectors(text)
    item["stocks"] = _direct_stocks(text)

    top_sectors = item["sectors"][:3]
    item["top_sectors"] = [
        {**s, "priority": "核心" if i == 0 else "次要"} for i, s in enumerate(top_sectors)
    ]

    merged = {}
    for st in item["stocks"]:
        merged[f"{st['market']}{st['code']}"] = {**st, "direct": True}
    for hit in top_sectors:
        sec = _SECTOR_MAP.get(hit["name"])
        if not sec:
            continue
        for market, code, name in sec["stocks"]:
            key = f"{market}{code}"
            if key not in merged:
                merged[key] = {"market": market, "code": code, "name": name, "direct": False}
    ordered = [x for x in merged.values() if x["direct"]] + \
              [x for x in merged.values() if not x["direct"]]
    item["top_stocks"] = ordered[:5]

    top_name = top_sectors[0]["name"] if top_sectors else ""
    item["history_ref"] = SECTOR_HISTORY.get(
        top_name, "历史规律参考：同类资讯多带来 1-3 个交易日的情绪脉冲，持续性取决于后续政策与订单验证。"
    )

    heat = top_sectors[0]["heat"] if top_sectors else 0
    raw = heat * 0.8 + score * 1.6 + (3 if tier == 1 else 1.5 if tier == 2 else 0)
    item["impact_raw"] = round(raw, 1)
    item["impact_level"] = _impact_level(raw)
    item["impact_tone"] = _impact_tone(item["impact_level"])
    item["core_logic"] = _core_logic(publisher, info_type, direction,
                                     top_name, [x["name"] for x in ordered], tone)
    item["weight"] = max(1, min(100, 60 - tier * 10 + heat * 2 + abs(score) * 3))
    return item


# ===== 外部数据抓取 =====
def _fetch_eastmoney(size=60):
    try:
        resp = requests.get(
            EM_NEWS_URL,
            params={
                "client": "web", "biz": "web_news_col", "column": "344",
                "order": "1", "needInteractData": "0", "page_index": "1",
                "page_size": str(size), "types": "1,20",
                "req_trace": str(int(time.time() * 1000)),
            },
            headers=HEADERS, timeout=10,
        )
        data = resp.json().get("data") or {}
        rows = data.get("list") or []
    except Exception:  # noqa
        return []
    items = []
    for r in rows:
        title = _clean(r.get("title"))
        if not title:
            continue
        show = (r.get("showTime") or "")[:16]
        if not _recent(show):
            continue
        items.append({
            "time": show,
            "date": show[:10],
            "title": title,
            "summary": _clean(r.get("summary"))[:220],
            "url": r.get("uniqueUrl") or r.get("url") or "",
            "media": r.get("mediaName") or "东方财富",
            "source": "财经要闻",
        })
    return items


def _fetch_sina(size=50):
    try:
        resp = requests.get(
            SINA_LIVE_URL,
            params={"page": "1", "page_size": str(size), "zhibo_id": "152",
                    "tag_id": "0", "dire": "f", "dpc": "1"},
            headers={**HEADERS, "Referer": "https://finance.sina.com.cn/7x24/"},
            timeout=10,
        )
        rows = (((resp.json().get("result") or {}).get("data") or {})
                .get("feed") or {}).get("list") or []
    except Exception:  # noqa
        return []
    items = []
    for r in rows:
        raw = _clean(r.get("rich_text"))
        if not raw:
            continue
        m = re.match(r"【(.*?)】(.*)", raw, re.S)
        title = (m.group(1) if m else raw[:48]).strip()
        summary = (m.group(2) if m else raw).strip()[:220]
        created = (r.get("create_time") or "")[:16]
        if not _recent(created):
            continue
        item = {
            "time": created,
            "date": created[:10],
            "title": title,
            "summary": summary,
            "url": r.get("docurl") or "",
            "media": "新浪财经",
            "source": "财经快讯",
        }
        try:
            ext = json.loads(r.get("ext") or "{}")
            cn = []
            for s in (ext.get("stocks") or []):
                sym = (s.get("symbol") or "").lower()
                if sym[:2] in ("sh", "sz", "bj") and sym[2:].isdigit() \
                        and _is_a_share(sym[:2], sym[2:]):
                    cn.append({"market": sym[:2], "code": sym[2:],
                               "name": s.get("key") or ""})
            item["_mentioned"] = cn
        except Exception:  # noqa
            pass
        items.append(item)
    return items


def _fetch_xwlb(size=20):
    payload = {
        "uid": "", "keyword": "新闻联播", "type": ["cmsArticleWebOld"],
        "client": "web", "clientType": "web", "clientVersion": "curr",
        "param": {"cmsArticleWebOld": {
            "searchScope": "default", "sort": "time", "pageIndex": 1,
            "pageSize": size, "preTag": "", "postTag": "",
        }},
    }
    try:
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        url = f"{EM_SEARCH_URL}?cb=cb1&param={urllib.parse.quote(raw, safe='')}"
        req = urllib.request.Request(
            url, headers={"User-Agent": HEADERS["User-Agent"],
                          "Referer": "https://so.eastmoney.com/"}
        )
        text = urllib.request.urlopen(req, timeout=12).read().decode("utf-8", errors="ignore")
        m = re.search(r"^\s*\w+\((.*)\)\s*$", text, re.S)
        data = json.loads(m.group(1)) if m else json.loads(text)
        rows = ((data.get("result") or {}).get("cmsArticleWebOld") or [])
    except Exception:  # noqa
        return []
    items = []
    for r in rows:
        title = _clean(r.get("title"))
        if not title or not _recent((r.get("date") or "")[:10], days=5):
            continue
        # 搜索接口会混入相关个股/行业文章，仅保留真正的新闻联播内容
        if "新闻联播" not in title and "央视" not in title:
            continue
        show = (r.get("date") or "")[:16]
        if len(show) == 10:
            show += " 19:00"
        items.append({
            "time": show,
            "date": show[:10],
            "title": title,
            "summary": _clean(r.get("content"))[:240],
            "url": r.get("url") or "",
            "media": r.get("mediaName") or "央视新闻",
            "source": "新闻联播",
            "policy": True,
        })
    return items


FINANCE_HINTS = (
    "经济", "财经", "金融", "政策", "监管", "产业", "科技", "人工智能", "算力", "芯片",
    "央行", "财政部", "证监会", "发改委", "工信部", "国务院", "货币", "利率", "汇率",
    "消费", "投资", "外贸", "制造", "能源", "农业", "楼市", "房地产", "股市", "资本市场",
)


def _fetch_cctv(size=40):
    """央视新闻（官方媒体），仅保留财经/政策相关条目"""
    try:
        resp = requests.get(
            CCTV_URL,
            headers={**HEADERS, "Referer": "https://news.cctv.com/"},
            timeout=10,
        )
        resp.encoding = "utf-8"
        text = resp.text
        m = re.search(r"^\s*\w+\((.*)\)\s*;?\s*$", text, re.S)
        data = json.loads(m.group(1)) if m else json.loads(text)
        rows = ((data.get("data") or {}).get("list") or [])[:size]
    except Exception:  # noqa
        return []
    items = []
    for r in rows:
        title = _clean(r.get("title"))
        if not title:
            continue
        brief = _clean(r.get("brief"))
        text_all = f"{title} {brief}"
        if not any(k in text_all for k in FINANCE_HINTS):
            continue
        show = (r.get("showtime") or r.get("focus_date") or "")[:16]
        if not _recent(show, days=7):
            continue
        items.append({
            "time": show,
            "date": show[:10],
            "title": title,
            "summary": brief[:220],
            "url": r.get("url") or "",
            "media": "央视新闻",
            "source": "央视新闻",
        })
    return items


def _fallback_items():
    """外源全部不可用时的内置参考主题（不虚构具体官方表述）"""
    today = _today()
    samples = (
        ("政策解读", "政策方向参考：人工智能+ 行动与算力基础设施建设", "关注算力、数据要素、AI 应用等政策受益方向，重点跟踪部委会议与规划文件。"),
        ("政策解读", "政策方向参考：未来产业与高端制造支持方向", "人形机器人、低空经济、商业航天等未来产业方向具备政策催化预期。"),
        ("新闻联播", "新闻联播要闻参考：现代化产业体系与新质生产力", "产业升级与科技创新仍是中长期主线，关注政策落地节奏。"),
        ("财经快讯", "产业跟踪：存储芯片价格与 AI 算力需求变化", "企业级存储、HBM 与高速光模块需求是 AI 硬件链的重要观察指标。"),
        ("财经快讯", "产业跟踪：新能源汽车消费与充电基础设施", "以旧换新、充电桩建设等政策对整车与零部件形成需求支撑。"),
        ("财经要闻", "产业跟踪：国产大模型迭代与 AI 应用商业化", "关注模型调用量、订阅收入与行业解决方案的落地验证。"),
        ("财经快讯", "产业跟踪：光伏产业链价格与供需格局", "供给侧调整与需求回暖预期是板块修复的关键变量。"),
        ("政策解读", "政策方向参考：中长期资金入市与资本市场改革", "并购重组、市值管理与分红回购是资本市场制度优化的观察点。"),
    )
    items = []
    for i, (source, title, summary) in enumerate(samples):
        items.append({
            "time": f"{today} 09:{30 + i:02d}",
            "date": today,
            "title": title,
            "summary": summary,
            "url": "",
            "media": "内置参考",
            "source": source,
            "policy": source in ("政策解读", "新闻联播"),
        })
    return items


# ===== 聚合分析 =====
def _top_driver(counter):
    if not counter:
        return "事件驱动"
    return max(counter.items(), key=lambda x: x[1])[0]


def _aggregate_sectors(items):
    stats = {}
    for sec in SECTORS:
        stats[sec["name"]] = {
            "name": sec["name"], "desc": sec["desc"],
            "heat": 0, "bull": 0, "bear": 0, "neutral": 0,
            "count": 0, "news": [], "keywords": [],
            "policy": 0, "industry": 0,
            "impact_sum": 0.0, "impact_weight": 0,
            "drivers": {},
            "stocks": [{"market": m, "code": c, "name": n} for m, c, n in sec["stocks"]],
        }
    for it in items:
        for hit in it.get("sectors") or []:
            s = stats.get(hit["name"])
            if not s:
                continue
            s["heat"] += hit["heat"]
            s["count"] += 1
            s["impact_sum"] += it.get("impact_raw", 0) * hit["heat"]
            s["impact_weight"] += hit["heat"]
            if it.get("policy"):
                s["policy"] += 1
            if it.get("info_type") in ("产业新闻", "经济数据"):
                s["industry"] += 1
            s["drivers"][it.get("driver", "事件驱动")] = \
                s["drivers"].get(it.get("driver", "事件驱动"), 0) + 1
            if it["sentiment"] == "bull":
                s["bull"] += hit["heat"]
            elif it["sentiment"] == "bear":
                s["bear"] += hit["heat"]
            else:
                s["neutral"] += hit["heat"]
            s["news"].append(it)
            for kw in hit["keywords"]:
                if kw not in s["keywords"]:
                    s["keywords"].append(kw)
    rows = []
    for s in stats.values():
        if not s["count"]:
            continue
        net = s["bull"] - s["bear"]
        s["direction"] = "bull" if net > 0 else "bear" if net < 0 else "neutral"
        raw = s["impact_sum"] / max(1, s["impact_weight"])
        s["impact_raw"] = round(raw, 1)
        s["impact_level"] = _impact_level(raw)
        s["impact_tone"] = _impact_tone(s["impact_level"])
        if abs(raw) >= 2:
            s["direction"] = s["impact_tone"]
        s["score"] = round(s["heat"] + abs(net), 1)
        s["cycle"] = _cycle(_top_driver(s["drivers"]))
        s["history_ref"] = SECTOR_HISTORY.get(
            s["name"], "同类资讯多带来 1-3 个交易日的情绪脉冲，持续性取决于后续政策与订单验证。")
        s["news"] = sorted(s["news"], key=lambda x: (x.get("weight", 0), x["time"]),
                           reverse=True)[:3]
        s["news"] = [{"title": n["title"], "url": n["url"], "time": n["time"],
                      "sentiment": n["sentiment"], "impact_level": n.get("impact_level"),
                      "tier_label": n.get("tier_label")} for n in s["news"]]
        s["keywords"] = s["keywords"][:6]
        s["stocks"] = s["stocks"][:6]
        s.pop("impact_sum", None)
        s.pop("impact_weight", None)
        s.pop("drivers", None)
        rows.append(s)
    rows.sort(key=lambda x: x["score"], reverse=True)
    for i, s in enumerate(rows):
        s["priority"] = "核心" if i < 3 else "次要"
    return rows


def _aggregate_stocks(items, sectors):
    sector_of = {}
    sector_row = {}
    for sec in sectors:
        sector_row[sec["name"]] = sec
        for st in sec["stocks"]:
            sector_of[f"{st['market']}{st['code']}"] = sec

    stock_map = {}

    def ensure(st, sector_name):
        key = f"{st['market']}{st['code']}"
        if key not in stock_map:
            stock_map[key] = {
                "market": st["market"], "code": st["code"], "name": st["name"],
                "sector": sector_name, "score": 0, "direct": 0,
                "bull": 0, "bear": 0, "news": [],
                "impact_sum": 0.0, "impact_weight": 0.0,
                "drivers": {},
            }
        return stock_map[key]

    for sec in sectors:
        for st in sec["stocks"]:
            entry = ensure(st, sec["name"])
            entry["score"] += sec["score"] * 0.25
            entry["bull"] += sec["bull"] * 0.3
            entry["bear"] += sec["bear"] * 0.3
            weight = max(1, sec["count"])
            entry["impact_sum"] += sec["impact_raw"] * weight
            entry["impact_weight"] += weight
            entry["drivers"][sec["cycle"]] = entry["drivers"].get(sec["cycle"], 0) + 1
            entry["news"].append({"title": sec["news"][0]["title"],
                                  "url": sec["news"][0]["url"],
                                  "time": sec["news"][0]["time"],
                                  "sentiment": sec["news"][0]["sentiment"]})

    for it in items:
        mentioned = {}
        for st in (it.get("stocks") or []) + (it.get("_mentioned") or []):
            if not st.get("code"):
                continue
            mentioned[f"{st['market']}{st['code']}"] = st
        for st in mentioned.values():
            sec = sector_of.get(f"{st['market']}{st['code']}")
            entry = ensure(st, sec["name"] if sec else "资讯提及")
            entry["direct"] += 1
            entry["score"] += 8 + it.get("weight", 50) * 0.15
            entry["impact_sum"] += it.get("impact_raw", 0)
            entry["impact_weight"] += 1
            entry["drivers"][it.get("cycle", "短期（1-5个交易日）")] = \
                entry["drivers"].get(it.get("cycle", "短期（1-5个交易日）"), 0) + 1
            if it["sentiment"] == "bull":
                entry["bull"] += 4
            elif it["sentiment"] == "bear":
                entry["bear"] += 4
            entry["news"].append({"title": it["title"], "url": it["url"],
                                  "time": it["time"], "sentiment": it["sentiment"]})

    rows = []
    for s in stock_map.values():
        if s["score"] <= 0:
            continue
        net = s["bull"] - s["bear"]
        s["direction"] = "bull" if net > 0 else "bear" if net < 0 else "neutral"
        s["score"] = round(s["score"], 1)
        raw = s["impact_sum"] / max(1e-6, s["impact_weight"])
        s["impact_raw"] = round(raw, 1)
        s["impact_level"] = _impact_level(raw)
        s["impact_tone"] = _impact_tone(s["impact_level"])
        if abs(raw) >= 2:
            s["direction"] = s["impact_tone"]
        s["cycle"] = max(s["drivers"].items(), key=lambda x: x[1])[0] if s["drivers"] \
            else "短期（1-5个交易日）"
        s["priority"] = "核心" if s["direct"] else "次要"
        sec = sector_row.get(s["sector"])
        s["heat"] = sec["heat"] if sec else 0
        s["history_ref"] = SECTOR_HISTORY.get(
            s["sector"], "同类资讯下个股多呈 1-3 个交易日情绪脉冲，需结合成交量与业绩验证。")
        s["reason"] = (
            f"{s['sector']}板块热度 {s['heat']}，"
            + ("资讯直接提及" if s["direct"] else "板块联动受益")
            + f"；{s['impact_level']}，{s['cycle']}。"
        )
        uniq = {}
        for n in s["news"]:
            uniq[n["title"]] = n
        s["news"] = sorted(uniq.values(), key=lambda x: x["time"], reverse=True)[:3]
        s.pop("impact_sum", None)
        s.pop("impact_weight", None)
        s.pop("drivers", None)
        rows.append(s)
    rows.sort(key=lambda x: (x["score"], x["direct"]), reverse=True)
    return rows


def _split_bias(rows, limit=10):
    """按多空方向拆分 TOP 榜单"""
    gainers = sorted([r for r in rows if r["direction"] == "bull"],
                     key=lambda x: (x["score"], x["direct"]), reverse=True)[:limit]
    losers = sorted([r for r in rows if r["direction"] == "bear"],
                    key=lambda x: (x["score"], x["direct"]), reverse=True)[:limit]
    return gainers, losers


def _analyze_chain(items):
    nodes = []
    for node in AI_CHAIN:
        heat = bull = bear = 0
        related = []
        policy_cnt = industry_cnt = 0
        for it in items:
            text = f"{it['title']} {it.get('summary', '')}"
            lower = text.lower()
            hit = 0
            for kw, weight in node["keywords"]:
                if kw.lower() in lower:
                    hit += weight
            if not hit:
                continue
            heat += hit
            if it["sentiment"] == "bull":
                bull += hit
            elif it["sentiment"] == "bear":
                bear += hit
            if it.get("policy"):
                policy_cnt += 1
            if it.get("info_type") in ("产业新闻", "经济数据"):
                industry_cnt += 1
            related.append(it)
        net = bull - bear
        sensitivity = "高" if heat >= 12 else "中" if heat >= 5 else "低"
        nodes.append({
            "layer": node["layer"], "name": node["name"], "desc": node["desc"],
            "logic": node["logic"], "risk": node.get("risk", ""),
            "heat": heat, "bull": bull, "bear": bear,
            "sensitivity": sensitivity,
            "policy": policy_cnt, "industry": industry_cnt,
            "direction": "bull" if net > 0 else "bear" if net < 0 else "neutral",
            "stocks": [{"market": m, "code": c, "name": n}
                       for m, c, n in node["stocks"]],
            "news": [{"title": n["title"], "url": n["url"], "time": n["time"],
                      "impact_level": n.get("impact_level")}
                     for n in sorted(related, key=lambda x: (x.get("weight", 0), x["time"]),
                                     reverse=True)[:2]],
        })

    ranked = sorted([n for n in nodes if n["heat"]],
                    key=lambda x: (x["heat"], x["bull"] - x["bear"]), reverse=True)
    for i, n in enumerate(ranked):
        n["rank"] = i + 1
    for n in nodes:
        n.setdefault("rank", None)

    layers = []
    for layer in LAYER_ORDER:
        members = [n for n in nodes if n["layer"] == layer]
        meta = LAYER_META.get(layer, {})
        layers.append({
            "name": layer, "en": meta.get("en", ""), "desc": meta.get("desc", ""),
            "heat": sum(n["heat"] for n in members),
            "nodes": members,
        })
    layers.sort(key=lambda x: x["heat"], reverse=True)

    if ranked:
        lead = ranked[0]
        tail = ranked[-1]
        summary = (
            f"产业链热度集中在「{lead['name']}」（热度 {lead['heat']}，"
            f"{'偏多' if lead['direction'] == 'bull' else '偏空' if lead['direction'] == 'bear' else '中性'}），"
        )
        if tail["name"] != lead["name"]:
            summary += f"「{tail['name']}」消息催化相对较弱。"
        summary += "整体看，AI 硬件端对资讯更敏感，应用端仍需业绩验证。"
    else:
        summary = "暂未从资讯中识别到 AI 产业链的明显催化，建议结合公告与订单数据进一步验证。"

    strong = [n["name"] for n in ranked[:3]]
    weak = [n["name"] for n in ranked[-3:]] if len(ranked) > 3 else []
    catalysts = sorted([r for n in ranked[:5] for r in n["news"]],
                       key=lambda x: x["time"], reverse=True)
    seen = set()
    uniq_catalysts = []
    for c in catalysts:
        if c["title"] in seen:
            continue
        seen.add(c["title"])
        uniq_catalysts.append(c)
    catalysts = uniq_catalysts[:3]
    core_stocks = []
    for n in ranked[:4]:
        for st in n["stocks"][:2]:
            if st["name"] not in core_stocks:
                core_stocks.append(st["name"])
    ai_brief = {
        "catalysts": catalysts,
        "strong": strong,
        "weak": weak,
        "core_stocks": core_stocks[:6],
        "short_logic": (
            f"短线资金优先博弈「{'、'.join(strong[:2])}」等资讯敏感环节，"
            "关注政策原文与订单落地节奏，警惕情绪冲高后的分化。"
        ) if strong else "暂无明确短线催化，等待政策或产业事件确认。",
        "mid_logic": (
            "中期看算力资本开支、国产化率与模型商业化验证，"
            "硬件业绩确定性高于应用，应用端关注订阅与项目复制。"
        ),
        "risks": list(AI_RISKS),
        "heat": sum(n["heat"] for n in nodes),
        "direction": (
            "bull" if sum(n["bull"] for n in nodes) > sum(n["bear"] for n in nodes)
            else "bear" if sum(n["bear"] for n in nodes) > sum(n["bull"] for n in nodes)
            else "neutral"
        ),
    }
    return {"nodes": nodes, "layers": layers, "summary": summary, "brief": ai_brief}


def _build_summary(items, sectors, stocks, chain, period="day"):
    bull = sum(1 for i in items if i["sentiment"] == "bull")
    bear = sum(1 for i in items if i["sentiment"] == "bear")
    neutral = len(items) - bull - bear
    if bull - bear >= 3:
        tone = "bull"
    elif bear - bull >= 3:
        tone = "bear"
    else:
        tone = "neutral"
    ai_heat = sum(n["heat"] for n in chain["nodes"])
    ai_bull = sum(n["bull"] for n in chain["nodes"])
    ai_bear = sum(n["bear"] for n in chain["nodes"])

    tier_dist = []
    for tier in sorted(TIER_LABELS):
        count = sum(1 for i in items if i.get("tier") == tier)
        if count:
            tier_dist.append({"tier": tier, "label": TIER_LABELS[tier], "count": count})

    cycle_dist = {}
    for i in items:
        cyc = i.get("cycle", "短期（1-5个交易日）")
        cycle_dist[cyc] = cycle_dist.get(cyc, 0) + 1
    cycle_dist = [{"label": k, "count": v}
                  for k, v in sorted(cycle_dist.items(), key=lambda x: x[1], reverse=True)]

    driver_dist = {}
    for i in items:
        drv = i.get("driver", "事件驱动")
        driver_dist[drv] = driver_dist.get(drv, 0) + 1

    top_chain = sorted([n for n in chain["nodes"] if n["heat"]],
                       key=lambda x: x["heat"], reverse=True)

    return {
        "period": period,
        "period_label": PERIOD_LABELS.get(period, "当日"),
        "total": len(items),
        "policy": sum(1 for i in items if i.get("policy")),
        "xwlb": sum(1 for i in items if i["source"] == "新闻联播"),
        "official": sum(1 for i in items if i.get("tier") in (1, 2, 3)),
        "bull": bull, "bear": bear, "neutral": neutral,
        "tone": tone,
        "tier_dist": tier_dist,
        "cycle_dist": cycle_dist,
        "driver_dist": driver_dist,
        "top_sector": sectors[0] if sectors else None,
        "top_stock": stocks[0] if stocks else None,
        "ai_heat": ai_heat,
        "ai_direction": "bull" if ai_bull > ai_bear else "bear" if ai_bear > ai_bull else "neutral",
        "ai_top": top_chain[0]["name"] if top_chain else "",
        "ai_strong": [n["name"] for n in top_chain[:3]],
    }


def _build(items, status, fallback=False, period="day"):
    enriched = [_enrich(i) for i in items]
    noise = sum(1 for i in enriched if i.get("noise"))
    kept = [i for i in enriched if not i.get("noise")]
    if len(kept) < 5:
        kept = enriched
        noise = 0

    uniq = {}
    for i in kept:
        key = i["title"]
        if key and key not in uniq:
            uniq[key] = i
    items = sorted(uniq.values(),
                   key=lambda x: (x.get("weight", 0), x["time"]), reverse=True)
    sectors = _aggregate_sectors(items)
    stocks = _aggregate_stocks(items, sectors)
    gainers, losers = _split_bias(stocks, 10)
    chain = _analyze_chain(items)
    summary = _build_summary(items, sectors, stocks, chain, period)
    summary["noise"] = noise

    top_sectors = [{"name": s["name"], "direction": s["direction"],
                    "impact_level": s["impact_level"], "cycle": s["cycle"],
                    "priority": s["priority"]} for s in sectors[:3]]
    top_stocks = [{"market": s["market"], "code": s["code"], "name": s["name"],
                   "sector": s["sector"], "direction": s["direction"],
                   "impact_level": s["impact_level"], "cycle": s["cycle"]}
                  for s in stocks[:5]]
    handoff = {
        "period": period,
        "period_label": PERIOD_LABELS.get(period, "当日"),
        "tone": summary["tone"],
        "date": _today(),
        "sectors": top_sectors,
        "stocks": top_stocks,
        "ai_focus": summary["ai_strong"],
        "notes": (
            f"消息面整体{'偏多' if summary['tone'] == 'bull' else '偏空' if summary['tone'] == 'bear' else '中性'}，"
            f"核心方向为{'、'.join(s['name'] for s in top_sectors)}；"
            f"AI 产业链关注{'、'.join(summary['ai_strong']) or '暂无'}。"
        ) if top_sectors else "暂未识别到明确消息面主线，建议保持观察。",
    }

    return {
        "at": time.strftime("%H:%M:%S", time.localtime()),
        "date": _today(),
        "period": period,
        "period_label": PERIOD_LABELS.get(period, "当日"),
        "sources": status,
        "degraded": fallback or any(v != "ok" for v in status.values()),
        "fallback": fallback,
        "summary": summary,
        "items": items,
        "sectors": sectors[:12],
        "stocks": stocks[:20],
        "top_gainers": gainers,
        "top_losers": losers,
        "chain": chain,
        "brief": chain["brief"],
        "handoff": handoff,
    }


def _slice_items(items, limit):
    """按权重截断，同时保证新闻联播等来源不被完全挤出"""
    if len(items) <= limit:
        return items
    picked = list(items[:limit])
    for src in ("新闻联播",):
        if any(i["source"] == src for i in picked):
            continue
        extra = [i for i in items if i["source"] == src]
        if not extra:
            continue
        keep = max(1, limit - min(len(extra), max(6, limit // 5)))
        picked = picked[:keep] + extra[:limit - keep]
        picked.sort(key=lambda x: (x.get("weight", 0), x["time"]), reverse=True)
    return picked


def _period_items(items, period):
    """按周期筛选：当日只保留最新交易日资讯，本周保留近 7 天"""
    if period != "day":
        return items
    dates = sorted({i.get("date") for i in items if i.get("date")}, reverse=True)
    if not dates:
        return items
    latest = dates[0]
    recent_dates = set(dates[:2])
    picked = [i for i in items
              if i.get("date") == latest
              or (i.get("source") == "新闻联播" and i.get("date") in recent_dates)]
    return picked if len(picked) >= 8 else items


def _fetch_all():
    """并发抓取全部资讯源，返回 (items, status)"""
    status = {}
    results = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {
            "eastmoney": pool.submit(_fetch_eastmoney, 60),
            "sina": pool.submit(_fetch_sina, 50),
            "xwlb": pool.submit(_fetch_xwlb, 20),
            "cctv": pool.submit(_fetch_cctv, 40),
        }
        fut_map = {fut: key for key, fut in futures.items()}
        for fut in as_completed(fut_map):
            key = fut_map[fut]
            try:
                results[key] = fut.result()
                status[key] = "ok" if results[key] else "empty"
            except Exception:  # noqa
                results[key] = []
                status[key] = "fail"

    items = []
    for key in ("xwlb", "eastmoney", "sina", "cctv"):
        items += results.get(key, [])
    return items, status


def snapshot(limit=60, refresh=False, period="day"):
    """资讯政策与影响分析快照（3 分钟缓存，缓存原始数据以支持周期切换）"""
    if period not in PERIOD_LABELS:
        period = "day"
    now = time.time()
    payload = None
    with _lock:
        fresh = (not refresh) and _cache["raw"] is not None and now - _cache["ts"] < CACHE_TTL
        if fresh and period in _cache["built"]:
            payload = dict(_cache["built"][period])
            payload["cached"] = True

    if payload is None:
        with _lock:
            fresh = (not refresh) and _cache["raw"] is not None and now - _cache["ts"] < CACHE_TTL
            raw, status, fallback = (_cache["raw"], _cache["status"], _cache["fallback"]) \
                if fresh else (None, None, None)
        if raw is None:
            raw, status = _fetch_all()
            fallback = not raw
            if fallback:
                raw = _fallback_items()
            with _lock:
                _cache["ts"] = time.time()
                _cache["raw"] = raw
                _cache["status"] = status
                _cache["fallback"] = fallback
                _cache["built"] = {}

        payload = _build(_period_items(raw, period), status, fallback, period)
        payload["cached"] = False
        with _lock:
            _cache["built"][period] = payload
        payload = dict(payload)

    result = dict(payload)
    result["items"] = _slice_items(payload["items"], limit)
    return result
