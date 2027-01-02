"""腾讯云 ASR 模式（r1-asr: tx）下的本地 NLU 意图生成器。

参考 E:\\workspace\\r1-official-missing2\\test-jsons 的实测样本构造
cn.yunzhisheng.reminder / cn.yunzhisheng.alarm / cn.yunzhisheng.setting /
cn.yunzhisheng.setting.common 四类响应。

这些 JSON 返回给 r1-dummy 的 AIDefaultHandler#runAI 后，会按响应头 r1-sname
反序列化为 nluparser.scheme.NLU 并直接驱动音箱执行（闹钟/提醒/音量/设置）。
"""

import uuid
import datetime as _dt

SERVICE_REMINDER = "cn.yunzhisheng.reminder"
SERVICE_ALARM = "cn.yunzhisheng.alarm"
SERVICE_SETTING = "cn.yunzhisheng.setting"
SERVICE_SETTING_COMMON = "cn.yunzhisheng.setting.common"

# 固定 UTC+8 时区（不依赖 zoneinfo 数据，兼容 Pyodide Worker）
UTC8 = _dt.timezone(_dt.timedelta(hours=8))


def now_local() -> _dt.datetime:
    return _dt.datetime.now(UTC8)


def _base_response(service: str, code: str, match_type: str, intent: dict,
                   general: dict, text: str, normal_header: str = None,
                   task_name: str = "query") -> dict:
    """按 test-jsons 实测结构拼装完整 NLU 对象。"""
    semantic = {"intent": intent}
    if normal_header:
        semantic["normalHeader"] = normal_header
    asr_text = text + ("。" if not text.endswith("。") else "")
    resp = {
        "semantic": semantic,
        "code": code,
        "matchType": match_type,
        "originIntent": {"nluSlotInfos": []},
        "confidence": 0.99,
        "modelIntentClsScore": {},
        "history": service,
        "sessionId": uuid.uuid4().hex,
        "source": "nlu",
        "uniCarRet": {
            "result": {},
            "returnCode": 609,
            "message": "http post reuqest error",
        },
        "asr_recongize": asr_text,
        "rc": 0,
        "general": general,
        "returnCode": 0,
        "audioUrl": "http://127.0.0.1:18888/trafficRouter/r/txAsr",
        "retTag": "nlu",
        "service": service,
        "nluProcessTime": "100",
        "taskName": task_name,
        "text": text,
        "responseId": uuid.uuid4().hex,
    }
    resp["_r1_headers"] = {"r1-sname": service}
    return resp


def _format_cn_datetime(date_time: str) -> str:
    """'2027-01-02 11:18:54' -> '2027年1月2日11点18分54秒'。"""
    try:
        d = _dt.datetime.strptime(date_time, "%Y-%m-%d %H:%M:%S")
        return f"{d.year}年{d.month}月{d.day}日{d.hour}点{d.minute}分{d.second}秒"
    except Exception:
        return date_time


def build_reminder(content: str, date_time: str, topic: str = "REMIND",
                   repeat_type: str = "OFF", trigger_type: str = "TIME",
                   is_subscribe: bool = False) -> dict:
    """cn.yunzhisheng.reminder / REMINDER_SET（样本：一个小时后叫我起床.json）。"""
    try:
        d = _dt.datetime.strptime(date_time, "%Y-%m-%d %H:%M:%S")
    except Exception:
        d = now_local()
        date_time = d.strftime("%Y-%m-%d %H:%M:%S")
    date_str = d.strftime("%Y-%m-%d")
    time_str = d.strftime("%H:%M:%S")
    hint = f"我会在{_format_cn_datetime(date_time)}提醒您{content}。"
    intent = {
        "dateTime": date_time,
        "date": date_str,
        "uncertainIntent": "false",
        "repeatType": repeat_type,
        "isSubscribe": is_subscribe,
        "content": content,
        "topic": topic,
        "triggerType": trigger_type,
        "reminderTime": time_str,
        "time": time_str,
        "event": {"topic": topic, "content": content},
        "reminderDate": date_str,
        "isOrigin": True,
        "repeatDate": repeat_type,
    }
    general = {
        "actionAble": "true",
        "quitDialog": "true",
        "text": hint,
        "type": "T",
    }
    return _base_response(
        SERVICE_REMINDER, "REMINDER_SET", "ONLY_NEED_WILD_TEMPLATE",
        intent, general, f"提醒我{content}", normal_header=hint, task_name="query",
    )


def build_alarm_countdown(countdown_ms: int, time_expr: str = "") -> dict:
    """cn.yunzhisheng.alarm / ALARM_SET_TIMING（样本：倒计时10分钟.json）。"""
    now = now_local()
    target = now + _dt.timedelta(milliseconds=int(countdown_ms))
    minutes = round(int(countdown_ms) / 60000)
    expr = time_expr or f"{minutes}分钟后"
    hint = f"已为您设置{minutes}分钟的倒计时" if minutes else "已为您设置倒计时"
    intent = {
        "date": now.strftime("%Y-%m-%d"),
        "uncertainIntent": "false",
        "timeExpr": expr,
        "alarmTime": target.strftime("%H:%M:%S"),
        "time": target.strftime("%H:%M:%S"),
        "countDownTime": str(int(countdown_ms)),
        "alarmDate": target.strftime("%Y-%m-%d"),
        "isOrigin": True,
        "repeatDate": "OFF",
    }
    general = {
        "actionAble": "true",
        "quitDialog": "true",
        "text": hint,
        "type": "T",
    }
    return _base_response(
        SERVICE_ALARM, "ALARM_SET_TIMING", "ONLY_NEED_WORD_STRING_TEMPLATE",
        intent, general, f"倒计时{expr}", normal_header=hint, task_name="query_timing",
    )


def build_alarm_remove(scope: str = "ALL") -> dict:
    """cn.yunzhisheng.alarm / ALARM_REMOVE（样本：删除所有闹钟.json）。"""
    now = now_local()
    intent = {
        "uncertainIntent": "false",
        "baseTime": now.strftime("%Y-%m-%d %H:%M:%S"),
        "isOrigin": False,
        "repeatDate": scope or "ALL",
    }
    general = {
        "actionAble": "true",
        "quitDialog": "true",
        "text": "已为您删除闹钟",
        "type": "T",
    }
    return _base_response(
        SERVICE_ALARM, "ALARM_REMOVE", "ONLY_NEED_WORD_STRING_TEMPLATE",
        intent, general, "删除所有闹钟", task_name="query_stop_remove",
    )


def build_alarm_set(time_str: str, date_str: str = "", label: str = "",
                    repeat_date: str = "OFF") -> dict:
    """cn.yunzhisheng.alarm / ALARM_SET（普通设闹钟，ALARM_SET_TIMING 用于倒计时）。"""
    now = now_local()
    if not date_str:
        date_str = now.strftime("%Y-%m-%d")
    if len(time_str) == 5:
        time_str = time_str + ":00"
    intent = {
        "date": date_str,
        "time": time_str,
        "uncertainIntent": "false",
        "repeatDate": repeat_date or "OFF",
        "isOrigin": True,
    }
    if label:
        intent["label"] = label
    hint = f"我会在{_format_cn_datetime(date_str + ' ' + time_str)}提醒您{label or '起床'}。"
    general = {
        "actionAble": "true",
        "quitDialog": "true",
        "text": hint,
        "type": "T",
    }
    return _base_response(
        SERVICE_ALARM, "ALARM_SET", "ONLY_NEED_WORD_STRING_TEMPLATE",
        intent, general, f"设闹钟{time_str}", normal_header=hint, task_name="query",
    )


def build_setting(operation: dict, reply_text: str = "好的",
                  common: bool = False) -> dict:
    """cn.yunzhisheng.setting / setting.common / SETTING_EXEC。

    样本：停止、安静、打开睡眠模式、返回、连接无线网络、把音量调大/小一点、音量调到30%/5。
    """
    service = SERVICE_SETTING_COMMON if common else SERVICE_SETTING
    intent = {"operations": [operation]}
    if common:
        general = {"text": reply_text, "type": "T"}
    else:
        general = {
            "actionAble": "true",
            "quitDialog": "true",
            "text": reply_text,
            "type": "T",
        }
    return _base_response(
        service, "SETTING_EXEC", "ONLY_NEED_WORD_STRING_TEMPLATE",
        intent, general, reply_text, task_name="query",
    )
