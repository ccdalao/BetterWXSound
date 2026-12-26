<div align="center">

![BetterWXSound](assets/readme-banner.svg)

<br/>

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)
![PyQt6](https://img.shields.io/badge/PyQt6-Fluent-41CD52?style=for-the-badge&logo=qt&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D4?style=for-the-badge&logo=windows11&logoColor=white)
![License](https://img.shields.io/badge/Freeware-Do%20Not%20Resell-FFB900?style=for-the-badge)

</div>

## 项目简介

`BetterWXSound`，中文名“电脑微信提示音修改工具”，是一个 Windows 桌面工具，用于替换电脑微信内置提示音。新版客户端使用 `PyQt6 + qfluentwidgets` 重构，保留原有业务逻辑，并增加微信 4.x 通话来电铃声支持。

> 操作前请关闭微信，并以管理员权限运行程序。

## 运行截图

<div align="center">

![BetterWXSound 运行截图](http://blog.ercer.cn/WTT/sidebar/img/1130E077F8A087BD3869771F3BF33F24.png)

</div>

## 功能亮点

| 模块 | 能力 |
| --- | --- |
| 本地替换 | 选择微信资源文件和 WAV 文件，执行新消息通知或来电铃声替换 |
| 微信 3.x | 支持传统资源文件中的新消息通知音 |
| 微信 4.x | 按 Sound 序号扫描 `Weixin.dll`，支持 Sound 1 与 Sound 3 |
| 在线铃声 | 新消息通知与通话来电铃声分组列表、试听、下载、点赞 |
| 默认恢复 | `default_sounds/Default.wav` 与 `default_sounds/Default_Call_Ring.wav` 统一管理 |
| 运行状态 | 检测微信是否关闭、资源文件是否占用、当前是否管理员权限 |

## 声音规则

| 声音 | Sound 序号 | 说明 |
| --- | ---: | --- |
| 新消息通知 | Sound 1 | 当前版本通常为 `0x0001678C`，主程序按扫描到的实际长度处理 |
| 通话来电铃声 | Sound 3 | 不死认固定长度，不同微信 4.x 小版本可能不同 |

替换逻辑与 BetterWX 保持一致：

- 写入前自动规范成微信要求的格式：44100Hz、16 位、双声道 PCM、标准 44 字节 WAV 头
- 带 `bext` / `JUNK` / `LIST` 等额外元数据块的 WAV 会自动清理，不会再把元数据当音频数据播放
- WAV 过长：写入时截断到当前 DLL 的实际声音长度
- WAV 过短：写入时补 `0x00`
- 用户选择的源 WAV 文件不会被修改

## 目录结构

```text
WE_2/
├─ tttt_fluent.py              # 新版 PyQt6 Fluent UI 入口
├─ tttt.py                     # 旧版业务逻辑母本，仍被新版客户端复用
├─ extract_call_ring.py        # 从 Weixin.dll 提取默认来电铃声的小工具
├─ default_sounds/
│  ├─ Default.wav              # 默认新消息通知音
│  └─ Default_Call_Ring.wav    # 默认通话来电铃声
├─ web/                        # 在线铃声网站与接口代码
├─ logo.png
├─ logo.ico
├─ config.ini
└─ 打包指令.md
```

## 运行源码

```powershell
python311 -m pip install PyQt6 PyQt6-Fluent-Widgets requests pywin32
python311 .\tttt_fluent.py
```

## 提取默认来电铃声

把 `Weixin.dll` 放到项目根目录后执行：

```powershell
python311 .\extract_call_ring.py
```

输出：

```text
default_sounds\Default_Call_Ring.wav
```

## 打包发布

推荐目录版发布，不建议单文件 exe。

```powershell
python311 -m PyInstaller `
  --noconfirm `
  --clean `
  --onedir `
  --windowed `
  --noupx `
  --name BetterWXSound `
  --icon ".\logo.ico" `
  --contents-directory "_internal" `
  --add-data ".\Default.wav;." `
  --add-data ".\logo.png;." `
  --add-data ".\logo.ico;." `
  --collect-data qfluentwidgets `
  --exclude-module torch `
  --exclude-module torchvision `
  --exclude-module scipy `
  --exclude-module numpy `
  --exclude-module pandas `
  --exclude-module matplotlib `
  ".\tttt_fluent.py"
```

发布目录建议：

```text
dist/BetterWXSound/
├─ BetterWXSound.exe
├─ config.ini
├─ cache/
├─ temp_downloads/
├─ default_sounds/
└─ _internal/
```

## 注意事项

- 请完全退出微信后再替换。
- 推荐右键 `BetterWXSound.exe`，选择“以管理员身份运行”。
- 微信 3.x 不支持通话来电铃声替换。
- 在线铃声接口依赖 `blog.ercer.cn` 域名解析和服务器可用性。
- 本工具为免费软件，请勿倒卖。

## 致谢

- 微信 4.x：感谢 BetterWX 提供的内置 WAV 扫描与替换思路。
- 微信 3.x：感谢 Resource Hacker 的资源替换思路，自定义声音可转换为 WAV 格式并命名为 `118.wav`，定位 `WeChatResource.dll` 前建议先备份原文件。
