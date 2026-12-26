# 安装维护与发布准备

## 一份源，两个安装选择

根目录 `plugin.json` 采用 Agent Plugins 1.0.0 清单，便携版从同级 `skills/` 发现四个技能。每个文件夹包含 SKILL.md、界面元数据和专用 references。默认用独立技能，不需要 MCP、第三方脚本或后台联网。可选写作与数学技能不随插件分发。

运行 `python tools/package_release.py` 生成源码和可直接解压的本地市场 ZIP。使用[市场清单](../examples/marketplace.json)，市场包包含市场清单、MIT 许可、两种插件清单和四个技能。根 plugin.json 保留兼容性，.codex-plugin/plugin.json 服务于采用该目录的客户端。发布前复查脚本中的源文件清单和许可。建议在隔离的 Codex 用户环境中试装，避免与独立安装同时启用。解压 marketplace.zip 后，在含隐藏目录 .agents 和 plugins 的目录中运行以下命令。支持这些命令的 CLI 可用 `codex plugin --help` 确认。

```powershell
codex plugin marketplace add .
codex plugin add research-toolkit@research-local
```

试装后用源码中的 tools/discover.py 核对四个带 `research-toolkit:` 前缀的名称。显式指定时以客户端显示名为准，例如 `$research-toolkit:research-review`。市场源目录需保留。升级本地源时替换成审阅过的新版本，再运行 plugin add 并检查缓存路径。Git 市场的 `codex plugin marketplace upgrade <市场名>` 刷新 Git 快照，不能代替核对安装缓存。回退时换回旧版源并重新安装。移除这个独立的测试市场前确认没有依赖它的其他插件。

```powershell
codex plugin remove research-toolkit@research-local
codex plugin marketplace remove research-local
```

本轮只在隔离目录进行了市场试装。[官方插件指南](https://developers.openai.com/codex/plugins/build/)

## 独立安装与定制

默认管理四个技能的整体版本。安装前校验同名目录，部署时先在同卷暂存并写入恢复记录，再逐目录替换。失败会尝试原地恢复，崩溃后下一次运行检查未完成事务。维护时避免同时运行多个管理命令或编辑安装目录。若进程意外退出留下 busy 空目录，确认没有维护进程后只移除报错所指的那个空目录，再运行 status。恢复遇到意外文件会停止并保留备份。状态目录在技能根目录旁，含文件摘要和旧版内容，适合保存在本机。

已定制时先把本地技能和状态目录备份到发现范围之外，审阅差异，保留原改动。把已管理副本恢复到原安装基线，在自己的工作副本合并定制、验证后再更新。无记录但与可信源完全一致可用 `adopt` 纳入管理。有任何文件差异时 adopt 会拒绝。若想长期保留个性化分支，可在自己的 Git 分支合并上游。请勿把个人偏好或私有数据写入公开分支。

## 独立的 reader-first-writing

只管理单独的一份上游技能，使用 `--reader` 指定。在仓库根目录运行下面的示例，先检查下载的提交、正文、参考和元数据。

```powershell
git clone https://github.com/o1-ship-it/reader-first-writing.git ../reader-first-writing
python tools/manage.py install --reader --source ../reader-first-writing
python tools/manage.py status --reader
python tools/manage.py check --reader --source ../reader-first-writing
git -C ../reader-first-writing fetch origin
git -C ../reader-first-writing diff HEAD origin/main
git -C ../reader-first-writing pull --ff-only
python tools/manage.py update --reader --source ../reader-first-writing
```

若本机已纳入管理，跳过 install。回滚和卸载分别使用 `rollback --reader` 与 `uninstall --reader`。reader 的本机快照可能显示 reader-local，表示来自核过的快照目录，精确上游提交另见验收记录。管理器支持当前纯文档结构，若上游新增运行脚本、其他资源或授权文件，先评估并相应更新复制规则。

## 发布与扩展

1. 每次仅从可重复的问题中提炼规则。先写一条应命中和一条相邻反例，能由现有技能的模式化参考解决时优先更新参考。新职责才建立 `skills/<name>/`。
2. 按 skill-creator 创建入口，补上 `agents/openai.yaml`、按需引用、测试提示和中英文说明。更新管理器 SKILLS、测试和版本。当前版本将四项视为固定集合，新增或删除已管理名称时需先设计迁移并测试旧状态。
3. 版本采用 major.minor.patch。安装状态不兼容变更升主版本，新增技能或能力升次版本，勘误与小修升补丁版本。在 CHANGELOG 记录触发差异、迁移和回退条件。
4. 在干净副本运行静态与维护测试，另在新上下文走读中英文、反例和范围缩小。对比触发偏差和上下文长度。复查受版本控制的文件，不提交提示原始日志、用户目录、研究数据或密钥。
5. 更新 CHANGELOG，核对 MIT 许可、来源和归档清单，打版本标签，发布后从公开地址验证。集合仓库按所选提交同步，切勿在两边手工修改同一技能。
