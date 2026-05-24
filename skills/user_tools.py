#!/usr/bin/env python3
"""
用户工具 - 收藏管理
====================
数据安全合规声明：
本模块仅存储用户显式收藏的商户 ID 列表，存储于本地 JSON 文件。
不收集、不上传任何用户个人信息。
"""
import os
import json

_FAVORITES_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    '.favorites_store.json'
)


def _load():
    if os.path.exists(_FAVORITES_FILE):
        try:
            with open(_FAVORITES_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return {"favorites": []}


def _save(data):
    os.makedirs(os.path.dirname(_FAVORITES_FILE) or '.', exist_ok=True)
    with open(_FAVORITES_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def add_favorite(merchant_id: int, merchant_name: str = "") -> dict:
    """添加商户到收藏列表。"""
    data = _load()
    for fav in data["favorites"]:
        if fav["merchant_id"] == merchant_id:
            return {"success": False, "message": f"{fav['merchant_name']} 已在收藏中"}
    data["favorites"].append({
        "merchant_id": merchant_id,
        "merchant_name": merchant_name or f"商户#{merchant_id}",
    })
    _save(data)
    return {"success": True, "message": f"已收藏 {merchant_name or f'商户#{merchant_id}'}，小泽会帮你关注它的动态"}


def remove_favorite(merchant_id: int) -> dict:
    """从收藏列表移除商户。"""
    data = _load()
    for i, fav in enumerate(data["favorites"]):
        if fav["merchant_id"] == merchant_id:
            name = fav["merchant_name"]
            data["favorites"].pop(i)
            _save(data)
            return {"success": True, "message": f"已取消收藏 {name}"}
    return {"success": False, "message": f"收藏列表中未找到商户 #{merchant_id}"}


def list_favorites() -> list:
    """列出所有收藏商户。"""
    data = _load()
    return sorted(data["favorites"], key=lambda x: x["merchant_name"])


def check_favorite(merchant_id: int) -> dict:
    """检查某商户是否已收藏。"""
    data = _load()
    for fav in data["favorites"]:
        if fav["merchant_id"] == merchant_id:
            return {"is_favorite": True, "merchant_name": fav["merchant_name"]}
    return {"is_favorite": False}


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')

    print("=== 收藏功能测试 ===")
    r = add_favorite(1, "张记老火锅")
    print(f"添加: {r['message']}")
    r = add_favorite(39, "管记烧烤")
    print(f"添加: {r['message']}")
    r = add_favorite(1, "张记老火锅")
    print(f"重复添加: {r['message']}")

    print("\n收藏列表:")
    for fav in list_favorites():
        print(f"  #{fav['merchant_id']} {fav['merchant_name']}")

    r = check_favorite(39)
    print(f"\n检查 #39: {r}")

    r = remove_favorite(39)
    print(f"移除: {r['message']}")
    print(f"剩余: {len(list_favorites())} 个收藏")
