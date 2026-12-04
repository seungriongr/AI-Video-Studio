# AI Video Studio

**让 Claude 把原始素材变成可编辑的 CapCut 草稿的 Skills 与脚本**：剪辑、多语字幕、设计图形、花字、箭头、对齐好的配音和背景音乐，全部在独立轨道上；并自动进行画面、声音、构图和留白检查。运行环境：macOS · CapCut 桌面版 · Claude Code。

[English](README.md) · [한국어](README_KR.md) · 版本见 `VERSION` · MIT 许可

> **目前仍需人工：**在 CapCut 里导出最终 MP4。**3.3.0 新增：**开启 Claude **Computer use** 后，Claude 可以在 Vrew 里生成配音并导出
> WAV + SRT（已在一个真实三语项目中测试，需要人在旁确认 —— [docs/VREW_AUTOMATION.md](docs/VREW_AUTOMATION.md)）；未开启时由你自己生成配音。
> 中间的流程全部自动化，详见 [docs/CAPABILITIES.md](docs/CAPABILITIES.md)。

## 工作方式
```
素材（Input/）──► Claude + video-director skill
   分析 · 策划 · 设计 · 规格 ──► 旁白稿 ──► [配音：你，或 Claude 操作 Vrew] ──► SRT 重新分段 ──► 配音对齐
   生成 CapCut 草稿 ──► 结构检查 ──► 画面/声音/留白检查（自动修正）──► 安装为新草稿
                                                       └─► [你：在 CapCut 审核并导出 MP4]
```
创意判断（风格、剪辑、文案、版面）由 Claude 负责；执行由经过验证的脚本完成；检查覆盖观众会注意到的问题。路线、地点、价格等事实绝不虚构：画面里看不到的，Claude 会询问。

## 环境要求
macOS 13 以上（Apple 芯片或 Intel）· Xcode 命令行工具（`xcode-select --install`，提供 Swift 与 Python 3.9+）· [CapCut 桌面版](https://www.capcut.com/)（已在 9.5 测试）· [Claude Code](https://claude.com/claude-code)（命令行或桌面 App）· 可选：能导出音频的 TTS 工具（已测试 Vrew 5.0）、开启 Computer use 的 Claude 桌面 App，并在 macOS 中给 Claude 授予「辅助功能」和「屏幕录制」权限（让 Claude 操作 Vrew 时需要）、APFS 系统盘（素材克隆不占空间）。

## 安装
```bash
git clone https://github.com/seungriongr/AI-Video-Studio.git ~/AI-Video-Studio && cd ~/AI-Video-Studio
./install.sh            # 配置、工作目录、编译 Swift 工具、把 skills 链接到 ~/.claude/skills、运行检测
./doctor.sh             # 随时检测：OK / WARN / FAIL 并给出修复方法
```
`install.sh --project <目录>` 只链接到某个项目；`install.sh --update` 安全更新。

### 第一次使用（只需一次）
1. 在 CapCut 新建一个项目，放入 **2 段视频、2 个文本、1 个贴纸**（内容随意），然后关闭 CapCut。
2. `python3 -I skills/video-director/scripts/make_base.py --from "<该项目名称>"`
3. 可选：把有授权的音乐和 Logo 放进 `~/AI-Video-Studio-Workspace/Brand/`；复制 `profiles/default` 为 `profiles/<你的品牌>`，修改 `brand.json`（名称、颜色、语言、配音），并在 `~/.config/ai-video-studio/studio.json` 里设置 `profile`。

## 使用
1. 把素材放进 `~/AI-Video-Studio-Workspace/Input/`。
2. 在 Claude Code 中说：「用 video-director skill，把 Input/<文件> 做成到 <地点> 的三语路线视频」。
3. Claude 分析素材，只询问画面里看不到的事实，生成并检查草稿，给你每种语言的旁白 `.txt` → 在 TTS 工具中生成配音（或让 Claude 通过 Computer use 操作 Vrew），把音频和 SRT 存进项目的 `voice/` 文件夹。
4. Claude 对齐配音、重建、检查，并把**新的**草稿装进 CapCut（退出 CapCut 前会先问你）。
5. 在 CapCut 打开草稿审核并导出 MP4。把修改意见告诉 Claude —— 意见会按层级（这条视频 / 品牌 / 风格 / 技术）归档并记住。

## 目录
| 仓库 | |
|---|---|
| `skills/video-director/` | 导演 skill：`SKILL.md`、`references/`（设计知识库）、`scripts/`（Python、Swift、Shell） |
| `skills/video-voiceover/` | 旁白稿、TTS 交接、配音对齐 |
| `config/studio.example.json` | 本机配置模板 → `~/.config/ai-video-studio/studio.json` |
| `profiles/default/` | 品牌配置模板（颜色、字体、语言、配音、已验证资源、反馈记录） |
| `examples/demo/` | 完整示例（用合成素材生成规格） |
| `tests/` | 单元测试、合成素材端到端测试、脱敏测试数据 |
| `docs/` | 能力、配置、架构、流程、开发、第三方说明 |
工作目录（默认 `~/AI-Video-Studio-Workspace`）：`Input/ Brand/ Reference/ Projects/ Output/ Backup/` 和 `.scratch/`。

## 文档
[能力说明](docs/CAPABILITIES.md) · [配置](docs/CONFIG.md) · [操作流程](docs/WORKFLOW.md) · [Vrew 自动配音](docs/VREW_AUTOMATION.md) · [架构](docs/ARCHITECTURE.md) · [开发指南](docs/DEVELOPMENT.md) · [第三方](docs/THIRD_PARTY.md) · [贡献指南](CONTRIBUTING.md) · [安全](SECURITY.md) · [更新记录](CHANGELOG.md)

## 安全
绝不修改已有 CapCut 项目（只新建文件夹，并用快照证明其他内容没变）· 绝不修改原始素材（校验）· 不会擅自登录、购买（包括 TTS 点数）、发布或退出应用 · 因为 CapCut 是沙盒应用，给 CapCut 用的素材会克隆到 `~/Movies` 里的指定文件夹。

## 声明
本项目为独立项目，与 CapCut/字节跳动、Vrew/VoyagerX、Anthropic 无关联。它在你自己的 Mac 上读写 CapCut 本地草稿文件；草稿格式没有公开文档，可能随 CapCut 版本变化。

## 许可
MIT，见 [LICENSE](LICENSE)。
