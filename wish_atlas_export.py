"""Wish Atlas Export 3.0 RC — explicit local first-history bridge and offline conversion."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unicodedata as ud

VERSION = "3.0.0"
DEMO_UID = "999999999999999999"
SCENARIOS = ("success","empty","repeat","uid-mismatch","expired","unavailable","cancelled")
FORMAT = "wish-atlas-export-v1"
MAX_BYTES = 24 * 1024 * 1024
MAX_RECORDS = 100_000
MAX_ACCOUNTS = 64
POOLS = {"100", "200", "301", "302", "400", "500"}
TYPES = {
    "персонаж": "Персонажи", "персонажи": "Персонажи",
    "character": "Персонажи", "characters": "Персонажи",
    "оружие": "Оружие", "weapon": "Оружие", "weapons": "Оружие",
}
TIME_RE = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", re.ASCII)


class Problem(Exception):
    """Safe fixed diagnostic. Never include raw input in errors."""


class Cancelled(Problem):
    """Explicit acquisition cancellation."""


def decimal(value, label, limit):
    if type(value) is int:
        value = str(value)
    if not isinstance(value, str) or not re.fullmatch(r"[1-9][0-9]{0,%d}" % (limit-1), value, re.ASCII):
        raise Problem(label)
    return value


def account_uid(value):
    return decimal(value, "Не удалось подтвердить числовой UID профиля.", 18)


def pool(code):
    return "301" if code == "400" else code


def code(value):
    if type(value) is int:
        value = str(value)
    if not isinstance(value, str) or value not in POOLS:
        raise Problem("Неизвестный тип молитвы. Нужны записи Genshin Impact с поддерживаемыми кодами баннеров.")
    return value


def no_duplicate_keys(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise Problem("JSON содержит повторяющиеся поля, экспорт прекращён.")
        out[k] = v
    return out


def bad_constant(_):
    raise Problem("Некорректное числовое значение в JSON.")


def local_path(path):
    """Refuse UNC, remote devices, and symlink/junction paths before opening files."""
    path = Path(path).absolute()
    if os.name == "nt":
        if re.fullmatch(r"[A-Za-z]:",path.drive) is None:
            raise Problem("Выберите файл на локальном диске, не сетевой путь.")
        import ctypes
        get_drive_type = ctypes.windll.kernel32.GetDriveTypeW
        get_drive_type.argtypes = [ctypes.c_wchar_p]
        get_drive_type.restype = ctypes.c_uint
        if get_drive_type(path.anchor) not in (2,3,5,6):
            raise Problem("Сетевой или неподдерживаемый диск. Выберите локальный файл.")
        try:
            for component in (*reversed(path.parents),path):
                if component.is_symlink() or component.is_junction():
                    raise Problem("Ссылки и перенаправляемые папки не допускаются. Выберите обычный локальный файл.")
        except OSError:
            raise Problem("Не удалось подтвердить локальный путь.") from None
    return path


def load_document(path):
    try:
        path = local_path(path)
        with path.open("rb") as f:
            raw = f.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise Problem("Файл слишком большой (лимит 24 МиБ).")
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=no_duplicate_keys, parse_constant=bad_constant)
    except Problem:
        raise
    except (ValueError, UnicodeError, RecursionError, OSError):
        raise Problem("Не удалось прочитать UTF-8 JSON. Выберите локальный файл истории, не ссылку и не архив.") from None
    return data


def name(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 120:
        raise Problem("Не указано текстовое название предмета. Нужна полная история с названиями.")
    value = ud.normalize("NFC", value.strip())
    allowed = " -–—‑'’·.:(),[]（）"
    if not value or not any(ud.category(c).startswith("L") for c in value):
        raise Problem("Недопустимое название предмета.")
    if any(not (ud.category(c)[0] in "LMN" or c in allowed) for c in value):
        raise Problem("Недопустимые символы в названии предмета.")
    if re.search(r"(?:https?|authkey|token|password|secret)(?:[: .-]|$)", value, re.I) or re.search(r"[A-Za-z0-9]{33,}", value):
        raise Problem("Название похоже на служебное значение, а не на игровой предмет.")
    return value


def optional_lang(value):
    if not isinstance(value, str) or re.fullmatch(r"[A-Za-z]{2,3}(?:-[A-Za-z]{2,4})?", value) is None:
        raise Problem("Неверный код языка в истории.")
    return value.lower()


def optional_timezone(value):
    if type(value) is not int or not -12 <= value <= 14:
        raise Problem("Некорректное смещение часового пояса.")
    return value


def normalize_record(row, meta=None, declared_pool=None):
    meta = meta or {}
    if not isinstance(row, dict):
        raise Problem("Запись истории должна быть объектом JSON.")
    kind = row.get("item_type")
    if not isinstance(kind, str) or kind.strip().casefold() not in TYPES:
        raise Problem("В записи отсутствует тип предмета («Персонажи»/«Оружие»). Нужен полный (enriched) экспорт.")
    rarity = row.get("rank_type")
    rarity = str(rarity) if type(rarity) is int else rarity
    if not isinstance(rarity, str) or rarity not in {"3", "4", "5"}:
        raise Problem("В записи отсутствует редкость 3–5★. Нужен полный (enriched) экспорт.")
    gacha = code(row.get("gacha_type"))
    if declared_pool and pool(gacha) != pool(declared_pool):
        raise Problem("Тип записи не совпадает с указанным разделом молитв.")
    if "uigf_gacha_type" in row and pool(code(row["uigf_gacha_type"])) != pool(gacha):
        raise Problem("Цифровые коды баннеров противоречат друг другу.")
    stamp = row.get("time")
    if not isinstance(stamp, str) or TIME_RE.fullmatch(stamp) is None:
        raise Problem("Некорректное время записи. Ожидается YYYY-MM-DD HH:MM:SS.")
    try:
        dt.datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        raise Problem("Некорректная календарная дата.") from None
    clean = {
        "id": decimal(row.get("id"), "Запись без корректного числового ID.", 32),
        "gacha_type": gacha,
        "time": stamp,
        "name": name(row.get("name")),
        "item_type": TYPES[kind.strip().casefold()],
        "rank_type": rarity,
    }
    if "item_id" in row and row["item_id"] not in (None, ""):
        clean["item_id"] = decimal(row["item_id"], "Некорректный цифровой ID предмета.", 12)
    if "lang" in row or "lang" in meta:
        clean["lang"] = optional_lang(row.get("lang", meta.get("lang")))
    if "timezone" in row or "timezone" in meta:
        clean["timezone"] = optional_timezone(row.get("timezone", meta.get("timezone")))
    return clean


def profiles(document):
    """Build account groups using only whitelisted fields. No recovery, network or scans."""
    if not isinstance(document, dict):
        raise Problem("Файл должен быть объектом Atlas или UIGF JSON.")
    demo = document.get("demo", False)
    if type(demo) is not bool or (demo and document.get("format") != FORMAT):
        raise Problem("Неверная маркировка демонстрационного экспорта.")
    groups = {}
    seen = set()
    count = 0

    def block(rows, context, expected_pool=None, explicit_uid=None):
        nonlocal count
        if not isinstance(rows, list):
            raise Problem("Раздел истории должен содержать массив записей.")
        if not isinstance(context, dict):
            raise Problem("Некорректные метаданные истории.")
        uid = account_uid(explicit_uid) if explicit_uid is not None else None
        meta = {k: context[k] for k in ("lang", "timezone") if k in context}
        count += len(rows)
        if count > MAX_RECORDS:
            raise Problem("Слишком много записей истории (лимит 100 000).")
        for row in rows:
            if not isinstance(row, dict):
                raise Problem("Запись истории должна быть объектом JSON.")
            row_uid = account_uid(row["uid"]) if "uid" in row else uid
            if not row_uid:
                raise Problem("Не указан UID профиля; невозможно исключить смешивание аккаунтов.")
            if uid and row_uid != uid:
                raise Problem("В одном профиле обнаружены записи разных UID; экспорт прекращён.")
            if (row_uid == DEMO_UID) != demo:
                raise Problem("Демонстрационный профиль требует отдельной маркировки demo:true.")
            record = normalize_record(row, meta, expected_pool)
            if row_uid not in groups:
                if len(groups) >= MAX_ACCOUNTS:
                    raise Problem("Слишком много профилей в JSON.")
                groups[row_uid] = {}
            key = (pool(record["gacha_type"]), record["id"])
            prior = groups[row_uid].get(key)
            if prior:
                if prior != record:
                    raise Problem("Одинаковый ID молитвы с разными данными; экспорт прекращён.")
            else:
                groups[row_uid][key] = record

    if "format" in document:
        if document.get("format") != FORMAT or type(document.get("version")) is not int or document["version"] != 1:
            raise Problem("Неизвестная версия обменного формата Atlas.")
        if "uid" not in document or "records" not in document:
            raise Problem("В обменном файле отсутствуют UID или записи.")
        block(document["records"], {}, explicit_uid=account_uid(document["uid"]))
    elif "hk4e" in document:
        sections = document["hk4e"]
        if not isinstance(sections, list) or not sections or len(sections) > MAX_ACCOUNTS:
            raise Problem("В UIGF v4 нет допустимого массива профилей Genshin Impact.")
        for section in sections:
            if not isinstance(section, dict):
                raise Problem("Некорректный профиль UIGF.")
            uid = account_uid(section.get("uid"))
            if uid in seen:
                raise Problem("UID повторён в нескольких профилях UIGF.")
            seen.add(uid)
            block(section.get("list"), section, explicit_uid=uid)
    elif "wishes" in document:
        info = document.get("info", {})
        if not isinstance(info, dict):
            raise Problem("Некорректные метаданные Atlas.")
        uid = document.get("uid", info.get("uid"))
        meta = dict(info)
        meta.update({k: document[k] for k in ("lang", "timezone") if k in document})
        block(document["wishes"], meta, "301", uid)
        banners = document.get("banners", {})
        if not isinstance(banners, dict):
            raise Problem("Некорректный раздел дополнительных баннеров Atlas.")
        for banner, rows in banners.items():
            block(rows, meta, code(banner), uid)
        if len(groups) > 1:
            raise Problem("В исходной истории Atlas смешаны разные UID.")
    elif "list" in document:
        info = document.get("info", {})
        if not isinstance(info, dict):
            raise Problem("Некорректные метаданные UIGF.")
        block(document["list"], info, explicit_uid=info.get("uid", document.get("uid")))
    else:
        raise Problem("История не распознана. Поддерживаются Atlas history, полный UIGF, Atlas Export v1.")

    if not groups:
        raise Problem("В файле нет записей истории Genshin Impact.")
    result = {}
    for uid, unique in sorted(groups.items()):
        records = sorted(unique.values(), key=lambda r: (int(r["id"]), pool(r["gacha_type"])))
        last = {}
        for rec in records:
            key = pool(rec["gacha_type"])
            if key in last and rec["time"] < last[key]:
                raise Problem("Времена внутри одного баннера противоречат порядку ID. История требует исправления.")
            last[key] = rec["time"]
        result[uid] = {"format": FORMAT, "version": 1, "uid": uid, "records": records}
        if demo:
            result[uid]["demo"] = True
    return result


def serialized(bundle):
    return json.dumps(bundle, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def save_new(source, destination, text):
    if destination.suffix.casefold() != ".json":
        raise Problem("Укажите имя нового файла с расширением .json.")
    try:
        destination = local_path(destination)
        if source is not None and local_path(source).resolve() == destination.resolve():
            raise Problem("Нельзя перезаписывать исходную историю.")
        with destination.open("x", encoding="utf-8", newline="\n") as f:
            f.write(text)
    except Problem:
        raise
    except FileExistsError:
        raise Problem("Такой файл уже существует. Выберите новое имя, чтобы сохранить исходные данные.") from None
    except OSError:
        raise Problem("Не удалось записать новый JSON. Проверьте папку и свободное место.") from None


def selected_bundle(accounts, uid=None):
    if uid is not None and uid not in accounts:
        raise Problem("Указанного профиля в файле нет.")
    if uid is None and len(accounts) != 1:
        raise Problem("Нужно явно выбрать один профиль; при нескольких используйте окно программы или параметр --uid.")
    return accounts[uid] if uid is not None else next(iter(accounts.values()))


def masked(uid):
    return ("•" * max(1, len(uid)-3)) + uid[-3:] if len(uid)>3 else "•••"



class DemoProvider:
    """Deterministic, entirely offline fictitious data. No game client or account."""
    def __init__(self, scenario="success"):
        if scenario not in SCENARIOS:
            raise Problem("Неизвестный сценарий симуляции.")
        self.scenario = scenario
        self.calls = 0
        self.uid = DEMO_UID

    @staticmethod
    def record(suffix, banner, stamp, item, kind, rarity):
        return {"uid":DEMO_UID,"id":f"910000000000000000{suffix}","gacha_type":banner,
                "time":stamp,"name":item,"item_type":kind,"rank_type":rarity,
                "demo_meta":{"irrelevant":"SYNTHETIC_NEVER_EXPORT"}}

    def fetch_page(self, banner, cursor):
        self.calls += 1
        if self.calls == 2 and self.scenario == "expired":
            raise Problem("Демо: имитация истёкшей сессии. Ничего не сохранено.")
        if self.calls == 2 and self.scenario == "unavailable":
            raise Problem("Демо: имитация недоступного сервиса. Ничего не сохранено.")
        if self.scenario == "empty":
            return []
        a = self.record(1,"301","2026-12-01 10:00:00","Кадзуха","Персонажи","5")
        b = self.record(2,"400","2026-12-01 11:00:00","Дилюк","Персонажи","5")
        c = self.record(3,"301","2026-12-01 12:00:00","Мона","Персонажи","5")
        d = self.record(4,"302","2026-12-02 10:00:00","Клятва свободы","Оружие","5")
        if banner == "301":
            if cursor is None or self.scenario == "repeat":
                return [c,b]
            if cursor == b["id"]:
                if self.scenario == "uid-mismatch":
                    return [b,dict(a,uid="888888888888888888")]
                return [b,a]  # intentional overlap, ordinary exact deduplication
            if cursor == a["id"]:
                return []
        elif banner == "302":
            return [d] if cursor is None else []
        return []


def acquire_demo(provider, should_cancel=lambda:False, *, progress=lambda count:None):
    """Atomic in-memory collection from an injected fixture. No network or disk writes."""
    unique = {}
    for banner in ("301","302","200","500","100"):
        cursor = None
        for _ in range(256):
            if should_cancel():
                raise Cancelled("Демо: операция отменена. Ничего не сохранено.")
            try:
                rows = provider.fetch_page(banner,cursor)
            except Problem:
                raise
            except Exception:
                raise Problem("Демо: провайдер недоступен. Ничего не сохранено.") from None
            if should_cancel():
                raise Cancelled("Демо: операция отменена. Ничего не сохранено.")
            if not isinstance(rows,list) or len(rows)>1000:
                raise Problem("Демо: некорректный ответ страницы.")
            if not rows:
                break
            prev_on_page = None
            for raw in rows:
                if not isinstance(raw,dict) or raw.get("uid") != DEMO_UID:
                    raise Problem("Демо: UID изменился. Смешивание профилей заблокировано.")
                clean = normalize_record(raw, {}, banner)
                current = int(clean["id"])
                if prev_on_page is not None and current>prev_on_page:
                    raise Problem("Демо: нарушен обратный порядок страниц.")
                prev_on_page = current
                key = (pool(clean["gacha_type"]),clean["id"])
                if key in unique and unique[key] != clean:
                    raise Problem("Демо: конфликт повторяющейся записи.")
                unique[key] = clean
                if len(unique)>MAX_RECORDS:
                    raise Problem("Демо: слишком много записей.")
            next_cursor = str(prev_on_page)
            if cursor is not None and int(next_cursor)>=int(cursor):
                raise Problem("Демо: страница повторилась, чтение остановлено.")
            cursor = next_cursor
            progress(len(unique))
        else:
            raise Problem("Демо: превышен предел страниц.")
    if should_cancel():
        raise Cancelled("Демо: операция отменена. Ничего не сохранено.")
    result = {"format":FORMAT,"version":1,"uid":DEMO_UID,"demo":True,
              "records":list(unique.values())}
    # Re-run the identical production-converter allowlist/rank/ordering validation.
    if not unique:
        raise Problem("Демо: история пуста. Новый файл не создан.")
    return selected_bundle(profiles(result))


def simulate(scenario):
    p = DemoProvider(scenario)
    return acquire_demo(p, lambda:scenario=="cancelled" and p.calls>0)


def launch_external_atlas(chosen_path, confirm, runner=subprocess.Popen):
    """User explicitly chooses and confirms an already trusted old app. No scraping or arguments."""
    path = Path(chosen_path)
    if not path.is_absolute() or path.name.casefold() not in ("wishatlas.exe","wishatlas-update.exe"):
        raise Problem("Выберите существующий доверенный локальный WishAtlas.exe или WishAtlas-update.exe.")
    path = local_path(path)
    if not path.is_file():
        raise Problem("Выберите существующий доверенный локальный WishAtlas.exe или WishAtlas-update.exe.")
    if not confirm(str(path)):
        return False
    try:
        runner([str(path)], cwd=str(path.parent), shell=False)
    except Exception:
        raise Problem("Не удалось открыть выбранное приложение. Откройте его вручную.") from None
    return True



def expected_previous_output(local_app_data=None):
    """Exactly the output declared by the pre-existing portable Atlas source.
    This only constructs a pathname. It never probes, scans, reads or opens it.
    """
    root = local_app_data if local_app_data is not None else os.environ.get("LOCALAPPDATA")
    if not root:
        raise Problem("Путь прежнего Atlas неизвестен. Выберите его сохранённый JSON вручную.")
    path = Path(root)
    if not path.is_absolute():
        raise Problem("Путь прежнего Atlas не является абсолютным. Выберите JSON вручную.")
    return path / "WishAtlas" / "wish_history.json"


def read_previous_export(chosen, confirm, reader=load_document):
    """Read precisely one explicitly confirmed previous native Atlas result file.
    No game request, no automatic discovery, no extraction of authorization.
    """
    path = Path(chosen)
    if not path.is_absolute() or path.name.casefold() != "wish_history.json":
        raise Problem("Выберите конкретный локальный wish_history.json прежнего Atlas.")
    # Informed consent happens before even confirming whether the file exists.
    if not confirm(str(path)):
        raise Cancelled("Чтение журнала не началось.")
    path = local_path(path)
    if not path.is_file():
        raise Problem("По выбранному адресу результирующего JSON пока нет. Сначала завершите обычное обновление в своём прежнем Atlas; либо выберите другой готовый файл.")
    try:
        data = reader(path)
    except Problem:
        raise
    except Exception:
        raise Problem("Не удалось прочитать выбранный результат прежнего Atlas.") from None
    if not isinstance(data,dict) or not isinstance(data.get("wishes"),list):
        raise Problem("Файл не похож на сохранённый результат прежнего Atlas. Для другого полного JSON используйте обычный импорт.")
    if data["wishes"] == [] and (not data.get("banners") or isinstance(data.get("banners"),dict) and all(v==[] for v in data["banners"].values())):
        raise Problem("Прежний журнал существует, но в нём нет сохранённых молитв. Это не подтверждает ошибку игры; проверьте завершение обновления и выбранный аккаунт в прежнем приложении.")
    result = profiles(data)
    if any(v.get("demo") for v in result.values()):
        raise Problem("Это демонстрационные данные, а не реальный результат прежнего Atlas.")
    return result, path


def self_test():
    row = {"id":"12345678901234567890", "uid":"123456789", "gacha_type":"400", "time":"2026-12-01 10:30:00", "name":"Тестовая молитва", "item_type":"Character", "rank_type":5, "authkey":"NEVER_RETURN", "extra":{"token":"NEVER_RETURN"}}
    one = {"wishes":[row], "banners":{}, "test_secret":"NEVER_RETURN"}
    p = profiles(one)
    bundle = selected_bundle(p)
    assert bundle["uid"] == "123456789"
    assert bundle["records"][0]["item_type"] == "Персонажи"
    assert bundle["records"][0]["id"] == row["id"]
    assert "NEVER_RETURN" not in serialized(bundle)
    assert profiles(bundle) == p
    accounts = profiles({"hk4e":[{"uid":"123456789","list":[row]}, {"uid":"987654321","list":[dict(row, uid="987654321")]}], "hkrpg":[{"ignore":"NEVER_RETURN"}]})
    assert len(accounts) == 2
    try:
        selected_bundle(accounts)
    except Problem:
        pass
    else:
        raise AssertionError("Multiple profiles accepted without selection")
    return 0


def gui():
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox

    root = tk.Tk()
    root.title("Wish Atlas Export")
    root.minsize(690, 700)
    root.configure(bg="#142321")
    root.columnconfigure(0, weight=1)
    root.rowconfigure(0, weight=1)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("TButton", font=("Segoe UI", 11), padding=(12, 11))
    style.configure("Primary.TButton", background="#b89b63", foreground="#17201d")
    style.map("Primary.TButton", background=[("active","#d5b677")])
    style.configure("TCombobox", padding=(6,6))
    container = tk.Frame(root, bg="#142321", padx=28, pady=26)
    container.grid(sticky="nsew")
    container.columnconfigure(0, weight=1)
    def label(text, size=11, color="#dfe0d0", bold=False, wrap=575):
        return tk.Label(container, text=text, fg=color, bg="#142321", font=("Segoe UI",size,"bold" if bold else "normal"), anchor="w", justify="left", wraplength=wrap)
    label("WISH ATLAS   /   ОФЛАЙН-ЭКСПОРТ",10,"#d9ba80",True).grid(row=0,column=0,sticky="ew")
    label("Перенос истории молитв",25,"#f2e2bd",True).grid(row=1,column=0,sticky="ew",pady=(7,9))
    label("Если история ещё не сохранена: откройте свой прежний доверенный Atlas, выполните обновление в его обычном интерфейсе и затем прочитайте созданный журнал. Новая утилита не подключается к игре.",11).grid(row=2,column=0,sticky="ew",pady=(0,18))
    source = None
    accounts = {}
    keys = []
    status = tk.StringVar(value="История не выбрана.")
    choice = tk.StringVar()
    status_label = label("",10,"#b5cbc0")
    status_label.configure(textvariable=status)
    status_label.grid(row=7,column=0,sticky="ew",pady=(7,14))
    profile_label = label("2. Профиль для экспорта",11,"#e3d0ab",True)
    profile_label.grid(row=8,column=0,sticky="ew",pady=(3,4))
    choose = ttk.Combobox(container, state="disabled", textvariable=choice, values=())
    choose.grid(row=9,column=0,sticky="ew")
    actions = tk.Frame(container,bg="#142321")
    actions.grid(row=11,column=0,sticky="ew",pady=(15,6))
    actions.columnconfigure((0,1),weight=1)
    def active_bundle():
        nonlocal source
        index = choose.current()
        if not 0 <= index < len(keys):
            raise Problem("Выберите профиль.")
        return selected_bundle(accounts, keys[index])

    def on_profile(_=None):
        try:
            data = active_bundle()
        except Problem:
            count_text.set("Выберите один профиль.")
            save_button.state(["disabled"])
            copy_button.state(["disabled"])
            return
        prefix = "ДЕМО · вымышленные записи: " if data.get("demo") else "Реальные записи: "
        dates = [r["time"] for r in data["records"]]
        period = f" · {min(dates)[:10]} — {max(dates)[:10]}" if dates else ""
        count_text.set(prefix + f"{len(data['records']):,}".replace(",", " ") + period + ". UID и история войдут в локальный JSON.")
        save_button.state(["!disabled"])
        copy_button.state(["!disabled"])

    def present_accounts(result, path_obj=None):
        nonlocal source, accounts, keys
        source, accounts, keys = path_obj, result, list(result)
        choose.configure(values=tuple(("ДЕМО" if accounts[uid].get("demo") else f"Профиль {i+1}") + f" · UID {masked(uid)} · {len(accounts[uid]['records'])} записей" for i, uid in enumerate(keys)),state="readonly")
        if len(keys) == 1:
            choose.current(0)
        else:
            choice.set("Выберите один аккаунт явно")
        on_profile()

    def open_file():
        path = filedialog.askopenfilename(title="Выбрать существующую историю молитв",filetypes=[("JSON история","*.json")])
        if not path:
            return
        try:
            path_obj = Path(path)
            if path_obj.suffix.lower() != ".json":
                raise Problem("Выберите файл JSON.")
            result = profiles(load_document(path_obj))
        except Problem as exc:
            messagebox.showwarning("Импорт не завершён",str(exc))
            return
        present_accounts(result,path_obj)
        if any(x.get("demo") for x in result.values()):
            status.set("ДЕМО · приняты вымышленные записи. Не смешивайте их с реальным архивом.")
        else:
            status.set("Файл прочитан. Посторонние поля удалены. Оригинал не изменён.")

    def demo():
        if not messagebox.askyesno("Офлайн-симуляция первого импорта","Использовать встроенные вымышленные страницы (без аккаунта, игры и интернета)? Результат будет помечен как ДЕМО и не является вашей историей."):
            return
        try:
            data = simulate("success")
        except Problem as exc:
            messagebox.showwarning("Симуляция не завершена",str(exc))
            return
        present_accounts({data["uid"]:data})
        status.set("ДЕМО · 2 страницы + повтор записи проверены. Ни одного запроса к игре. Экспорт помечен demo:true.")

    def bridge():
        path=filedialog.askopenfilename(title="Выберите свой прежний доверенный WishAtlas.exe",filetypes=[("Локальный Atlas EXE","*.exe")])
        if not path:
            return
        def confirm(exact):
            return messagebox.askyesno("Открыть внешнее приложение?",
                "Будет открыта выбранная вами прежняя программа:\n\n"+exact+
                "\n\nОткрывайте только собственный доверенный Atlas. Это внешнее приложение: оно может использовать собственный механизм получения истории, а способность начать сбор с нуля не подтверждена. Открыть его интерфейс?")
        try:
            if launch_external_atlas(path,confirm):
                status.set("Прежний Atlas открыт по вашему выбору. Обновите историю в нём, дождитесь окончания и нажмите «Прочитать журнал прежнего Atlas».")
        except Problem as exc:
            messagebox.showwarning("Прежний Atlas не открыт",str(exc))


    def previous_result():
        try:
            path = expected_previous_output()
        except Problem as exc:
            messagebox.showwarning("Укажите журнал",str(exc))
            return
        def confirm(exact):
            return messagebox.askyesno("Прочитать сохранённый результат?",
                "Будет прочитан только этот один локальный файл:\n\n"+exact+
                "\n\nОн может содержать UID и историю молитв. Чтение только по вашему подтверждению; в исходный файл ничего не запишется. Вы сами завершили обновление в прежнем доверенном Atlas? Прочитать готовый результат?")
        try:
            result, exact_path = read_previous_export(path,confirm)
        except Cancelled:
            return
        except Problem as exc:
            messagebox.showwarning("Результат ещё не импортирован",str(exc))
            return
        present_accounts(result,exact_path)
        status.set("Результат прежнего Atlas прочитан. Проверьте выбранный UID/период и сохраните новый локальный JSON или скопируйте его.")

    def save():
        try:
            bundle = active_bundle()
            target = filedialog.asksaveasfilename(title="Сохранить новый Atlas Export",initialfile="wish-atlas-demo.json" if bundle.get("demo") else "wish-atlas-export.json",defaultextension=".json",filetypes=[("JSON","*.json")])
            if not target:
                return
            save_new(source, Path(target), serialized(bundle))
            messagebox.showinfo("Готово","Помеченный ДЕМО JSON сохранён только для проверки." if bundle.get("demo") else "JSON сохранён. Выберите этот файл в разделе импорта Atlas.")
        except Problem as exc:
            messagebox.showwarning("Экспорт не завершён",str(exc))
        except Exception:
            messagebox.showwarning("Экспорт не завершён","Не удалось сохранить JSON.")

    def copy():
        try:
            bundle = active_bundle()
            if not messagebox.askyesno("Копирование истории","В буфер обмена попадут вымышленные данные ДЕМО." if bundle.get("demo") else "В буфер обмена попадут ваш UID и история молитв. Скопировать для вставки в Atlas?"):
                return
            root.clipboard_clear()
            root.clipboard_append(serialized(bundle))
            root.update()
            status.set("ДЕМО скопировано: только тест импорта." if bundle.get("demo") else "Скопировано. Вставьте текст в импорт Atlas.")
        except Problem as exc:
            messagebox.showwarning("Экспорт не завершён",str(exc))
        except Exception:
            messagebox.showwarning("Экспорт не завершён","Буфер обмена недоступен.")

    ttk.Button(container,style="Primary.TButton",text="Выбрать готовый локальный JSON",command=open_file).grid(row=3,column=0,sticky="ew",pady=(0,5))
    ttk.Button(container,text="Открыть прежний локальный Atlas…",command=bridge).grid(row=4,column=0,sticky="ew",pady=(0,5))
    ttk.Button(container,text="Прочитать журнал прежнего Atlas",command=previous_result).grid(row=5,column=0,sticky="ew",pady=(0,5))
    ttk.Button(container,text="Симуляция первой истории (ДЕМО)",command=demo).grid(row=6,column=0,sticky="ew")
    count_text = tk.StringVar(value="После выбора файла здесь будет число записей.")
    count_label = label("",10,"#e5e0cc")
    count_label.configure(textvariable=count_text)
    count_label.grid(row=10,column=0,sticky="ew",pady=(9,0))
    choose.bind("<<ComboboxSelected>>",on_profile)
    save_button=ttk.Button(actions,text="Сохранить новый JSON",command=save)
    save_button.grid(row=0,column=0,sticky="ew",padx=(0,5));save_button.state(["disabled"])
    copy_button=ttk.Button(actions,text="Скопировать JSON",command=copy)
    copy_button.grid(row=0,column=1,sticky="ew",padx=(5,0));copy_button.state(["disabled"])
    label("Нет прежнего доверенного экспортёра? Прямое получение истории из игры здесь недоступно. Используйте уже полученный полный JSON или официальный запрос своих данных. ДЕМО — только вымышленные данные. Прежнее приложение запускается по отдельному согласию.",10,"#97aa9e").grid(row=12,column=0,sticky="ew",pady=(9,0))
    root.mainloop()
    return 0


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        try:
            return gui()
        except Exception:
            return 2
    parser = argparse.ArgumentParser(description="Offline helper: explicit local JSON to a new sanitized file.", add_help=False, exit_on_error=False)
    parser.add_argument("--input")
    parser.add_argument("--output")
    parser.add_argument("--uid")
    parser.add_argument("--simulate")
    parser.add_argument("--previous-file")
    parser.add_argument("--consent-previous-export",action="store_true")
    parser.add_argument("--self-test",action="store_true")
    try:
        opt, extra = parser.parse_known_args(args)
        if extra:
            raise Problem("Нет такого параметра.")
        if opt.self_test and not any((opt.input,opt.output,opt.uid,opt.simulate,opt.previous_file,opt.consent_previous_export)):
            assert self_test() == 0
            b = simulate("success")
            assert b["demo"] and len(b["records"]) == 4 and "SYNTHETIC_NEVER_EXPORT" not in serialized(b)
            assert selected_bundle(profiles(b)) == b
            for scenario in SCENARIOS[1:]:
                try: simulate(scenario)
                except Problem: pass
                else: raise AssertionError("Unexpected success")
            return 0
        if opt.simulate is not None:
            if opt.input or opt.uid or opt.self_test or opt.previous_file or opt.consent_previous_export or not opt.output:
                raise Problem("Для --simulate требуется только --output.")
            bundle = simulate(opt.simulate)
            save_new(None, Path(opt.output), serialized(bundle))
            return 0
        if opt.previous_file is not None:
            if not opt.consent_previous_export or opt.input or opt.self_test or not opt.output:
                raise Problem("Для результата прежнего Atlas нужен явно выбранный --previous-file, --output и --consent-previous-export.")
            accounts, exact_source = read_previous_export(opt.previous_file,lambda _exact:True)
            bundle = selected_bundle(accounts, account_uid(opt.uid) if opt.uid else None)
            save_new(exact_source,Path(opt.output),serialized(bundle))
            return 0
        if not opt.input or not opt.output or opt.self_test or opt.consent_previous_export:
            raise Problem("Требуются --input и --output.")
        src, dst = Path(opt.input), Path(opt.output)
        if src.suffix.lower() != ".json":
            raise Problem("Источник должен быть файлом JSON.")
        bundle = selected_bundle(profiles(load_document(src)), account_uid(opt.uid) if opt.uid else None)
        save_new(src, dst, serialized(bundle))
        return 0
    except Cancelled:
        return 3
    except (Problem, ValueError, argparse.ArgumentError) as exc:
        if isinstance(exc, Problem) and sys.stderr:
            sys.stderr.write(str(exc) + "\n")
        return 2
    except Exception:
        return 1


if __name__ == "__main__":
    sys.exit(main())
