"""Controller logic for the standalone IDE Control Deck Organ.

Optionally connects to an Antigravity hook plugin (set ``DECK_HOOKS_DIR`` to override)
and uses a local JSON mailbox for queued deck prompts.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional, Tuple


class _LocalMailbox:
    """Minimal standalone JSON mailbox (zero organs.autonomy dependency)."""
    def __init__(self, path=None):
        import json as _j
        self._j = _j
        self.path = Path(path) if path else Path(__file__).resolve().parents[2] / 'data' / 'mailbox.json'

    def _load(self):
        if self.path.is_file():
            try:
                return self._j.loads(self.path.read_text(encoding='utf-8'))
            except Exception:
                return []
        return []

    def list(self, states=(), target=''):
        rows = self._load()
        return [r for r in rows if (not states or r.get('state') in states) and (not target or r.get('target') == target)]

    def submit(self, prompt, origin='ui', target='guren_lagun'):
        import time as _t, uuid as _u
        rows = self._load()
        item = {'id': _u.uuid4().hex[:10], 'prompt': prompt, 'origin': origin, 'target': target, 'state': 'queued', 'ts': _t.time()}
        rows.append(item)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(self._j.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
        return item

Mailbox = _LocalMailbox


_DEFAULT_HOOKS_DIR = os.path.expanduser(r"~/.gemini/config/plugins/serious-assistant/hooks")
PLUGIN_HOOKS_DIR = Path(os.environ.get("DECK_HOOKS_DIR") or _DEFAULT_HOOKS_DIR)
if PLUGIN_HOOKS_DIR.is_dir() and str(PLUGIN_HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(PLUGIN_HOOKS_DIR))

try:
    import common as _agy_common
except Exception:
    class _FallbackCommon:
        @staticmethod
        def get_control_mode(): return {'preset': 'eco-agents', 'solo_lock': False, 'otk_max': False, 'gear': 2}
        @staticmethod
        def inspect_transcript_tail(_p): return {}
        @staticmethod
        def get_model_profile(_m): return {'max_context_tokens': 512000, 'warn_tokens': 180000, 'critical_tokens': 260000, 'red_tokens': 340000, 'subagent_hard_brake_tokens': 250000}
        @staticmethod
        def load_state(_n): return {}
    _agy_common = _FallbackCommon()  # type: ignore  # noqa: E402

GEAR_SPECS: Dict[int, Dict[str, Any]] = {
    1: {
        "gear": 1,
        "id": "cheap",
        "label": "ДЕШЁВЫЙ",
        "short": "ДЕШЁВ.",
        "color": "#34A853",
        "preset": "eco-agents",
        "solo_lock": False,
        "otk_max": False,
        "strict_flagship_coding_qa": False,
        "cortex_preset": "gemini_flash",
        "target": "L0_CPU + быстрая модель (бытовые ТГ-запросы, минимум токенов)",
    },
    2: {
        "gear": 2,
        "id": "norm",
        "label": "НОРМ",
        "short": "НОРМ",
        "color": "#38BDF8",
        "preset": "eco-agents",
        "solo_lock": False,
        "otk_max": False,
        "strict_flagship_coding_qa": False,
        "cortex_preset": "auto",
        "target": "Штатный рабочий режим eco-agents",
    },
    3: {
        "gear": 3,
        "id": "eco_plus",
        "label": "ЭКО+",
        "short": "ЭКО+",
        "color": "#A855F7",
        "preset": "eco-agents",
        "solo_lock": False,
        "otk_max": False,
        "strict_flagship_coding_qa": False,
        "cortex_preset": "nemotron_omni_free",
        "target": "Гибридная маршрутизация (экономия + бесплатный пул + offload)",
    },
    4: {
        "gear": 4,
        "id": "hybrid",
        "label": "ГИБРИД",
        "short": "ГИБРИД",
        "color": "#FBBC05",
        "preset": "smart-otk",
        "solo_lock": False,
        "otk_max": True,
        "strict_flagship_coding_qa": True,
        "cortex_preset": "nemotron_free",
        "target": "Гибридный режим: кодинг/наука/ОТК строго на старшей модели + L0_CPU + worker node (очередь=1)",
    },
    5: {
        "gear": 5,
        "id": "max",
        "label": "МАКС",
        "short": "МАКС",
        "color": "#2B7FFF",
        "preset": "full-max",
        "solo_lock": True,
        "otk_max": True,
        "strict_flagship_coding_qa": True,
        "cortex_preset": "nemotron_free",
        "target": "SOLO-MAX + ОТК-MAX (100% старшая модель думает сколько нужно и решает сама)",
    },
}

GEAR_ALIASES: Dict[str, int] = {
    "1": 1, "gear_1": 1, "gear-1": 1, "cheap": 1, "дешевый": 1, "дешёвый": 1,
    "2": 2, "gear_2": 2, "gear-2": 2, "norm": 2, "eco-agents": 2, "норм": 2,
    "3": 3, "gear_3": 3, "gear-3": 3, "eco_plus": 3, "eco-plus": 3, "эко+": 3,
    "4": 4, "gear_4": 4, "gear-4": 4, "hybrid": 4, "smart-otk": 4, "гибрид": 4,
    "5": 5, "gear_5": 5, "gear-5": 5, "max": 5, "overdrive": 5, "full-max": 5, "макс": 5,
}


def resolve_gear_spec(gear: Any) -> Optional[Dict[str, Any]]:
    if isinstance(gear, int) and gear in GEAR_SPECS:
        return GEAR_SPECS[gear]
    key = str(gear or "").strip().lower()
    if key in GEAR_ALIASES:
        return GEAR_SPECS[GEAR_ALIASES[key]]
    return None


PRESET_MULTI_COMMANDS: Dict[str, Tuple[str, str, str]] = {
    "turbo_banana": (
        "",
        "🍌 TURBO BANANA (Nano Banana)",
        "Запусти Nano Banana (image-generator): ",
    ),
    "autopilot": (
        "",
        "✈️ АВТОПИЛОТ (ROM + Новый чат)",
        "/compact-rom",
    ),
    "compact": (
        "",
        "🧹 /compact (ROM + сжатие)",
        "/compact",
    ),
    "boost": (
        "smart-otk",
        "🚀 /boost (Топ-агенты + ОТК)",
        "/boost",
    ),
    "plan": (
        "",
        "📋 /plan (Пошаговый план)",
        "/plan",
    ),
    "goal": (
        "",
        "🎯 /goal (До победного конца)",
        "/goal",
    ),
    "grill_me": (
        "",
        "🔥 /grill-me (Разбор развилок)",
        "/grill-me",
    ),
    "learn": (
        "",
        "🧠 /learn (Запомнить правило)",
        "/learn",
    ),
    "skill_engineering": (
        "otk-max",
        "🏗️ Скилл: Стройка ПТО",
        (
            "Переключи рабочий режим на скилл engineering + qa-auditor-critic: "
            "все расчёты объёмов, смет и спецификаций строго через L0_CPU Python-скрипт с проверкой форматов."
        ),
    ),
    "skill_analytics": (
        "otk-max",
        "🧬 Скилл: Аналитика / CV",
        (
            "Переключи рабочий режим на скилл analytics + qa-auditor-critic: "
            "исследования, CV/метрики и гранты с защитой приватности Zero-PII и проверкой логической цепи."
        ),
    ),
    "skill_dev": (
        "",
        "💻 Скилл: Dev / Host",
        (
            "Переключи рабочий режим на скилл dev-systems-fullstack: ведущий системный, fullstack и mobile-разработчик "
            "(open-source host, умный дом, Python/Electron/WebSocket/SQLite/Kotlin, обязательные реальные автотесты)."
        ),
    ),
    "skill_legal": (
        "otk-max",
        "⚖️ Скилл: Юрист / Контракты",
        (
            "Переключи рабочий режим на скилл legal-contracts: правовой аудит договоров, "
            "требований приватности (Zero-PII), претензий и обязательств."
        ),
    ),
    "skill_finance": (
        "",
        "💰 Скилл: Финансы / Маржа",
        (
            "Переключи рабочий режим на скилл finance-cashflow-analyst: расчёт кэшфлоу, долгов, маржинальности объектов, "
            "налогов и грантовых бюджетов строго через L0_CPU Python-скрипт."
        ),
    ),
    "skill_design": (
        "",
        "🎨 Скилл: Дизайн / UI",
        (
            "Переключи рабочий режим на скилл design-ui-visual: арт-дирекшн, UI/UX, пиксель-арт, афиши, "
            "презентации и визуальная приёмка рендера."
        ),
    ),
    "skill_hardware": (
        "",
        "⚡ Скилл: Щитки / CAD",
        (
            "Переключи рабочий режим на скилл hardware-electro-cad: электрощиты, расчёт нагрузок/ПУЭ, "
            "3D-печать/STL и электроника."
        ),
    ),
    "skill_brainstorm": (
        "",
        "💡 Скилл: Штурм / Стратег",
        (
            "Переключи рабочий режим на скилл brainstorm-strategist: продуктовый брейншторм, стыки проектов, "
            "выбор стратегии и тезисы для переговоров."
        ),
    ),
    "engineering_otk": (
        "otk-max",
        "🏗️ Инженерия: ОТК акта/сметы",
        (
            "Проведи двухступенчатый Flagship ОТК текущего инженерного документа строго на старшей модели: "
            "(1) пересчитай все объёмы, расценки, НДС и итоги L0_CPU Python-скриптом (0% расчётов в уме); "
            "(2) проверь точное соответствие требуемой форме отчётности и отсутствие расхождений; "
            "(3) осмотри рендер каждой страницы глазами через read_file и выдай вердикт ОТК."
        ),
    ),
    "analytics_otk": (
        "otk-max",
        "🧬 Аналитика / Грант: ОТК",
        (
            "Проведи двухступенчатый Flagship ОТК аналитических/грантовых материалов строго на старшей модели: "
            "(1) проверь логическую цепь (Проблема → Цель → Задачи → Мероприятия → Результаты → Бюджет) "
            "и пересчитай все статьи сметы L0_CPU Python-скриптом; "
            "(2) проверь целостность сметы, типографику и соблюдение Zero-PII; "
            "(3) осмотри рендер каждой страницы глазами через read_file и дай список правок."
        ),
    ),
    "blind_qa": (
        "full-max",
        "🔬 Слепой Аудитор (Blind QA)",
        (
            "Включи режим Слепого Аудитора (Blind Checker) в SOLO-MAX + ОТК-MAX на старшей модели: "
            "независимо перепроверь последние изменения, код или расчёты через реальные файлы на диске и L0_CPU Python-скрипт, "
            "найди любые противоречия (P ∧ ¬P), краевые ошибки, регрессии или риски утечки данных и выдай честный инженерный вердикт."
        ),
    ),
    "shturman": (
        "",
        "🧭 Штурман Pre-Flight",
        (
            "Стоп-кадр ШТУРМАН перед правками: зафиксируй в 3–4 строках цель, жёсткие инварианты (чего мы НЕ трогаем), "
            "развилки и план атомарных шагов с записью паспорта состояния в tmp/handoff.md. "
            "Не меняй рабочие файлы до моего подтверждения."
        ),
    ),
}


def _find_latest_antigravity_session() -> Tuple[str, str, int]:
    brain = Path(
        os.environ.get("AGY_BRAIN_DIR")
        or os.path.expanduser(r"~/.gemini/antigravity/brain")
    )
    if not brain.is_dir():
        return "", "", 0
    now = time.time()
    items = []
    for d in brain.iterdir():
        if not d.is_dir():
            continue
        tx = d / ".system_generated" / "logs" / "transcript.jsonl"
        try:
            if tx.is_file():
                items.append((tx.stat().st_mtime, d.name, tx))
        except OSError:
            continue
    items.sort(key=lambda x: x[0], reverse=True)
    main_id, main_tx, subs = "", "", 0
    for mtime, cid, tx in items[:20]:
        info = _agy_common.detect_subagent_info(str(tx))
        if info["is_subagent"]:
            if (now - mtime) <= 1200:
                subs += 1
        elif not main_tx:
            main_id, main_tx = cid, str(tx)
    if not main_tx and items:
        main_id, main_tx = items[0][1], str(items[0][2])
    return main_id, main_tx, subs


def _inspect_turn_idle(tx_path: str) -> Dict[str, Any]:
    """Read tail of transcript.jsonl to detect whether assistant finished turn and waits for user."""
    out: Dict[str, Any] = {
        "turn_idle": False,
        "last_step_index": 0,
        "last_mtime": 0.0,
        "idle_sec": 0.0,
    }
    if not tx_path:
        return out
    p = Path(tx_path)
    try:
        st = p.stat()
        mtime = float(st.st_mtime)
        idle_s = max(0.0, time.time() - mtime)
        out["last_mtime"] = mtime
        out["idle_sec"] = round(idle_s, 1)
        size = int(st.st_size)
        with p.open("rb") as fh:
            if size > 16384:
                fh.seek(size - 16384)
            tail = fh.read().decode("utf-8", errors="replace").splitlines()
        last_obj = None
        for ln in reversed(tail):
            s = ln.strip()
            if not s:
                continue
            try:
                last_obj = json.loads(s)
                break
            except Exception:
                continue
        if isinstance(last_obj, dict):
            out["last_step_index"] = int(last_obj.get("step_index") or 0)
            is_reply = (
                str(last_obj.get("type") or "") == "PLANNER_RESPONSE"
                and str(last_obj.get("status") or "") == "DONE"
                and not (last_obj.get("tool_calls") or [])
            )
            out["turn_idle"] = bool(is_reply and idle_s >= 4.0)
    except OSError:
        pass
    return out


def get_deck_status(mailbox_path: Optional[Path] = None) -> Dict[str, Any]:
    ctrl = _agy_common.get_control_mode()
    conv_id, tx_path, subs = _find_latest_antigravity_session()
    stats = _agy_common.inspect_transcript_tail(tx_path) if tx_path else {}
    turn_info = _inspect_turn_idle(tx_path) if tx_path else _inspect_turn_idle("")
    model = str(stats.get("active_model") or "gemini-4-carbon")
    prof = _agy_common.get_model_profile(model)
    tokens = int(stats.get("context_tokens") or 0)
    warn_tok = int(prof["warn_tokens"])
    crit_tok = int(prof["critical_tokens"])
    red_tok = int(prof["red_tokens"])
    zone = (
        "red" if tokens >= red_tok
        else "critical" if tokens >= crit_tok
        else "warn" if tokens >= warn_tok
        else "healthy"
    )
    tel_all = _agy_common.load_state("session_telemetry.json")
    tel = tel_all.get(conv_id) if isinstance(tel_all.get(conv_id), dict) else {}

    mb = Mailbox(mailbox_path)
    queued = len(mb.list(states=("queued",), target="guren_lagun"))
    working = len(mb.list(states=("working",), target="guren_lagun"))

    return {
        "ok": True,
        "mode": ctrl,
        "session": {
            "conversation_id": conv_id[:8] if conv_id else "—",
            "full_conversation_id": conv_id or "",
            "active_model": model,
            "max_context_tokens": int(prof.get("max_context_tokens", 512_000)),
            "context_tokens": tokens,
            "warn_tokens": warn_tok,
            "critical_tokens": crit_tok,
            "brake_tokens": int(prof["subagent_hard_brake_tokens"]),
            "red_tokens": red_tok,
            "zone": zone,
            "recent_subagents_20m": subs,
            "turn_idle": bool(turn_info["turn_idle"]),
            "last_step_index": int(turn_info["last_step_index"]),
            "last_mtime": float(turn_info["last_mtime"]),
            "idle_sec": float(turn_info["idle_sec"]),
        },
        "homeostat": {
            "nausea_errors": int(tel.get("consecutive_errors") or 0),
            "vestibular_misses": int(tel.get("vestibular_misses") or 0),
            "steps_since_rom": int(tel.get("steps_since_rom_write") or 0),
        },
        "mailbox": {"queued": queued, "working": working},
    }


def _apply_mode(
    preset: str = "",
    solo_lock: Optional[bool] = None,
    otk_max: Optional[bool] = None,
    allow_browser_in_solo: Optional[bool] = None,
    allow_image_gen_in_solo: Optional[bool] = None,
    gear: Any = None,
    source: str = "deck-organ",
) -> Dict[str, Any]:
    p = (preset or "").strip().lower()
    g_spec = resolve_gear_spec(gear) if gear is not None else None
    if g_spec is None and p in GEAR_ALIASES and p not in ("eco-agents", "smart-otk", "full-max"):
        g_spec = GEAR_SPECS[GEAR_ALIASES[p]]

    gear_num: Optional[int] = None
    gear_id: Optional[str] = None
    strict_flagship: Optional[bool] = None

    if g_spec is not None:
        solo_lock = bool(g_spec["solo_lock"])
        otk_max = bool(g_spec["otk_max"])
        gear_num = int(g_spec["gear"])
        gear_id = str(g_spec["id"])
        strict_flagship = bool(g_spec["strict_flagship_coding_qa"])
    elif p == "solo-max":
        solo_lock = True
        gear_num, gear_id, strict_flagship = 5, "max", True
    elif p == "otk-max":
        otk_max = True
        gear_num, gear_id, strict_flagship = 4, "hybrid", True
    elif p == "full-max":
        solo_lock, otk_max = True, True
        gear_num, gear_id, strict_flagship = 5, "max", True
    elif p == "smart-otk":
        solo_lock, otk_max = False, True
        gear_num, gear_id, strict_flagship = 4, "hybrid", True
    elif p == "eco-agents":
        solo_lock, otk_max = False, False
        gear_num, gear_id, strict_flagship = 2, "norm", False

    if any(
        v is not None
        for v in (solo_lock, otk_max, allow_browser_in_solo, allow_image_gen_in_solo, gear_num, strict_flagship)
    ):
        kwargs: Dict[str, Any] = {
            "solo_lock": solo_lock,
            "otk_max": otk_max,
            "allow_browser_in_solo": allow_browser_in_solo,
            "source": source,
        }
        try:
            return _agy_common.set_control_mode(
                allow_image_gen_in_solo=allow_image_gen_in_solo,
                gear=gear_num,
                gear_id=gear_id,
                strict_flagship_coding_qa=strict_flagship,
                **kwargs,
            )
        except TypeError:
            return _agy_common.set_control_mode(**kwargs)
    return _agy_common.get_control_mode()


def execute_deck_action(
    payload: Dict[str, Any],
    mailbox_path: Optional[Path] = None,
) -> Dict[str, Any]:
    action = str(payload.get("action") or "status").strip().lower()
    source = str(payload.get("source") or "deck-organ")

    if action == "status":
        return get_deck_status(mailbox_path=mailbox_path)

    if action == "set_gear":
        g_spec = resolve_gear_spec(payload.get("gear") or payload.get("gear_id") or payload.get("preset"))
        if g_spec is None:
            return {"ok": False, "action": action, "error": "invalid_gear"}
        _apply_mode(gear=g_spec["gear"], source=source)
        res = get_deck_status(mailbox_path=mailbox_path)
        res["action"] = "set_gear"
        res["gear_spec"] = dict(g_spec)
        return res

    if action == "set_mode":
        _apply_mode(
            preset=str(payload.get("preset") or ""),
            solo_lock=payload.get("solo_lock") if isinstance(payload.get("solo_lock"), bool) else None,
            otk_max=payload.get("otk_max") if isinstance(payload.get("otk_max"), bool) else None,
            allow_browser_in_solo=(
                payload.get("allow_browser_in_solo")
                if isinstance(payload.get("allow_browser_in_solo"), bool)
                else None
            ),
            allow_image_gen_in_solo=(
                payload.get("allow_image_gen_in_solo")
                if isinstance(payload.get("allow_image_gen_in_solo"), bool)
                else None
            ),
            gear=payload.get("gear"),
            source=source,
        )
        res = get_deck_status(mailbox_path=mailbox_path)
        res["action"] = "set_mode"
        return res

    if action == "unlock_banana":
        _apply_mode(allow_image_gen_in_solo=True, source=source)
        res = get_deck_status(mailbox_path=mailbox_path)
        res["action"] = "unlock_banana"
        return res

    if action == "compact_rom":
        conv_id, tx_path, _ = _find_latest_antigravity_session()
        out_path = str(payload.get("out_path") or "")
        cap = None
        if tx_path:
            cap = _agy_common.build_auto_compact_capsule(
                transcript_path=tx_path,
                workspace_paths=[],
                conv_id=conv_id or "session",
                out_path=out_path,
            )
        cleared = _agy_common.reset_homeostat_telemetry()
        res = get_deck_status(mailbox_path=mailbox_path)
        res["action"] = "compact_rom"
        res["capsule_path"] = str(cap) if cap else ""
        res["homeostat_cleared"] = cleared
        return res

    if action == "send_command":
        cmd_key = str(payload.get("command_key") or "").strip().lower()
        preset = str(payload.get("preset") or "").strip().lower()
        prompt = str(payload.get("prompt") or "").strip()
        label = cmd_key or "custom"
        if cmd_key in PRESET_MULTI_COMMANDS:
            def_preset, def_label, def_prompt = PRESET_MULTI_COMMANDS[cmd_key]
            preset = preset or def_preset
            label = def_label
            prompt = prompt or def_prompt
        if not prompt:
            return {"ok": False, "action": action, "error": "empty_prompt"}
        if cmd_key == "compact":
            conv_id, tx_path, _ = _find_latest_antigravity_session()
            if tx_path:
                _agy_common.build_auto_compact_capsule(
                    transcript_path=tx_path,
                    workspace_paths=[],
                    conv_id=conv_id or "session",
                )
            _agy_common.reset_homeostat_telemetry()
        if preset:
            _apply_mode(preset=preset, source=source)
        origin = str(payload.get("origin") or "ui")
        if origin not in ("ui", "cli", "plugin"):
            origin = "ui"
        task = Mailbox(mailbox_path).submit(prompt, origin=origin, target="guren_lagun")
        res = get_deck_status(mailbox_path=mailbox_path)
        res["action"] = "send_command"
        res["dispatched_task_id"] = task["id"]
        res["dispatched_label"] = label
        return res

    return {"ok": False, "action": action, "error": f"unknown_action:{action}"}


def sync_gear_with_cortex(
    gear: Any,
    *,
    source: str = "guren_lagun_deck",
    http_url: Optional[str] = None,
    ipc_token: Optional[str] = None,
    timeout_sec: float = 1.5,
    request_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Deliver K.I.T.T. gear change to working Cortex via EventBus HTTP->WS and await confirmation."""
    import urllib.error
    import urllib.request
    import uuid

    spec = resolve_gear_spec(gear)
    g = int(spec["gear"])
    req_id = (request_id or "").strip() or uuid.uuid4().hex[:12]
    base_url = (http_url or os.getenv("HOST_BUS_HTTP") or "").strip().rstrip("/")
    if not base_url:
        host = os.getenv("HOST_WS_HOST", "127.0.0.1").strip() or "127.0.0.1"
        port = os.getenv("HOST_HTTP_PORT", "8766").strip() or "8766"
        base_url = f"http://{host}:{port}"
    token = (ipc_token if ipc_token is not None else os.getenv("HOST_IPC_TOKEN", "")).strip()
    body = json.dumps(
        {"gear": g, "request_id": req_id, "source": source, "timeout_sec": float(timeout_sec)},
        ensure_ascii=False,
    ).encode("utf-8")
    headers = {"Content-Type": "application/json", "X-Deck-Organ": source}
    if token:
        headers["X-Deck-Token"] = token
    req = urllib.request.Request(f"{base_url}/cortex/set-model", data=body, headers=headers, method="POST")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=float(timeout_sec) + 0.8) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        ok = bool(data.get("confirmed")) and str(data.get("request_id") or "") == req_id
        return {
            "ok": ok,
            "selected_gear": g,
            "confirmed": ok,
            "timeout": False,
            "request_id": req_id,
            "confirmed_gear": data.get("gear"),
            "confirmed_preset": data.get("preset"),
            "confirmed_provider": data.get("provider"),
            "confirmed_model": data.get("model"),
        }
    except urllib.error.HTTPError as exc:
        err_txt = ""
        try:
            err_data = json.loads(exc.read().decode("utf-8", errors="replace"))
            err_txt = str(err_data.get("error") or f"http_{exc.code}")
        except Exception:
            err_txt = f"http_{exc.code}"
        return {
            "ok": False,
            "selected_gear": g,
            "confirmed": False,
            "timeout": exc.code == 504,
            "request_id": req_id,
            "confirmed_model": None,
            "error": err_txt,
        }
    except Exception as exc:
        return {
            "ok": False,
            "selected_gear": g,
            "confirmed": False,
            "timeout": True,
            "request_id": req_id,
            "confirmed_model": None,
            "error": str(exc),
        }
