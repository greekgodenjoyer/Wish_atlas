<p align="center">
  <img src="docs/banner.svg" alt="Wish Atlas Export — offline wish history helper" width="820">
</p>

<div align="center">

**Windows x64 · 3.0.0 RC · локальный экспорт JSON**

[⬇ Скачать WishAtlasExport.exe](https://raw.githubusercontent.com/greekgodenjoyer/Wish_atlas/18a66ce895235550fb870b86c4ff72bfddd736d5/WishAtlasExport.exe)
&nbsp; · &nbsp; [SHA-256](https://raw.githubusercontent.com/greekgodenjoyer/Wish_atlas/18a66ce895235550fb870b86c4ff72bfddd736d5/SHA256SUMS.txt)
&nbsp; · &nbsp; [Манифест](https://raw.githubusercontent.com/greekgodenjoyer/Wish_atlas/18a66ce895235550fb870b86c4ff72bfddd736d5/release-manifest.json)
&nbsp; · &nbsp; [Лицензии зависимостей](https://raw.githubusercontent.com/greekgodenjoyer/Wish_atlas/18a66ce895235550fb870b86c4ff72bfddd736d5/THIRD_PARTY_NOTICES.zip)

</div>

## Что это

Wish Atlas Export — отдельная утилита для подготовки истории молитв к импорту в Wish Atlas. Исходники, синтетические тесты, рецепт сборки и контрольные суммы доступны для проверки.

| Возможность | Статус |
| --- | --- |
| Преобразовать выбранный локальный Atlas / UIGF JSON | ✅ Проверено |
| Сохранить новый нормализованный файл; не перезаписывать исходный | ✅ Проверено |
| Учебный офлайн-экспорт с отметкой synthetic | ✅ Проверено |
| Передать управление ранее установленному доверенному Atlas, затем импортировать его локальный результат с отдельным согласием | 🧪 Экспериментально |
| Самостоятельно получить реальные молитвы из чистого игрового профиля | **Не реализовано / не подтверждено** |

В этом репозитории **нет** сайта Wish Atlas, игр, старого приложения, пользовательских историй, токенов или данных авторизации.

## Загрузка

| Файл | Размер |
| --- | ---: |
| [WishAtlasExport.exe](https://raw.githubusercontent.com/greekgodenjoyer/Wish_atlas/18a66ce895235550fb870b86c4ff72bfddd736d5/WishAtlasExport.exe) | 11,576,345 байт |
| [THIRD_PARTY_NOTICES.zip](https://raw.githubusercontent.com/greekgodenjoyer/Wish_atlas/18a66ce895235550fb870b86c4ff72bfddd736d5/THIRD_PARTY_NOTICES.zip) | 50,931 байт |
| [release-manifest.json](https://raw.githubusercontent.com/greekgodenjoyer/Wish_atlas/18a66ce895235550fb870b86c4ff72bfddd736d5/release-manifest.json) | Метаданные RC |
| [SHA256SUMS.txt](https://raw.githubusercontent.com/greekgodenjoyer/Wish_atlas/18a66ce895235550fb870b86c4ff72bfddd736d5/SHA256SUMS.txt) | Контрольные суммы |

Файлы находятся в отдельной [фиксированной Git-ветке загрузок](https://github.com/greekgodenjoyer/Wish_atlas/tree/18a66ce895235550fb870b86c4ff72bfddd736d5) (commit `18a66ce89523`). Это **Git-hosted binary download**, а не нативная публикация GitHub Releases. Исходники остаются в `main`.

**SHA-256 EXE**

```text
289bb54f0989ed13f46b002e0f77960f75e08b53d60827ccb297c149c3ad03ca
```

Проверка скачанного файла в PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 .\WishAtlasExport.exe
```

EXE **не подписан цифровым сертификатом**. Хеш подтверждает совпадение байтов с опубликованным артефактом, а не личность разработчика или безвредность программы. Если Windows предупреждает или блокирует файл, оставьте защиту включённой и изучите исходники либо соберите сами.

## Использование

1. Запустите утилиту и выберите собственный существующий JSON-файл истории.
2. Проверьте предпросмотр и выбранный UID. Сохраните отдельный новый JSON.
3. Импортируйте результат в Wish Atlas отдельным осознанным действием. Утилита не загружает данные в облако сама.
4. Если у вас есть собственный ранее проверенный Atlas, можно явно согласиться на запуск этого приложения и отдельно разрешить чтение готового локального результата. Мы не поставляем старое приложение и не проверяли его сетевое взаимодействие.

[Полная инструкция, включая экспериментальный bridge и CLI →](HELPER_FLOW_RU.md)

```powershell
.\WishAtlasExport.exe --input PATH_TO_YOUR_JSON --output NEW_JSON
.\WishAtlasExport.exe --simulate success --output NEW_DEMO_JSON
```

Второй вариант — *только синтетический пример*. Он не читает игровой профиль.

## Приватность и архитектура

```text
Выбранный вами локальный JSON
         ↓
Wish Atlas Export · локальная проверка и нормализация
         ↓
Новый JSON, который вы сохраняете сами
         ↓
Импорт на сайте — отдельное добровольное действие
```

В нормализованном файле содержатся UID, идентификаторы записей, имена, время, редкость и баннеры. Это потенциально персональная игровая история; храните её приватно. Запуск старого приложения возможен только при явном выборе и подтверждении; его сеть не контролируется этим экспортером. У этого экспортера нет встроенного прямого игрового API-клиента, сбора токенов, телеметрии или автоматической отправки истории.

## Проверяемая сборка из исходников

| Среда | Версия |
| --- | --- |
| CPython x64 + Tkinter | 3.12.10 |
| PyInstaller | 6.22.3 |
| Дополнительные build-зависимости | [зафиксированный список](requirements-build.txt) |

В новом клоне под Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
cmd.exe /d /c ".venv\Scripts\activate.bat && build.cmd"
```

`build.cmd` последовательно выполняет три набора синтетических unit-тестов, сборку и тесты полученного EXE. Дополнительный `python -B check_hidden_gui.py` проверяет GUI с тестовыми данными без реального профиля и внешнего приложения.

**Проверка RC:** 50/50 исходных тестов, 20/20 упакованных синтетических проверок и скрытый source GUI smoke PASS. Сетевое получение реальной истории не проверено. Рецепт сборки повторяем, но побайтовое соответствие произвольной пересборки не гарантируется; хеш опубликованного бинарника зафиксирован отдельно. CI собирает временный кандидат, а не публикует релиз автоматически.

### Структура
| Файл | Назначение |
| --- | --- |
| `wish_atlas_export.py` | Исполняемый исходник, stdlib + Tkinter |
| `test_*.py` | Синтетические тесты нормализации, первого экспорта и bridge |
| `check_packaged_exporter.py` | Проверка нового упакованного EXE |
| `source-sha256.txt` | Хеши проверенных исходных файлов |
| `notices/` | Точные применимые уведомления правообладателей зависимостей |
| `release-manifest.json` | Метаданные и ограничения оригинального RC |

## Права и независимость

Исходный код доступен для аудита; дополнительная лицензия на саму утилиту не заявлена. [Уведомления сторонних зависимостей](THIRD_PARTY_NOTICES.txt) и [архив оригинальных текстов](https://raw.githubusercontent.com/greekgodenjoyer/Wish_atlas/18a66ce895235550fb870b86c4ff72bfddd736d5/THIRD_PARTY_NOTICES.zip) действуют на условиях их правообладателей. Проект не является продуктом HoYoverse и не связан с ним.

<details>
<summary>English summary</summary>

Wish Atlas Export is an unsigned Windows x64 offline helper for explicitly selected local JSON histories. It normalizes and writes a new file, and provides a consent-gated experimental handoff to an independently supplied, previously trusted Atlas application. Direct live game retrieval has not been implemented or verified. The pinned download is hosted on a separate Git branch (not a GitHub Release). Build from the reviewed source using the pinned dependencies and synthetic test recipe. No website, personal history, game credentials, or legacy application is included.
</details>
