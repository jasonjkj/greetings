"""engine.py — 投递引擎：问候池路径 + 信息包路径 + 守卫。

迁移自旧问候实现；宿主耦合（活跃守卫 / LLM 等）全部
改由 `slots.Slots` 注入。
"""

from __future__ import annotations

import argparse
import random
from datetime import datetime
from pathlib import Path

from . import atoms, config, paths, pool, render, slots as slots_mod
from .pool import _load_used, _save_used, _used_key

# 事实/信息类内容不过润色（黄历/天气/星座/节日）；提问类人称视角手工精调也不过
NO_POLISH = {"黄历", "天气", "星座", "节日", "提问"}

_DELIVERY_OWNED = config.OWNED_IDS


def cron_pool_greeting(cfg, *, slots, now=None, rng=None, pool_path=None, used_path=None):
    """白天/其他时段池子问候。返回待投递文本，跳过/无条目返回 None。

    复刻行为：pick → 发送门 → build_text → 邀约尾巴（正文末尾）→ 润色(信息类跳过) →
    mood_prefix → 微信冒号标题行 → mood_tail → poem_tail → 1800 字节截断 →
    `\\n`+MIRROR 标记 → 记 used（一律写回上下文）。
    """
    chosen = pool.pick(cfg, now=now, pool_path=pool_path, used_path=used_path, rng=rng)
    if not chosen:
        return None
    rng = rng if rng is not None else random
    if rng.random() < config.chances(cfg)["pool_send"]:
        return None
    out = render.build_text(chosen)
    # 邀约/能力尾巴（宿主自持文案；追加在正文末尾，缺省无）
    invite, _rp_hit = slots.scenario_invite()
    if invite:
        out = f"{out}\n\n{invite}"
    # 事实/信息类不润色
    if chosen["big"] not in NO_POLISH:
        out = slots.llm_polish(out)
    # 情绪前缀（emoji 并入首行）
    out = slots.mood_prefix() + out
    # 微信防拆气泡：多行短句补一行"类别："冒号结尾标题行
    if "\n" in out.strip():
        title = chosen["big"]
        if render.utf8_bytes(title) <= 24:
            out = f"{title}：\n\n{out}"
    # 心情询问尾巴（提问类跳过，避免问两次）
    if chosen["big"] != "提问":
        mt = slots.mood_tail()
        if mt:
            out += mt
    # 每日一诗尾巴（20% 概率，按季节）
    out += slots.poem_tail()
    # 多字节截断（1800 UTF-8 字节）
    if render.utf8_bytes(out) > 1800:
        out = out.encode("utf-8")[:1800].decode("utf-8", errors="ignore")
    # 一律写回会话上下文
    out += "\n" + render.MIRROR_SESSION_MARKER
    # 标记 used（键 = big|sub|content，与挑选端一致）
    used = _load_used(used_path)
    used_keys = chosen.get("_ai_keys") or [_used_key(chosen)]
    _save_used(used + used_keys, used_path)
    return out


def cron_info_pack_greeting(cfg, *, slots, pool_path=None):
    """9 点信息包。返回待投递文本；无数据返回 None。

    附早安 ending（抽签 + 能力轮换 + 心情询问，一天一次）；截断；MIRROR 标记。
    """
    pack = cfg.get("info_pack", {})
    if not pack.get("enabled", True):
        return None
    out = render.build_info_pack(cfg, pool_path=pool_path)
    if not out:
        return None
    tail, _tail_mood = render.compose_ending(slots)
    if tail:
        out = f"{out}\n\n{tail}"
    if render.utf8_bytes(out) > 1800:
        out = out.encode("utf-8")[:1800].decode("utf-8", errors="ignore")
    out += "\n" + render.MIRROR_SESSION_MARKER
    return out


def scene_active(slots) -> bool:
    """活跃/忙碌时不发白天主动问候。

    should_send 语义：宿主回答「此刻能否投递」→ 被拒即视为此刻不宜打扰。
    fail-soft：读不到一律 False。
    """
    try:
        return not bool(slots.should_send(None, "scene_active"))
    except Exception:
        return False


def is_user_recently_active(slots, idle_seconds) -> bool:
    """用户最近活跃？should_send 被拒即视为活跃。fail-soft：缺省 False（不禁发）。"""
    try:
        return not bool(slots.should_send(None, f"active:{idle_seconds}"))
    except Exception:
        return False


def _hit(spec: dict, now: datetime) -> bool:
    if not spec:
        return False
    if "at" in spec:
        try:
            h, m = spec["at"].split(":", 1)
            return now.hour == int(h) and now.minute == int(m)
        except Exception:
            return False
    if "hour" in spec:
        try:
            return now.hour == int(spec["hour"])
        except Exception:
            return False
    return False


def _ctx(home, now, rng, slots, atom_id, group="日常", cfg=None) -> atoms.AtomContext:
    return atoms.AtomContext(now=now, atom_id=atom_id, group=group,
                             home=Path(home), rng=rng, slots=slots, cfg=cfg)


def _run_pool(atom_id, handler, home, now, rng, slots, cfg=None) -> int:
    out = atoms.call_handler({"id": atom_id, "handler": handler},
                             _ctx(home, now, rng, slots, atom_id, cfg=cfg))
    if out and out.get("content"):
        body = out["content"]
        body = render.truncate_utf8(body, 1800)
        print(body + "\n" + render.MIRROR_SESSION_MARKER)
    return 0


def main(argv=None, *, slots=None, now=None, rng=None, home=None) -> int:
    """时段路由 CLI：--cron 跑一次投递，其余打印帮助。返回退出码（无输出返回 0）。"""
    ap = argparse.ArgumentParser(prog="python -m greetings")
    ap.add_argument("--cron", action="store_true", help="运行一次定时投递")
    ap.add_argument("--update", action="store_true", help="喂料：跑 provider 更新池子与当日快照")
    ap.add_argument("--deliver", metavar="ATOM_ID", help="直投：按注册表投一个原子")
    ap.add_argument("--list-atoms", action="store_true", help="列出注册表原子（id/handler/on-off）")
    ap.add_argument("--now", metavar="ISO8601")
    ap.add_argument("--config", metavar="PATH")
    args = ap.parse_args(argv)

    if args.list_atoms:
        reg = atoms.load_registry(atoms.BUILTIN_REGISTRY, paths.registry_path())
        for a in reg:
            flag = "on" if a.get("enabled", True) else "off"
            print(f"{a.get('id')}  {a.get('handler')}  {flag}")
        return 0

    if args.update:
        from .providers import update as update_mod

        _home = Path(home) if home is not None else paths.greet_home()
        _slots = slots if slots is not None else slots_mod.default_slots(rng=rng)
        _now = now if now is not None else datetime.now()
        return update_mod.run(_home, pool.load_config(), slots=_slots, now=_now)

    if args.deliver:
        reg = atoms.load_registry(atoms.BUILTIN_REGISTRY, paths.registry_path())
        atom = next((a for a in reg if a.get("id") == args.deliver), None)
        if atom is None or not atom.get("enabled", True):
            return 0
        _home = Path(home) if home is not None else paths.greet_home()
        _rng = rng if rng is not None else random
        _slots = slots if slots is not None else slots_mod.default_slots(rng=rng)
        _now = now if now is not None else datetime.now()
        out = atoms.call_handler(atom, _ctx(_home, _now, _rng, _slots, atom.get("id")))
        if out and out.get("content"):
            print(render.truncate_utf8(out["content"], 1800) + "\n" + render.MIRROR_SESSION_MARKER)
        return 0

    if not args.cron:
        ap.print_help()
        return 0

    if args.now:
        try:
            now = datetime.fromisoformat(args.now)
        except Exception:
            now = now if now is not None else datetime.now()
    now = now if now is not None else datetime.now()
    home = Path(home) if home is not None else paths.greet_home()
    cfg = pool.load_config(args.config)
    rng = rng if rng is not None else random
    slots = slots if slots is not None else slots_mod.default_slots(rng=rng, chances=config.chances(cfg))
    delivery = config.delivery(cfg)

    # A段 (unguarded, first hit wins): health_check → morning → evening_todo → souljournal
    for atom_id in ["health_check", "morning", "evening_todo", "souljournal"]:
        spec = delivery.get(atom_id, {})
        if _hit(spec, now):
            reg = atoms.load_registry(atoms.BUILTIN_REGISTRY, paths.registry_path())
            atom = next((a for a in reg if a.get("id") == atom_id), None)
            if atom is None:
                continue
            return _run_pool(atom_id, atom.get("handler"), home, now, rng, slots, cfg=cfg)

    # Guarded block
    guard = cfg.get("activity_guard", {})
    guarded = True
    if guard.get("enabled", True):
        try:
            if is_user_recently_active(slots, guard.get("idle_seconds", 600)):
                guarded = False
        except Exception:
            guarded = False
    try:
        if scene_active(slots):
            guarded = False
    except Exception:
        pass

    if guarded:
        # info_pack at its hour
        info_spec = delivery.get("info_pack", {})
        if _hit(info_spec, now):
            out = cron_info_pack_greeting(cfg, slots=slots, pool_path=home / "references" / "pool.txt")
            if out:
                print(out)
                return 0
        # 池子问候：命中问候小时，或 9 点信息包无数据回落（保底不静默）
        greetings_spec = delivery.get("greetings", {})
        if _hit(info_spec, now) or now.hour in greetings_spec.get("hours", []):
            out = cron_pool_greeting(cfg, slots=slots, now=now, rng=rng,
                                     pool_path=home / "references" / "pool.txt",
                                     used_path=home / "cron" / "chitchat-used.json")
            if out:
                print(out)
                return 0

    # B段 (unguarded)
    reg = atoms.load_registry(atoms.BUILTIN_REGISTRY, paths.registry_path())
    for a in atoms.due_atoms(reg, now):
        aid = a.get("id")
        if aid in _DELIVERY_OWNED:
            continue
        return _run_pool(aid, a.get("handler"), home, now, rng, slots, cfg=cfg)

    return 0