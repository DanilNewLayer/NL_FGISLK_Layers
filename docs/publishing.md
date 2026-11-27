# Публикация NL_FGISLK_Layers

Версия `1.1.0`, лицензия GPL-2.0.

## GitHub

Репозиторий подготовлен локально: ветка `main`, коммит и тег `v1.1.0`
созданы, remote `origin` добавлен. Публичный GitHub-репозиторий ещё нужно
создать:

<https://github.com/new>

- Owner: `DanilNewLayer`
- Name: `NL_FGISLK_Layers`
- Public
- **без** README, .gitignore и license — репозиторий должен быть пустым.

После создания пустого репозитория:

```powershell
cd "C:\Users\62209\OneDrive\Documents\deepseek-harness\default-workspace\NL_FGISLK_Layers"

git remote -v
git push -u origin main
git push origin v1.1.0
```

Тег `v1.1.0` запускает `.github/workflows/release.yml`: проверка
`metadata.txt`, сборка `NL_FGISLK_Layers.zip`, проверка ZIP и Release.

## QGIS Plugins

1. Откройте <https://plugins.qgis.org/plugins/add/>.
2. Загрузите `NL_FGISLK_Layers.zip` (без версии в имени).
3. Проверьте `metadata.txt`, версию `1.1.0`, автора и email.
4. Отправьте на проверку.

## Проверка

```powershell
python .github/scripts/validate_plugin.py `
    --zip NL_FGISLK_Layers.zip --expected-version 1.1.0
```

ZIP должен содержать одну папку `NL_FGISLK_Layers`, без `.git`, `.github`,
`__pycache__`, `.pyc` и `.zip`; `icon.png` — 64×64; размер меньше 25 МБ.

## Что проверить в QGIS

- меню **Модули → Модули newlayer.ru → Слои ФГИС ЛК**;
- две глобальные вкладки: **WMS-слои ФГИС ЛК** и
  **Векторные слои ФГИС ЛК**;
- по умолчанию все галочки слоёв, основ ЕЭКО и атрибутов сняты;
- WMS-слои рисуются с цветами и подписями сайта;
- векторные слои загружаются по окну карты или охвату слоя;
- лимит 1 км² обходится дроблением WFS-фрагментов;
- поле `tree_species` имеет латинский псевдоним `Species composition`.
