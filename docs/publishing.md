# Публикация NL_FGISLK_Layers

Версия `1.2.0`, лицензия GPL-2.0.

## GitHub

Публичный репозиторий: <https://github.com/DanilNewLayer/NL_FGISLK_Layers>.
Ветка `main` и тег `v1.2.0` публикуются из локальной копии:

```powershell
cd "<путь к локальной копии NL_FGISLK_Layers>"

git remote -v
git push origin main
git push origin v1.2.0
```

Тег `v1.2.0` запускает `.github/workflows/release.yml`: проверка
`metadata.txt`, сборка `NL_FGISLK_Layers.zip`, проверка ZIP и Release.

## QGIS Plugins

1. Откройте <https://plugins.qgis.org/plugins/add/>.
2. Загрузите `NL_FGISLK_Layers.zip` (без версии в имени).
3. Проверьте `metadata.txt`, версию `1.2.0`, автора и email.
4. Отправьте на проверку.

## Проверка

```powershell
python .github/scripts/validate_plugin.py `
    --zip NL_FGISLK_Layers.zip --expected-version 1.2.0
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
- векторные слои лежат в EPSG:3857 и совпадают с рабочими слоями проекта;
- `source_x`/`source_y` содержат исходные координаты до пересчёта;
- лимит 1 км² обходится дроблением WFS-фрагментов;
- поле `tree_species` имеет латинский псевдоним `Species composition`.
