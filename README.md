# 北师大课程查询

[打开课程查询网页](https://elysiadefountaine.github.io/bnu-course-browser/)后，选择学院、年级、专业和学期即可查询内置课表。也可以按课程名、教师、时间和地点筛选，或将筛选结果导出为 CSV。网页与内置课表都由 GitHub Pages 提供，查询内置课表无需连接共享服务。

## 添加或更新内置课表

1. 在 [data 目录](https://github.com/ElysiaDeFountaine/bnu-course-browser/tree/main/data) 打开相应学期的文件夹，选择 **Add file → Upload files**。也可以将 JSON 直接放在 `data/` 下。请只提交允许公开的课表，并在提交前移除学号、个人联系方式等私密信息。公共仓库的源文件也对外可见。
2. 按“年级＋学院＋专业”命名，例如 `2024级数学科学学院数学与应用数学.json`。如果院系名不以“学院”结尾，或者名称无法区分，可用双下划线明确分隔，例如 `2024级__数学科学学院__数学与应用数学.json`。
3. JSON 中的 `data.xnxq` 填写学期，`data.jslist` 放排课记录，每条都要有课程名称 `kcmc`。网页从文件名读取学院、年级和专业，从 JSON 内容读取学期。“学院”指学生所属学院，“开课单位”来自每条课程记录。
4. 提交到 `main`，或通过 Pull Request 交给维护者审核。合入后，[自动发布记录](https://github.com/ElysiaDeFountaine/bnu-course-browser/actions/workflows/course-pages.yml)会显示校验及发布进度。发布成功后刷新网页即可看到更新。如果校验失败，日志会指出文件和原因，网站保留上次发布成功的版本。

同一学院、年级、专业和学期只保留一份源文件。修正已有课表时，替换原文件即可；追加另一学期时，在对应的学期子目录中放入同名文件，并填写实际学期。删除源文件并成功发布后，对应内置课表会从更新后的网页撤下。手动移除的内置课表不会因内容修订而恢复，个人导入的文件不受目录更新影响。

## 本机与可选共享

“仅导入本机”适用于只想自己查看的文件，使用同一浏览器可以继续查询。网页还保留按需启用的共享服务，维护内置课表无需使用它。

## 本地验证

使用 Python 3 执行 `python3 scripts/test_build.py` 和 `python3 scripts/build.py`，然后用 `python3 -m http.server 8000 --directory _site` 预览。只将生成的 `_site/` 发布为网站。

## 致谢

感谢 [@yifengchen07](https://github.com/yifengchen07) 提供最初的课程查询网页，其中内置了一份课表数据。
