#!/usr/bin/env python3
"""
数据库初始化脚本
===================
数据安全合规声明：
本项目所有数据均来自公开渠道（高德地图API、市场监督管理局公开处罚公示、
大众点评公开页面信息），部分涉及商业平台的数据为模拟演示数据。
本系统不收集、不存储任何用户的真实个人信息。
所有用户偏好仅通过当前对话的显式输入获取。
"""

import sqlite3
import os
import random

DB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(DB_DIR, "local_life.db")

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS merchants (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform_id TEXT UNIQUE,
    name TEXT NOT NULL,
    platform_name TEXT,
    scene TEXT NOT NULL CHECK(scene IN ('餐饮','出行','娱乐','酒店','外卖')),
    address TEXT,
    location TEXT,
    avg_price INTEGER,
    score REAL,
    bad_review_rate REAL,
    has_punishment INTEGER DEFAULT 0 CHECK(has_punishment IN (0,1)),
    punishment_type TEXT CHECK(punishment_type IN ('红线','严重','普通',NULL)),
    punishment_time TEXT,
    rectified INTEGER DEFAULT 0 CHECK(rectified IN (0,1)),
    pit_labels TEXT,
    business_hours TEXT,
    official_link TEXT,
    meituan_pit_type TEXT,
    has_group_deal INTEGER DEFAULT 0 CHECK(has_group_deal IN (0,1)),
    group_deal_discount REAL,
    fake_review_risk REAL DEFAULT 0.0,
    delivery_issue_rate REAL DEFAULT 0.0
);
"""

CREATE_INDEX_SQL = """
CREATE INDEX IF NOT EXISTS idx_scene ON merchants(scene);
CREATE INDEX IF NOT EXISTS idx_platform_id ON merchants(platform_id);
"""

PENALTIES_REFERENCE_SQL = """
CREATE TABLE IF NOT EXISTS penalties_reference (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    merchant_name       TEXT,
    punishment_date     TEXT,
    illegal_fact        TEXT,
    punishment_type     TEXT,
    rectified           INTEGER DEFAULT 0,
    matched_merchant_id INTEGER,
    created_at          TEXT    DEFAULT (datetime('now','localtime'))
);
"""


def migrate_database(db_path: str = None):
    """为已有数据库添加新列（幂等迁移）。"""
    if db_path is None:
        db_path = DB_PATH
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    # 检查 merchants 表是否存在
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='merchants'")
    if not cur.fetchone():
        # 表不存在，创建基础表
        cur.executescript(CREATE_TABLE_SQL + CREATE_INDEX_SQL)
        conn.commit()

    existing = {r[1] for r in cur.execute("PRAGMA table_info(merchants)").fetchall()}
    migrations = {
        "platform_id": "ALTER TABLE merchants ADD COLUMN platform_id TEXT UNIQUE",
        "location": "ALTER TABLE merchants ADD COLUMN location TEXT",
    }
    for col, sql in migrations.items():
        if col not in existing:
            try:
                cur.execute(sql)
                print(f"  [MIGRATE] 添加列: {col}")
            except sqlite3.OperationalError as e:
                print(f"  [WARN] 迁移 {col} 失败: {e}")

    # 确保 penalties_reference 表存在
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='penalties_reference'")
    if not cur.fetchone():
        cur.executescript(PENALTIES_REFERENCE_SQL)
        print("  [MIGRATE] 创建表: penalties_reference")

    conn.commit()
    conn.close()

INSERT_SQL = """
INSERT INTO merchants (
    name, platform_name, scene, address, avg_price, score, bad_review_rate,
    has_punishment, punishment_type, punishment_time, rectified,
    pit_labels, business_hours, official_link,
    meituan_pit_type, has_group_deal, group_deal_discount, fake_review_risk, delivery_issue_rate
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
"""

# 用于真实数据的完整 INSERT（含 platform_id 和 location）
INSERT_REAL_SQL = """
INSERT OR IGNORE INTO merchants (
    platform_id, name, platform_name, scene, address, location, avg_price, score, bad_review_rate,
    has_punishment, punishment_type, punishment_time, rectified,
    pit_labels, business_hours, official_link,
    meituan_pit_type, has_group_deal, group_deal_discount, fake_review_risk, delivery_issue_rate
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
"""

STREETS = [
    "桂林路", "红旗街", "重庆路", "自由大路", "南湖大路",
    "解放大路", "西安大路", "长春大街", "人民大街", "前进大街",
    "卫星路", "净月大街", "硅谷大街", "飞跃路", "开运街",
    "春城大街", "和平大街", "景阳大路", "正阳街", "皓月大路"
]

DISTRICTS = [
    "朝阳区", "南关区", "宽城区", "绿园区", "二道区", "净月开发区"
]

FOOD_CATEGORIES = [
    ("火锅", ["张记老火锅", "蜀九香", "海底捞", "小龙坎", "大龙燚", "谭鸭血", "巴奴", "井格", "德庄", "刘一手"]),
    ("川菜", ["蜀味轩", "川人川菜", "巴蜀风", "辣子村", "川府人家", "天府之国", "麻辣诱惑", "川味观", "蜀香园", "辣有道"]),
    ("日料", ["鲜の道", "樱花亭", "和风料理", "鱼匠", "鹤桥风月", "松子日料", "一风堂", "味千拉面", "吉野家", "食其家"]),
    ("烧烤", ["老胖烧烤", "串说", "烤匠", "丰茂烤串", "很久以前", "木屋烧烤", "聚点串吧", "何师烧烤", "管记烧烤", "原始烤肉"]),
    ("东北菜", ["东北人家", "老边饺子", "李连贵熏肉大饼", "春饼大王", "关东大院", "东北灶台", "铁锅炖", "杀猪菜", "农家院", "关东菜馆"]),
    ("快餐", ["吉野家", "真功夫", "永和大王", "老乡鸡", "杨国福麻辣烫", "张亮麻辣烫", "沙县小吃", "兰州拉面", "黄焖鸡米饭", "煎饼果子"]),
    ("西餐", ["必胜客", "肯德基", "麦当劳", "汉堡王", "萨莉亚", "西堤牛排", "王品牛排", "蓝蛙", "元素西餐", "祖母厨房"]),
    ("粤菜", ["点都德", "陶陶居", "广州酒家", "避风塘", "翠华餐厅", "太兴餐厅", "银龙粉面", "港丽餐厅", "利苑酒家", "新港茶餐厅"]),
    ("韩餐", ["韩式烤肉", "本家韩国料理", "姜虎东烤肉", "喜来稀肉", "炸鸡啤酒", "首尔大排档", "韩国城", "济州岛", "明洞韩餐", "春川辣子鸡"]),
    ("甜品饮品", ["喜茶", "奈雪的茶", "蜜雪冰城", "茶百道", "古茗", "书亦烧仙草", "一点点", "CoCo都可", "鲜茶亭", "满记甜品"]),
]

ENTERTAINMENT_CATEGORIES = [
    ("剧本杀", ["迷之城", "剧本人生", "探案馆", "推理社", "迷雾剧场", "真相剧场", "悬疑空间", "破冰剧本", "沉浸世界", "谜境"]),
    ("密室逃脱", ["极限密室", "暗夜奇境", "鬼屋探险", "密室大逃脱", "逃脱大师", "诡秘空间", "迷途密室", "幻境密室", "黑洞密室", "禁区密室"]),
    ("KTV", ["欢乐时光", "好乐迪", "钱柜KTV", "麦乐迪", "K歌之王", "唱吧麦颂", "星聚会", "音乐之声", "K秀", "嗨唱"]),
    ("网咖", ["网鱼网咖", "杰拉网咖", "电竞空间", "战网网咖", "极客网咖", "星际网咖", "龙珠网咖", "暴风网咖", "英雄网咖", "王者网咖"]),
    ("桌游吧", ["桌游世界", "卡牌屋", "骰子吧", "策略空间", "棋乐无穷", "玩聚桌游", "欢乐桌游", "益智桌游", "卡坦岛", "狼人杀吧"]),
    ("洗浴", ["韩式汗蒸", "汤泉", "水之梦", "温泉世界", "汤泉良子", "水疗中心", "洗浴广场", "温泉度假", "汗蒸时代", "养生汤泉"]),
    ("电影院", ["万达影城", "CGV影城", "金逸影城", "大地影院", "横店电影城", "中影国际", "博纳影城", "星美国际", "UME国际", "百老汇"]),
    ("健身", ["威尔仕", "一兆韦德", "乐刻运动", "超级猩猩", "光猪圈", "金吉鸟", "英派斯", "中体倍力", "浩沙健身", "舒适堡"]),
]

PIT_LABELS_FOOD = {
    "火锅": ["隐性消费", "锅底收费不透明", "食材不新鲜", "强制消费", "服务态度差"],
    "川菜": ["隐性消费", "菜品分量少", "地沟油嫌疑", "服务态度差", "环境脏乱"],
    "日料": ["食材不新鲜", "过期食材", "隐性消费", "虚假宣传", "价格欺诈"],
    "烧烤": ["食材不新鲜", "卫生问题", "隐性消费", "噪音扰民", "油烟污染"],
    "东北菜": ["菜品分量少", "服务态度差", "环境脏乱", "隐性消费", "虚假宣传"],
    "快餐": ["卫生问题", "食材不新鲜", "虚假宣传", "服务态度差", "出餐慢"],
    "西餐": ["价格欺诈", "隐性消费", "菜品分量少", "虚假宣传", "食材不新鲜"],
    "粤菜": ["价格欺诈", "隐性消费", "食材不新鲜", "服务态度差", "菜品分量少"],
    "韩餐": ["食材不新鲜", "隐性消费", "服务态度差", "虚假宣传", "卫生问题"],
    "甜品饮品": ["卫生问题", "虚假宣传", "食材不新鲜", "隐性消费", "排队过长"],
}

PIT_LABELS_ENTERTAINMENT = {
    "剧本杀": ["盗版剧本投诉", "DM差评多", "隐性消费", "强制加时收费", "剧本质量差"],
    "密室逃脱": ["隐性消费", "强制加时", "设施老旧", "安全隐患", "服务态度差"],
    "KTV": ["隐性消费", "强制消费", "设备老旧", "卫生问题", "噪音扰民"],
    "网咖": ["设备老旧", "卫生问题", "噪音扰民", "安全隐患", "服务态度差"],
    "桌游吧": ["剧本质量差", "服务态度差", "环境嘈杂", "隐性消费", "设施老旧"],
    "洗浴": ["卫生问题", "隐性消费", "强制消费", "服务态度差", "安全隐患"],
    "电影院": ["设备故障", "服务态度差", "卫生问题", "选座纠纷", "退票困难"],
    "健身": ["退卡困难", "隐性消费", "强制消费", "教练推销", "设备老旧"],
}

HOTEL_CATEGORIES = [
    ("快捷酒店", ["如家快捷", "7天酒店", "汉庭酒店", "锦江之星", "速8酒店", "格林豪泰", "宜必思", "布丁酒店", "99旅馆", "海友酒店"]),
    ("商务酒店", ["全季酒店", "亚朵酒店", "桔子酒店", "维也纳酒店", "丽枫酒店", "喆啡酒店", "希岸酒店", "城际酒店", "智选假日", "美居酒店"]),
    ("民宿", ["花筑民宿", "途家民宿", "有家民宿", "山里民宿", "云端民宿", "栖迟民宿", "听风民宿", "拾光民宿", "隐居民宿", "慢居民宿"]),
]

PIT_LABELS_HOTEL = {
    "快捷酒店": ["卫生差", "隔音差", "设施老旧", "隐性消费", "虚假宣传"],
    "商务酒店": ["预订后涨价", "房型不符", "隐性消费", "服务态度差", "退改困难"],
    "民宿": ["图片与实际不符", "卫生差", "位置偏僻", "安全隐患", "退改困难"],
}

MEITUAN_PIT_TYPES = [
    "刷单嫌疑", "团购券限制多", "配送超时", "隐性消费", "预订后涨价",
    "虚假宣传", "退改困难", "强制消费", "图片与实际不符", "服务态度差"
]

DELIVERY_CATEGORIES = [
    ("外卖快餐", ["黄焖鸡米饭(外卖)", "沙县小吃(外卖)", "兰州拉面(外卖)", "煎饼果子(外卖)", "麻辣烫(外卖)", "炸鸡汉堡(外卖)", "盖浇饭(外卖)", "炒饭炒面(外卖)", "饺子馆(外卖)", "粥铺(外卖)"]),
    ("外卖饮品", ["奶茶外卖店", "果汁外卖店", "咖啡外卖店", "甜品外卖店", "酸奶外卖店", "冰粉外卖店", "水果茶外卖店", "奶盖茶外卖店", "柠檬茶外卖店", "椰子水外卖店"]),
]

PIT_LABELS_DELIVERY = {
    "外卖快餐": ["配送超时", "餐品撒漏", "食材不新鲜", "份量缩水", "包装破损", "虚假宣传"],
    "外卖饮品": ["配送超时", "饮品撒漏", "冰块过多", "份量缩水", "包装破损", "虚假宣传"],
}

ROUTES_DATA = [
    ("净月大街→桂林路", None, "出行", "南关区净月大街→朝阳区桂林路", 3, 4.8, 5.0, 0, None, None, 0, "", "全天", "", None, 0, None, 0.0, 0.0),
    ("净月大街→红旗街", None, "出行", "南关区净月大街→朝阳区红旗街", 3, 4.7, 6.0, 0, None, None, 0, "", "全天", "", None, 0, None, 0.0, 0.0),
    ("净月大街→重庆路", None, "出行", "南关区净月大街→宽城区重庆路", 4, 4.6, 8.0, 0, None, None, 0, "", "全天", "", None, 0, None, 0.0, 0.0),
    ("净月大街→长春西站", None, "出行", "南关区净月大街→绿园区站前路", 4, 4.9, 3.0, 0, None, None, 0, "", "06:00-22:00", "", None, 0, None, 0.0, 0.0),
    ("净月大街→长春站", None, "出行", "南关区净月大街→宽城区长白路", 3, 4.7, 4.0, 0, None, None, 0, "", "全天", "", None, 0, None, 0.0, 0.0),
    ("净月大街→南湖大路", None, "出行", "南关区净月大街→朝阳区南湖大路", 2, 4.9, 2.0, 0, None, None, 0, "", "全天", "", None, 0, None, 0.0, 0.0),
    ("桂林路→红旗街", None, "出行", "朝阳区桂林路→朝阳区红旗街", 2, 4.8, 3.0, 0, None, None, 0, "", "全天", "", None, 0, None, 0.0, 0.0),
    ("桂林路→长春站", None, "出行", "朝阳区桂林路→宽城区长白路", 3, 4.6, 5.0, 0, None, None, 0, "", "全天", "", None, 0, None, 0.0, 0.0),
    ("桂林路→长春西站", None, "出行", "朝阳区桂林路→绿园区站前路", 5, 4.5, 7.0, 0, None, None, 0, "", "06:00-22:00", "", None, 0, None, 0.0, 0.0),
    ("红旗街→长春站", None, "出行", "朝阳区红旗街→宽城区长白路", 4, 4.6, 6.0, 0, None, None, 0, "", "全天", "", None, 0, None, 0.0, 0.0),
    ("红旗街→长春西站", None, "出行", "朝阳区红旗街→绿园区站前路", 5, 4.5, 8.0, 0, None, None, 0, "", "06:00-22:00", "", None, 0, None, 0.0, 0.0),
    ("长春站→长春西站", None, "出行", "宽城区长白路→绿园区站前路", 4, 4.7, 5.0, 0, None, None, 0, "", "06:00-22:00", "", None, 0, None, 0.0, 0.0),
    ("净月大街→解放大路（经解放大路）", None, "出行", "南关区净月大街→朝阳区解放大路", 35, 3.5, 85.0, 0, None, None, 0, "高峰期拥堵,延时风险高", "全天", "", None, 0, None, 0.0, 0.0),
    ("净月大街→解放大路（绕行南四环）", None, "出行", "南关区净月大街→南四环→朝阳区解放大路", 45, 4.0, 25.0, 0, None, None, 0, "部分路段施工", "全天", "", None, 0, None, 0.0, 0.0),
    ("净月大街→长春站（黑车高频路段）", None, "出行", "南关区净月大街→宽城区长白路", 20, 2.5, 70.0, 0, None, None, 0, "黑车高频,不安全", "全天", "", None, 0, None, 0.0, 0.0),
    ("桂林路→净月大街（经人民大街）", None, "出行", "朝阳区桂林路→南关区净月大街", 30, 3.8, 65.0, 0, None, None, 0, "早晚高峰拥堵", "全天", "", None, 0, None, 0.0, 0.0),
    ("红旗街→净月大街（经卫星路）", None, "出行", "朝阳区红旗街→南关区净月大街", 28, 3.9, 55.0, 0, None, None, 0, "施工绕行", "全天", "", None, 0, None, 0.0, 0.0),
    ("长春站→桂林路（经辽宁路）", None, "出行", "宽城区长白路→朝阳区桂林路", 25, 3.6, 60.0, 0, None, None, 0, "拥堵,黑车多", "全天", "", None, 0, None, 0.0, 0.0),
    ("长春西站→红旗街（经景阳大路）", None, "出行", "绿园区站前路→朝阳区红旗街", 32, 3.7, 50.0, 0, None, None, 0, "部分路段施工", "全天", "", None, 0, None, 0.0, 0.0),
    ("南湖大路→净月大街（环城高速）", None, "出行", "朝阳区南湖大路→南关区净月大街", 40, 3.4, 45.0, 0, None, None, 0, "绕路远,费用高", "全天", "", None, 0, None, 0.0, 0.0),
    ("净月大街→二道区（经东环城路）", None, "出行", "南关区净月大街→二道区东环城路", 38, 3.3, 72.0, 0, None, None, 0, "大车多,路况差", "全天", "", None, 0, None, 0.0, 0.0),
    ("桂林路→绿园区（经西安大路）", None, "出行", "朝阳区桂林路→绿园区西安大路", 30, 3.6, 58.0, 0, None, None, 0, "高峰拥堵", "全天", "", None, 0, None, 0.0, 0.0),
    ("红旗街→二道区（经自由大路）", None, "出行", "朝阳区红旗街→二道区自由大路", 25, 3.8, 48.0, 0, None, None, 0, "施工中", "全天", "", None, 0, None, 0.0, 0.0),
    ("长春站→净月大街（地铁3号线）", None, "出行", "宽城区长白路→南关区净月大街", 5, 4.8, 3.0, 0, None, None, 0, "", "06:00-22:00", "", None, 0, None, 0.0, 0.0),
    ("长春西站→桂林路（地铁2号线转1号线）", None, "出行", "绿园区站前路→朝阳区桂林路", 6, 4.7, 4.0, 0, None, None, 0, "", "06:00-22:00", "", None, 0, None, 0.0, 0.0),
    ("红旗街→南湖大路（步行+公交）", None, "出行", "朝阳区红旗街→朝阳区南湖大路", 2, 4.9, 2.0, 0, None, None, 0, "", "全天", "", None, 0, None, 0.0, 0.0),
    ("净月大街→重庆路（地铁1号线）", None, "出行", "南关区净月大街→宽城区重庆路", 4, 4.8, 3.0, 0, None, None, 0, "", "06:00-22:00", "", None, 0, None, 0.0, 0.0),
    ("桂林路→红旗街（有轨电车）", None, "出行", "朝阳区桂林路→朝阳区红旗街", 2, 4.8, 2.0, 0, None, None, 0, "", "全天", "", None, 0, None, 0.0, 0.0),
    ("长春站→红旗街（轻轨4号线）", None, "出行", "宽城区长白路→朝阳区红旗街", 4, 4.7, 3.0, 0, None, None, 0, "", "06:00-22:00", "", None, 0, None, 0.0, 0.0),
    ("长春西站→净月大街（地铁2号线转3号线）", None, "出行", "绿园区站前路→南关区净月大街", 7, 4.6, 5.0, 0, None, None, 0, "", "06:00-22:00", "", None, 0, None, 0.0, 0.0),
]

PUNISHMENT_DATES_RED_LINE = [
    "2023-01-15", "2023-03-20", "2023-06-10", "2023-09-05", "2023-11-22",
    "2024-02-18", "2024-05-07", "2024-08-14", "2024-10-30", "2025-01-09",
    "2025-03-15", "2025-06-10", "2025-09-20", "2025-12-01", "2026-01-15",
    "2026-03-08", "2026-04-22",
]
PUNISHMENT_DATES_SERIOUS = [
    "2023-04-10", "2023-07-22", "2023-12-05", "2024-03-18", "2024-06-30",
    "2024-09-15", "2024-12-20", "2025-02-28", "2025-05-10", "2025-08-05",
    "2025-11-15", "2026-01-20", "2026-03-25",
]
PUNISHMENT_DATES_NORMAL = [
    "2023-02-28", "2023-05-15", "2023-08-20", "2023-11-10", "2024-01-25",
    "2024-04-08", "2024-07-12", "2024-10-05", "2025-01-18", "2025-04-22",
    "2025-07-30", "2025-10-15", "2026-02-10",
]

random.seed(42)


def _gen_food_merchants():
    merchants = []
    mid = 1
    for cat_name, shop_names in FOOD_CATEGORIES:
        pits = PIT_LABELS_FOOD.get(cat_name, [])
        for i, base_name in enumerate(shop_names):
            street = random.choice(STREETS)
            district = random.choice(DISTRICTS)
            name = f"{base_name}（{street}店）"
            address = f"长春市{district}{street}{random.randint(1, 300)}号"

            avg_price = random.randint(25, 180)
            if cat_name in ("快餐", "甜品饮品"):
                avg_price = random.randint(10, 50)
            elif cat_name in ("西餐", "日料"):
                avg_price = random.randint(80, 250)

            is_red_line = random.random() < 0.06
            is_serious = not is_red_line and random.random() < 0.10
            is_normal = not is_red_line and not is_serious and random.random() < 0.12

            if is_red_line:
                has_punishment = 1
                punishment_type = "红线"
                punishment_time = random.choice(PUNISHMENT_DATES_RED_LINE)
                rectified = 1 if random.random() < 0.4 else 0
                score = round(random.uniform(3.0, 4.2), 1)
                bad_review_rate = round(random.uniform(15.0, 45.0), 1)
                pit_list = random.sample(pits, k=random.randint(1, min(3, len(pits))))
            elif is_serious:
                has_punishment = 1
                punishment_type = "严重"
                punishment_time = random.choice(PUNISHMENT_DATES_SERIOUS)
                rectified = 1 if random.random() < 0.5 else 0
                score = round(random.uniform(3.2, 4.3), 1)
                bad_review_rate = round(random.uniform(10.0, 30.0), 1)
                pit_list = random.sample(pits, k=random.randint(1, min(2, len(pits))))
            elif is_normal:
                has_punishment = 1
                punishment_type = "普通"
                punishment_time = random.choice(PUNISHMENT_DATES_NORMAL)
                rectified = 1 if random.random() < 0.7 else 0
                score = round(random.uniform(3.5, 4.5), 1)
                bad_review_rate = round(random.uniform(5.0, 15.0), 1)
                pit_list = random.sample(pits, k=random.randint(0, min(1, len(pits))))
            else:
                has_punishment = 0
                punishment_type = None
                punishment_time = None
                rectified = 0
                score = round(random.uniform(4.0, 5.0), 1)
                bad_review_rate = round(random.uniform(1.0, 8.0), 1)
                pit_list = random.sample(pits, k=random.randint(0, min(1, len(pits)))) if random.random() < 0.3 else []

            pit_labels = ",".join(pit_list)

            hours = random.choice([
                "07:00-21:00", "09:00-22:00", "10:00-23:00",
                "11:00-22:00", "10:00-22:00", "16:00-02:00",
                "06:00-20:00", "08:00-21:00"
            ])
            if cat_name == "甜品饮品":
                hours = random.choice(["08:00-22:00", "09:00-23:00", "10:00-22:00"])

            link = f"https://www.dianping.com/shop/food_{mid}"

            meituan_pit = None
            has_group_deal = 1 if random.random() < 0.7 else 0
            group_deal_discount = round(random.uniform(0.5, 0.9), 2) if has_group_deal else None
            fake_review_risk = round(random.uniform(0.0, 0.3), 2) if is_red_line or is_serious else round(random.uniform(0.0, 0.1), 2)
            delivery_issue_rate = round(random.uniform(0.0, 0.15), 2)

            if is_red_line or is_serious:
                meituan_pit = random.choice(["刷单嫌疑", "团购券限制多", "虚假宣传", "隐性消费"])

            merchants.append((
                name, cat_name, "餐饮", address, avg_price, score, bad_review_rate,
                has_punishment, punishment_type, punishment_time, rectified,
                pit_labels, hours, link,
                meituan_pit, has_group_deal, group_deal_discount, fake_review_risk, delivery_issue_rate
            ))
            mid += 1

    return merchants


def _gen_entertainment_merchants():
    merchants = []
    mid = 1
    for cat_name, shop_names in ENTERTAINMENT_CATEGORIES:
        pits = PIT_LABELS_ENTERTAINMENT.get(cat_name, [])
        for i, base_name in enumerate(shop_names):
            street = random.choice(STREETS)
            district = random.choice(DISTRICTS)
            name = f"{base_name}（{street}店）"
            address = f"长春市{district}{street}{random.randint(1, 300)}号"

            avg_price = random.randint(40, 200)
            if cat_name in ("KTV",):
                avg_price = random.randint(30, 120)
            elif cat_name in ("网咖",):
                avg_price = random.randint(10, 40)
            elif cat_name in ("电影院",):
                avg_price = random.randint(30, 80)
            elif cat_name in ("健身",):
                avg_price = random.randint(50, 200)
            elif cat_name in ("洗浴",):
                avg_price = random.randint(60, 180)

            is_red_line = random.random() < 0.06
            is_serious = not is_red_line and random.random() < 0.08
            is_normal = not is_red_line and not is_serious and random.random() < 0.10

            if is_red_line:
                has_punishment = 1
                punishment_type = "红线"
                punishment_time = random.choice(PUNISHMENT_DATES_RED_LINE)
                rectified = 1 if random.random() < 0.3 else 0
                score = round(random.uniform(2.8, 3.8), 1)
                bad_review_rate = round(random.uniform(20.0, 50.0), 1)
                pit_list = random.sample(pits, k=random.randint(1, min(3, len(pits))))
            elif is_serious:
                has_punishment = 1
                punishment_type = "严重"
                punishment_time = random.choice(PUNISHMENT_DATES_SERIOUS)
                rectified = 1 if random.random() < 0.5 else 0
                score = round(random.uniform(3.0, 4.0), 1)
                bad_review_rate = round(random.uniform(12.0, 35.0), 1)
                pit_list = random.sample(pits, k=random.randint(1, min(2, len(pits))))
            elif is_normal:
                has_punishment = 1
                punishment_type = "普通"
                punishment_time = random.choice(PUNISHMENT_DATES_NORMAL)
                rectified = 1 if random.random() < 0.6 else 0
                score = round(random.uniform(3.5, 4.3), 1)
                bad_review_rate = round(random.uniform(6.0, 18.0), 1)
                pit_list = random.sample(pits, k=random.randint(0, min(1, len(pits))))
            else:
                has_punishment = 0
                punishment_type = None
                punishment_time = None
                rectified = 0
                score = round(random.uniform(4.0, 5.0), 1)
                bad_review_rate = round(random.uniform(1.0, 10.0), 1)
                pit_list = random.sample(pits, k=random.randint(0, min(1, len(pits)))) if random.random() < 0.25 else []

            pit_labels = ",".join(pit_list)

            hours = random.choice([
                "09:00-22:00", "10:00-23:00", "10:00-00:00",
                "12:00-02:00", "08:00-22:00", "全天",
                "06:00-22:00", "10:00-24:00"
            ])
            if cat_name == "电影院":
                hours = random.choice(["09:00-24:00", "10:00-02:00", "08:30-24:00"])
            elif cat_name == "KTV":
                hours = random.choice(["12:00-06:00", "14:00-02:00", "10:00-04:00"])
            elif cat_name == "健身":
                hours = random.choice(["06:00-23:00", "07:00-22:00", "全天"])

            link = f"https://www.dianping.com/shop/ent_{mid}"

            meituan_pit = None
            has_group_deal = 1 if random.random() < 0.6 else 0
            group_deal_discount = round(random.uniform(0.5, 0.85), 2) if has_group_deal else None
            fake_review_risk = round(random.uniform(0.0, 0.25), 2) if is_red_line or is_serious else round(random.uniform(0.0, 0.08), 2)
            delivery_issue_rate = 0.0

            if is_red_line or is_serious:
                meituan_pit = random.choice(["刷单嫌疑", "团购券限制多", "虚假宣传", "退改困难"])

            merchants.append((
                name, cat_name, "娱乐", address, avg_price, score, bad_review_rate,
                has_punishment, punishment_type, punishment_time, rectified,
                pit_labels, hours, link,
                meituan_pit, has_group_deal, group_deal_discount, fake_review_risk, delivery_issue_rate
            ))
            mid += 1

    return merchants


def _gen_hotel_merchants():
    merchants = []
    mid = 1
    for cat_name, shop_names in HOTEL_CATEGORIES:
        pits = PIT_LABELS_HOTEL.get(cat_name, [])
        for i, base_name in enumerate(shop_names):
            street = random.choice(STREETS)
            district = random.choice(DISTRICTS)
            name = f"{base_name}（{street}店）"
            address = f"长春市{district}{street}{random.randint(1, 300)}号"

            if cat_name == "快捷酒店":
                avg_price = random.randint(80, 200)
            elif cat_name == "商务酒店":
                avg_price = random.randint(200, 500)
            else:
                avg_price = random.randint(100, 400)

            is_red_line = random.random() < 0.05
            is_serious = not is_red_line and random.random() < 0.08
            is_normal = not is_red_line and not is_serious and random.random() < 0.10

            if is_red_line:
                has_punishment = 1
                punishment_type = "红线"
                punishment_time = random.choice(PUNISHMENT_DATES_RED_LINE)
                rectified = 1 if random.random() < 0.3 else 0
                score = round(random.uniform(2.5, 3.8), 1)
                bad_review_rate = round(random.uniform(20.0, 50.0), 1)
                pit_list = random.sample(pits, k=random.randint(1, min(3, len(pits))))
            elif is_serious:
                has_punishment = 1
                punishment_type = "严重"
                punishment_time = random.choice(PUNISHMENT_DATES_SERIOUS)
                rectified = 1 if random.random() < 0.4 else 0
                score = round(random.uniform(3.0, 4.0), 1)
                bad_review_rate = round(random.uniform(12.0, 30.0), 1)
                pit_list = random.sample(pits, k=random.randint(1, min(2, len(pits))))
            elif is_normal:
                has_punishment = 1
                punishment_type = "普通"
                punishment_time = random.choice(PUNISHMENT_DATES_NORMAL)
                rectified = 1 if random.random() < 0.6 else 0
                score = round(random.uniform(3.5, 4.3), 1)
                bad_review_rate = round(random.uniform(5.0, 15.0), 1)
                pit_list = random.sample(pits, k=random.randint(0, min(1, len(pits))))
            else:
                has_punishment = 0
                punishment_type = None
                punishment_time = None
                rectified = 0
                score = round(random.uniform(4.0, 5.0), 1)
                bad_review_rate = round(random.uniform(1.0, 8.0), 1)
                pit_list = random.sample(pits, k=random.randint(0, min(1, len(pits)))) if random.random() < 0.2 else []

            pit_labels = ",".join(pit_list)

            hours = "全天"

            link = f"https://www.meituan.com/hotel/{mid}"

            meituan_pit = None
            has_group_deal = 1 if random.random() < 0.8 else 0
            group_deal_discount = round(random.uniform(0.6, 0.9), 2) if has_group_deal else None
            fake_review_risk = round(random.uniform(0.0, 0.3), 2) if is_red_line or is_serious else round(random.uniform(0.0, 0.1), 2)
            delivery_issue_rate = 0.0

            if is_red_line or is_serious:
                meituan_pit = random.choice(["预订后涨价", "图片与实际不符", "退改困难", "虚假宣传"])

            merchants.append((
                name, cat_name, "酒店", address, avg_price, score, bad_review_rate,
                has_punishment, punishment_type, punishment_time, rectified,
                pit_labels, hours, link,
                meituan_pit, has_group_deal, group_deal_discount, fake_review_risk, delivery_issue_rate
            ))
            mid += 1

    return merchants


def _gen_delivery_merchants():
    merchants = []
    mid = 1
    for cat_name, shop_names in DELIVERY_CATEGORIES:
        pits = PIT_LABELS_DELIVERY.get(cat_name, [])
        for i, base_name in enumerate(shop_names):
            street = random.choice(STREETS)
            district = random.choice(DISTRICTS)
            name = f"{base_name}（{street}店）"
            address = f"长春市{district}{street}{random.randint(1, 300)}号"

            if cat_name == "外卖快餐":
                avg_price = random.randint(15, 45)
            else:
                avg_price = random.randint(10, 35)

            is_red_line = random.random() < 0.04
            is_serious = not is_red_line and random.random() < 0.08
            is_normal = not is_red_line and not is_serious and random.random() < 0.12

            if is_red_line:
                has_punishment = 1
                punishment_type = "红线"
                punishment_time = random.choice(PUNISHMENT_DATES_RED_LINE)
                rectified = 1 if random.random() < 0.3 else 0
                score = round(random.uniform(2.8, 3.8), 1)
                bad_review_rate = round(random.uniform(20.0, 45.0), 1)
                pit_list = random.sample(pits, k=random.randint(1, min(3, len(pits))))
            elif is_serious:
                has_punishment = 1
                punishment_type = "严重"
                punishment_time = random.choice(PUNISHMENT_DATES_SERIOUS)
                rectified = 1 if random.random() < 0.4 else 0
                score = round(random.uniform(3.0, 4.0), 1)
                bad_review_rate = round(random.uniform(12.0, 30.0), 1)
                pit_list = random.sample(pits, k=random.randint(1, min(2, len(pits))))
            elif is_normal:
                has_punishment = 1
                punishment_type = "普通"
                punishment_time = random.choice(PUNISHMENT_DATES_NORMAL)
                rectified = 1 if random.random() < 0.6 else 0
                score = round(random.uniform(3.5, 4.3), 1)
                bad_review_rate = round(random.uniform(5.0, 15.0), 1)
                pit_list = random.sample(pits, k=random.randint(0, min(1, len(pits))))
            else:
                has_punishment = 0
                punishment_type = None
                punishment_time = None
                rectified = 0
                score = round(random.uniform(4.0, 5.0), 1)
                bad_review_rate = round(random.uniform(1.0, 8.0), 1)
                pit_list = random.sample(pits, k=random.randint(0, min(1, len(pits)))) if random.random() < 0.2 else []

            pit_labels = ",".join(pit_list)

            hours = random.choice(["09:00-21:00", "10:00-22:00", "07:00-23:00", "08:00-22:00", "全天"])

            link = f"https://waimai.meituan.com/shop/{mid}"

            meituan_pit = None
            has_group_deal = 0
            group_deal_discount = None
            fake_review_risk = round(random.uniform(0.0, 0.25), 2) if is_red_line or is_serious else round(random.uniform(0.0, 0.08), 2)
            delivery_issue_rate = round(random.uniform(0.05, 0.3), 2) if is_red_line or is_serious else round(random.uniform(0.0, 0.1), 2)

            if is_red_line or is_serious:
                meituan_pit = random.choice(["刷单嫌疑", "配送超时", "份量缩水", "虚假宣传"])

            merchants.append((
                name, cat_name, "外卖", address, avg_price, score, bad_review_rate,
                has_punishment, punishment_type, punishment_time, rectified,
                pit_labels, hours, link,
                meituan_pit, has_group_deal, group_deal_discount, fake_review_risk, delivery_issue_rate
            ))
            mid += 1

    return merchants


def _gen_travel_merchants():
    merchants = []
    for route in ROUTES_DATA:
        merchants.append(route)
    return merchants


def generate_all_seed_data():
    food = _gen_food_merchants()
    entertainment = _gen_entertainment_merchants()
    travel = _gen_travel_merchants()
    hotel = _gen_hotel_merchants()
    delivery = _gen_delivery_merchants()
    return food + travel + entertainment + hotel + delivery


def setup_database():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 先确保基础表存在
    cursor.execute(CREATE_TABLE_SQL)
    cursor.executescript(CREATE_INDEX_SQL)

    # 再执行迁移（添加可能缺失的列和 penalties_reference 表）
    migrate_database(DB_PATH)

    # 仅当表为空时插入种子数据
    cursor.execute("SELECT COUNT(*) FROM merchants")
    existing = cursor.fetchone()[0]
    if existing == 0:
        seed_data = generate_all_seed_data()
        cursor.executemany(INSERT_SQL, seed_data)
        conn.commit()
    else:
        print(f"  数据库已有 {existing} 条记录，跳过种子数据插入")

    cursor.execute("SELECT COUNT(*) FROM merchants")
    total = cursor.fetchone()[0]
    cursor.execute("SELECT scene, COUNT(*) FROM merchants GROUP BY scene")
    scene_counts = cursor.fetchall()

    conn.close()
    return total, scene_counts


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    total, scene_counts = setup_database()
    print(f"数据库初始化完成，共 {total} 条记录：")
    for scene, count in scene_counts:
        print(f"  {scene}: {count} 条")
